"""실제로 떠 있는 시연 서버의 간편 로그인 계정 5개를 확인한다. 읽기만 한다(로그인과 조회).

사용: python -I scripts/verify_demo_login.py [서버 주소, 기본 http://127.0.0.1:8000]
"""

import json
import sys
import urllib.error
import urllib.request

ACCOUNTS = ("admin_junggu", "user_a", "user_b", "user_c", "user_d")
PASSWORD = "Demo1234"


def call(base_url: str, path: str, body: dict | None = None, token: str | None = None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(base_url + path, data=data, headers=headers)
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read())


def check_account(base_url: str, login_id: str) -> str | None:
    """통과하면 None, 실패하면 이유를 돌려준다."""
    try:
        login = call(base_url, "/api/auth/login", {"login_id": login_id, "password": PASSWORD})
        token = login["access_token"]
        if login["role"] == "ADMIN":
            call(base_url, "/api/admin/households", token=token)
        else:
            call(base_url, f"/api/app/home/{login['household_id']}", token=token)
    except urllib.error.HTTPError as error:
        return f"HTTP {error.code}"
    except Exception as error:
        return type(error).__name__
    return None


def main() -> int:
    base_url = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:8000"
    failed = 0
    for login_id in ACCOUNTS:
        reason = check_account(base_url, login_id)
        if reason is None:
            print(f"{login_id}: 통과")
        else:
            failed += 1
            print(f"{login_id}: 실패 ({reason})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
