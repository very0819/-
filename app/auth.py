"""JWT 발급·검증, 의존성, 로그인 서비스, 로그인 실패 제한. 명세 §5, 03_CONVENTIONS.md §7."""

import hashlib
import hmac
import threading
import time
from dataclasses import dataclass

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text

from app import database
from app.config import settings
from app.core import settings as business
from app.core.audit import write_audit
from app.core.errors import ApiError
from app.core.locks import lock_household

_bearer = HTTPBearer(auto_error=False)

_limit_lock = threading.Lock()
_failures: dict[str, list[float]] = {}
_locked_until: dict[str, float] = {}


@dataclass
class CurrentUser:
    user_id: int
    role: str
    household_id: int | None
    token_version: int
    exp: int


def _mono() -> float:
    return time.monotonic()


def reset_login_limits() -> None:
    with _limit_lock:
        _failures.clear()
        _locked_until.clear()


def clear_login_limit(login_id: str) -> None:
    with _limit_lock:
        _failures.pop(login_id, None)
        _locked_until.pop(login_id, None)


def is_locked(login_id: str) -> bool:
    now = _mono()
    with _limit_lock:
        locked_until = _locked_until.get(login_id)
        if locked_until is None:
            return False
        if now >= locked_until:
            _locked_until.pop(login_id, None)
            _failures.pop(login_id, None)
            return False
        return True


def record_failure(login_id: str) -> None:
    now = _mono()
    with _limit_lock:
        recent = [moment for moment in _failures.get(login_id, []) if now - moment < business.LOGIN_WINDOW_SECONDS]
        recent.append(now)
        _failures[login_id] = recent
        if len(recent) >= business.LOGIN_MAX_WRONG:
            _locked_until[login_id] = now + business.LOGIN_LOCK_SECONDS


def signing_key() -> str:
    if not database.demo_active():
        return settings.jwt_secret_key
    message = ("deundeun-demo:" + database.demo_schema()).encode()
    return hmac.new(settings.jwt_secret_key.encode(), message, hashlib.sha256).hexdigest()


def issue_token(user_id: int, role: str, household_id: int | None, token_version: int) -> str:
    issued_at = int(time.time())
    if role == "ADMIN":
        lifetime = settings.admin_token_ttl_hours * 3600
    else:
        lifetime = settings.beneficiary_token_ttl_days * 86400
    claims = {
        "sub": str(user_id),
        "role": role,
        "hid": household_id,
        "tv": token_version,
        "iat": issued_at,
        "exp": issued_at + lifetime,
    }
    return jwt.encode(claims, signing_key(), algorithm=settings.jwt_algorithm)


def _login_response(user_id: int, role: str, household_id: int | None, token_version: int, display_name: str) -> dict:
    return {
        "access_token": issue_token(user_id, role, household_id, token_version),
        "token_type": "bearer",
        "role": role,
        "user_id": user_id,
        "household_id": household_id,
        "display_name": display_name,
    }


def login(login_id: str, password: str) -> dict:
    """로그인. 명세 §10.1의 1번, §5.7."""
    if is_locked(login_id):
        raise ApiError(429, "TOO_MANY_ATTEMPTS")
    with database.new_session() as db:
        row = (
            db.execute(
                text(
                    """
                    SELECT u.user_id, u.role, u.display_name, u.token_version, h.household_id,
                           (u.password_hash = extensions.crypt(:raw_password, u.password_hash)) AS password_ok
                    FROM users u
                    LEFT JOIN households h ON h.user_id = u.user_id
                    WHERE u.login_id = :login_id
                    """
                ),
                {"raw_password": password, "login_id": login_id},
            )
            .mappings()
            .first()
        )
    if row is None or not row["password_ok"]:
        record_failure(login_id)
        raise ApiError(401, "UNAUTHORIZED")
    clear_login_limit(login_id)
    return _login_response(row["user_id"], row["role"], row["household_id"], row["token_version"], row["display_name"])


def refresh(user: "CurrentUser") -> dict:
    """수혜자 토큰 갱신. 명세 §10.1의 2번."""
    with database.new_session() as db:
        row = (
            db.execute(
                text("SELECT display_name, token_version FROM users WHERE user_id = :user_id"),
                {"user_id": user.user_id},
            )
            .mappings()
            .first()
        )
    if row is None:
        raise ApiError(401, "UNAUTHORIZED")
    return _login_response(user.user_id, user.role, user.household_id, row["token_version"], row["display_name"])


def force_logout(admin: "CurrentUser", household_id: int) -> dict:
    """N24 강제 로그아웃. 명세 §10.2 N24."""
    with database.new_session() as db, db.begin():
        if not lock_household(db, household_id):
            raise ApiError(404, "NOT_FOUND")
        row = (
            db.execute(
                text(
                    """
                    UPDATE users SET token_version = token_version + 1
                    WHERE user_id = (SELECT user_id FROM households WHERE household_id = :household_id)
                    RETURNING user_id, token_version
                    """
                ),
                {"household_id": household_id},
            )
            .mappings()
            .first()
        )
        if row is None:
            raise ApiError(404, "NOT_FOUND")
        write_audit(
            db,
            actor_user_id=admin.user_id,
            actor_role="ADMIN",
            action_type="FORCE_LOGOUT",
            target_table="users",
            target_id=row["user_id"],
            summary=f"TV={row['token_version']}",
        )
    return {"household_id": household_id, "token_version": row["token_version"]}


def get_current_user(cred: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> CurrentUser:
    """토큰을 검증하고 사용자·가구를 DB에서 다시 읽는다. 명세 §5.1, §5.2."""
    if cred is None or not cred.credentials:
        raise ApiError(401, "UNAUTHORIZED")
    try:
        claims = jwt.decode(
            cred.credentials,
            signing_key(),
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.ExpiredSignatureError:
        raise ApiError(401, "TOKEN_EXPIRED")
    except jwt.PyJWTError:
        raise ApiError(401, "UNAUTHORIZED")
    try:
        user_id = int(claims["sub"])
        token_version = int(claims.get("tv"))
    except (TypeError, ValueError):
        raise ApiError(401, "UNAUTHORIZED")
    with database.new_session() as db:
        row = (
            db.execute(
                text(
                    """
                    SELECT u.token_version, u.role, h.household_id
                    FROM users u
                    LEFT JOIN households h ON h.user_id = u.user_id
                    WHERE u.user_id = :user_id
                    """
                ),
                {"user_id": user_id},
            )
            .mappings()
            .first()
        )
    if row is None:
        raise ApiError(401, "UNAUTHORIZED")
    if row["token_version"] != token_version:
        raise ApiError(401, "TOKEN_REVOKED")
    return CurrentUser(
        user_id=user_id,
        role=row["role"],
        household_id=row["household_id"],
        token_version=token_version,
        exp=int(claims["exp"]),
    )


def require_admin(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if user.role != "ADMIN":
        raise ApiError(403, "FORBIDDEN")
    return user


def require_beneficiary(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if user.role != "BENEFICIARY" or user.household_id is None:
        raise ApiError(403, "FORBIDDEN")
    return user


def require_household(user: CurrentUser, household_id: int) -> None:
    if user.household_id is None or user.household_id != household_id:
        raise ApiError(403, "FORBIDDEN")
