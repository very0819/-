# 04. 테스트 규약 (모든 단계에서 지킨다)

- 테스트는 **로컬 Docker 테스트 DB에서만** 돈다(`01_SETUP.md` §4). Supabase에는 절대 쓰지 않는다.
- 테스트는 **매번 시드를 새로 넣고 시작**한다. 그래서 각 테스트는 서로 영향을 주지 않는다.
- 기본 업무 시각은 **2026-12-21(월) 10:00 KST**다. 다른 시각이 필요하면 테스트 안에서 `set_clock(...)`으로 옮긴다.
- 테스트를 실제로 돌린 출력이 있어야 단계가 끝난다(`03_CONVENTIONS.md` §1.2).

---

## 1. 파일

```
pytest.ini                    ← deundeun_build/repo_template/pytest.ini 복사
tests/__init__.py             ← 빈 파일
tests/helpers.py              ← 환경 준비 + 상수 + 도우미 (아래 §3)
tests/conftest.py             ← 엔진 설정 + 앱 import + fixture (아래 §4)
tests/sql/03_seed_test.sql    ← conftest가 매번 만든다. .gitignore에 넣는다
tests/test_step1_auth.py      tests/test_step6_sos.py
tests/test_step2_households.py tests/test_risk_model.py        (STEP 7, unittest)
tests/test_step3_dates.py     tests/test_step8_schedule_risk.py
tests/test_step4_requests.py  tests/test_step9_home_board.py, tests/test_step9_perf.py (perf 표시)
tests/test_step5_attendance.py tests/test_step10_demo.py
```

## 2. 시드 데이터 (테스트가 기대는 값, `db/03_seed_demo.sql`)

**계정** (비밀번호는 모두 `TEST_PASSWORD`)
| user_id | login_id | 역할 | 가구 |
|---|---|---|---|
| 1 | `admin_junggu` | ADMIN (`display_name` "중구청 복지담당자") | — |
| 2 | `user_a` | BENEFICIARY | 1 (A) |
| 3 | `user_b` | BENEFICIARY | 2 (B) |
| 4 | `user_c` | BENEFICIARY | 3 (C) |
| 5 | `user_d` | BENEFICIARY | 4 (D) |

**가구와 정책 판정** (뷰 `v_household_policy_eligibility` 결과)
| household_id | 페르소나 | 동 | 나이 | LUNCHBOX | FREE_MEAL | MEAL_CARD | 기타 |
|---|---|---|---|---|---|---|---|
| 1 | A 김\*철 | 필동 | 72 | ELIGIBLE | ELIGIBLE | INELIGIBLE | 연락인 있음 |
| 2 | B 박\*순 | 을지로동 | 63 | INELIGIBLE | ELIGIBLE | INELIGIBLE | 연락인 있음 |
| 3 | C 이\*준 | 장충동 | 11 | INELIGIBLE | INELIGIBLE | UNKNOWN (`MEAL_CARD_RISK`) | 카드 잔액 8000 |
| 4 | D 최\*호 | 신당동 | 75 | UNKNOWN (`LUNCHBOX_INCOME`) | UNKNOWN (`FREE_MEAL_INCOME`) | INELIGIBLE | **연락인 없음** |

- 실명(프로필 복호화 값): A 김영철, B 박정순, C 이민준, D 최영호. A 전화 `010-2345-6789`.
- DB `households.risk_score`(A 82, B 58, C 72, D 88)는 T36에서 "바뀌지 않음"을 확인할 때만 읽는다. 앱은 읽지 않는다.

**위험 입력 뷰** `v_household_risk_inputs`
| household_id | risk_model_type | age_band | household_size(_band) | income_band | self_rated_health | voucher_balance | adult_model_eligible |
|---|---|---|---|---|---|---|---|
| 1 | ADULT | 6 | 1 (1) | 1 | 2 | 14000 | true |
| 2 | ADULT | 5 | 1 (1) | 1 | 3 | 42000 | true |
| 3 | CHILD | null | 2 (2) | 2 | null | 8000 | false |
| 4 | ADULT | 6 | 1 (1) | 1 | 1 | 5000 | true |

**위험 지수 시드 값** (업무 시각 2026-12-21 10:00, 시드 그대로, 2026-12-19 계산 확인)
| 가구 | B | 12-21 P·단계 | 12-22~12-27 P·단계 |
|---|---|---|---|
| 1 A | 22 | 42 MEDIUM | 77 HIGH |
| 2 B | 16 | 40 MEDIUM | 75 HIGH |
| 3 C | 30 | 86 HIGH | 86 HIGH |
| 4 D | 67 | 90 HIGH | 90 HIGH |
- 관제 목록 순서 `[4, 3, 1, 2]`. A의 12-22 도시락이 CONFIRMED가 되면 A 12-22는 42 MEDIUM.
- 12-21 A의 `factors`: `["연령대·가구원 수·주관적 건강 상태 반영", "저녁 식사 미확보"]`.

**기관** (모두 `meal_slot=LUNCH`, `operating_days=NULL`→월~금, 배식 시간 NULL→11:30~13:00, 정원 NULL, `data_source=SEOUL_RULE`)
| institution_id | 이름 | 서비스 |
|---|---|---|
| 1 | 신당종합사회복지관 (도시락 배달) | LUNCHBOX |
| 2 | 신당종합사회복지관 (경로식당) | FREE_MEAL |
| 3 | 중림종합사회복지관 (도시락 배달) | LUNCHBOX |
| 4 | 중림종합사회복지관 (무료급식) | FREE_MEAL |

**식사처** `meal_places` 1~7. 1·2는 FREE_MEAL(기관 2·4), 3~5는 MEAL_CARD, 6·7은 SHARING_SHOP. **3~7은 `is_virtual=true`**(5곳, 전화 NULL). 4번 이름은 `"장충동 도시락 가맹점 (꿈나무카드, 시연)"`. 필동 기준 반경 1km FREE_MEAL은 0곳이다.

**시드가 넣은 회차** (`demo_date`=2026-12-21)
| schedule_id | 가구 | 날짜·끼니 | 서비스 | 상태 | 신청 |
|---|---|---|---|---|---|
| 1 | A(1) | 12-21 LUNCH | LUNCHBOX 기관 1 | CONFIRMED | ADMIN이 신청 |
| 2 | B(2) | 12-21 LUNCH | FREE_MEAL 기관 2 | CONFIRMED | BENEFICIARY |
| 3 | C(3) | 12-21 DINNER | MEAL_CARD 가맹점 4 | PLANNED | BENEFICIARY |

**공휴일**: 2026-12-25, 2027-01-01, 2027-02-06~09. 다음 일련번호: users 6, households 5, support_requests 4, support_schedules 4.
기타: `unmet_need_logs` 1행(필동 SEARCH_EMPTY), `audit_logs` 1행(PROFILE_VIEW).

**자주 쓰는 날짜** (2026-12-21이 월요일)
| 날짜 | 요일 | 비고 |
|---|---|---|
| 12-21 | 월 | 오늘(D+0) |
| 12-22 | 화 | 도시락 신청 마감 12-21 18:00 |
| 12-23 | 수 | |
| 12-24 | 목 | 12-25~27 도시락의 배송일 |
| 12-25 | 금 | 공휴일 |
| 12-26·27 | 토·일 | 12-27은 D+6, 단건 범위 끝, 위험 지수 범위 끝 |
| 12-28 | 월 | D+7, 단건·위험 지수 범위 밖 |
| 2027-01-03 | 일 | D+13, 정기·신청 내역 기본 범위 끝 |
| 2027-01-04 | 월 | D+14, 정기 범위 밖 |

> **주의:** 시드에 이미 있는 회차와 칸이 겹치지 않게 테스트 가구를 고른다. 예: 12-21 점심은 A(도시락)와 B(급식소)가 이미 점유했다. 12-21 점심 FREE_MEAL 신규 예약 테스트는 **D**로 한다.

## 3. tests/helpers.py (이 모양대로 만든다)

```python
import os, secrets, uuid, hmac, hashlib
from datetime import datetime, date
from pathlib import Path
import pytest
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
_env = {**dotenv_values(ROOT / ".env"), **os.environ}
PROD_URL = (_env.get("DATABASE_URL") or "").strip()
TEST_URL = (_env.get("TEST_DATABASE_URL") or "").strip()
if not TEST_URL or TEST_URL == PROD_URL:
    pytest.exit("TEST_DATABASE_URL이 비어 있거나 DATABASE_URL과 같습니다. 테스트를 시작하지 않습니다.", returncode=2)

# 테스트 전용 값. 실행할 때마다 새로 만든다(어디에도 저장하지 않음)
TEST_ENC_KEY = "t" + secrets.token_urlsafe(24)
TEST_PASSWORD = "t" + secrets.token_urlsafe(12)
os.environ.update({
    "DATABASE_URL": TEST_URL,            # 테스트 프로세스에는 운영 주소를 두지 않는다
    "DATABASE_REQUIRE_SSL": "false",
    "JWT_SECRET_KEY": secrets.token_urlsafe(32),
    "ATTENDANCE_CODE_SECRET": secrets.token_urlsafe(32),
    "DB_ENC_KEY": TEST_ENC_KEY,
    "DEMO_MODE": "true",
    "DEMO_NOW": "2026-12-21T10:00:00+09:00",
    "DEMO_AUTO_SEED": "false",            # 테스트는 자동 준비를 켜지 않는다(STEP 10 테스트가 함수를 직접 부른다)
    "URGENT_LUNCHBOX_CUTOFF": "",
})

ADMIN, USER_A, USER_B, USER_C, USER_D = "admin_junggu", "user_a", "user_b", "user_c", "user_d"
HH_A, HH_B, HH_C, HH_D = 1, 2, 3, 4
INST_LB_SINDANG, INST_FM_SINDANG, INST_LB_JUNGNIM, INST_FM_JUNGNIM = 1, 2, 3, 4
OLD_RISK = {"risk_score", "risk_level", "predicted_d_day"}
RISK_DAY_KEYS = {"baseline_risk", "projected_risk", "factors", "risk_band"}

def new_key() -> str:
    return str(uuid.uuid4())

def H(token: str, idem: str | None = None) -> dict:
    headers = {"Authorization": f"Bearer {token}"}
    if idem:
        headers["Idempotency-Key"] = idem
    return headers

def set_clock(iso: str) -> None:
    from app.core import clock
    clock.set_business_now(datetime.fromisoformat(iso))

def login(client, login_id: str, password: str | None = None) -> str:
    r = client.post("/api/auth/login", json={"login_id": login_id, "password": password or TEST_PASSWORD})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]

def q(_sql: str, **params) -> list[dict]:
    """테스트 DB 직접 조회·변경(사전 데이터, 검증용). 앱 코드에서는 쓰지 않는다."""
    from sqlalchemy import text
    from app import database
    with database.get_engine().begin() as conn:
        res = conn.execute(text(_sql), params)
        return [dict(r) for r in res.mappings()] if res.returns_rows else []

def attendance_code(institution_id: int, d: date) -> str:
    secret = os.environ["ATTENDANCE_CODE_SECRET"]
    digest = hmac.new(secret.encode(), f"{institution_id}|{d.isoformat()}".encode(), hashlib.sha256).digest()
    return str(int.from_bytes(digest[:4], "big") % 10000).zfill(4)

def body_once(service_type, institution_id, d, meal_slot="LUNCH", place_id=None) -> dict:
    return {"service_type": service_type, "request_type": "ONCE", "institution_id": institution_id,
            "place_id": place_id, "start_date": d, "end_date": d, "repeat_days": [], "meal_slot": meal_slot}

def body_recurring(service_type, institution_id, start, end, days, meal_slot="LUNCH") -> dict:
    return {"service_type": service_type, "request_type": "RECURRING", "institution_id": institution_id,
            "place_id": None, "start_date": start, "end_date": end, "repeat_days": days, "meal_slot": meal_slot}
```

## 4. tests/conftest.py (이 모양대로 만든다)

```python
from tests.helpers import *          # 반드시 맨 위: 환경변수를 먼저 넣는다
from tests import helpers
import psycopg2, pytest, httpx, asyncio
from sqlalchemy.engine import make_url
from fastapi.testclient import TestClient

from app import database
database.configure_engine(helpers.TEST_URL, require_ssl=False)
from app.main import app             # 엔진 설정 뒤에 import
from app import auth, sse
from app.core import clock, attendance

SEED_SRC = helpers.ROOT / "deundeun_build" / "db" / "03_seed_demo.sql"
SEED_TEST = helpers.ROOT / "tests" / "sql" / "03_seed_test.sql"

def _write_test_seed() -> None:
    sql = SEED_SRC.read_text(encoding="utf-8")
    sql = sql.replace("'__SET_DB_ENC_KEY__'", f"'{helpers.TEST_ENC_KEY}'")
    sql = sql.replace("'__SET_DEMO_PASSWORD__'", f"'{helpers.TEST_PASSWORD}'")
    assert "'__SET_" not in sql
    SEED_TEST.parent.mkdir(parents=True, exist_ok=True)
    SEED_TEST.write_text(sql, encoding="utf-8")

def reseed() -> None:
    dsn = make_url(helpers.TEST_URL).set(drivername="postgresql").render_as_string(hide_password=False)
    conn = psycopg2.connect(dsn, sslmode="disable")
    try:
        with conn, conn.cursor() as cur:
            cur.execute(SEED_TEST.read_text(encoding="utf-8"))   # 인자 없이 실행(% 치환 없음)
    finally:
        conn.close()

_write_test_seed()

@pytest.fixture(scope="session")
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c

@pytest.fixture(autouse=True)
def fresh_state():
    reseed()
    clock.clear_holiday_cache()
    clock.reset_clock()
    auth.reset_login_limits()
    sse.reset_subscribers()
    attendance.reset_attempts()        # attendance 모듈은 STEP 5에서 생긴다. STEP 1~4에서는 이 줄과 import를 빼 둔다
    set_clock("2026-12-21T10:00:00+09:00")
    yield

@pytest.fixture
def anyio_backend():
    return "asyncio"

@pytest.fixture
def events(monkeypatch):
    """publish_event 호출을 기록한다. 경로는 sse.send_events → 모듈 전역 publish_event로 부르므로 여기서 잡힌다."""
    sent = []
    async def _record(channel, event, data):
        sent.append((channel, event, data))
    monkeypatch.setattr(sse, "publish_event", _record)
    return sent

async def concurrent_post(path: str, json_body: dict, headers_list: list[dict]) -> list[httpx.Response]:
    """같은 요청을 동시에 보낸다(T17, T24, T43). 요청한 쪽 주소는 127.0.0.1이다."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        return await asyncio.gather(*[ac.post(path, json=json_body, headers=h) for h in headers_list])
```
- 테스트 파일에서는 `from tests.helpers import *`와 `from tests.conftest import concurrent_post`를 쓴다.
- `TestClient`가 보내는 요청의 주소는 `"testclient"`, `httpx.ASGITransport`는 `"127.0.0.1"`이다. STEP 10의 접속 제한 테스트가 이 차이를 쓴다.
- `tests/test_risk_model.py`(STEP 7)는 `unittest`로 쓰고 위 파일들을 import하지 않는다. pytest로 함께 돌릴 때도 `fresh_state`가 붙지만 영향은 없다.

## 5. 테스트 쓰는 법

- 파일 이름: §1. 함수 이름에 번호를 넣는다: `def test_T05_free_meal_once_confirmed(client): ...`. AI 모듈 시험은 `test_R01_...`.
- 표의 "/"로 나뉜 시나리오는 각각 따로 검사한다(한 함수 안에서 차례로 해도 된다).
- 오류는 상태 코드와 `r.json()["detail"]["code"]`를 둘 다 확인한다. `failed_dates`는 `{(f["date"], f["reason"]) for f in ...}`에 기대값이 **들어 있는지**로 확인한다(I-01).
- 사전 데이터는 될 수 있으면 **API로 만든다**. 마감 때문에 API로 못 만들면 `set_clock`으로 시각을 앞으로 돌려 만들고 다시 돌린다. 그래도 안 되면 `q("UPDATE …")`로 넣는다(예: 정원 값, 운영 요일).
- 동시성 테스트는 `@pytest.mark.anyio` + `async def` + `concurrent_post`. 끝나고 `q("SELECT count(*) …")`로 DB 행 수를 센다.
- 시간을 앞으로 보낼 때는 `set_clock`만 쓴다. `time.sleep`을 쓰지 않는다(AI 300ms 시험만 예외). 로그인 잠금의 "10분 뒤"는 `monkeypatch.setattr(auth, "_mono", lambda: 기준 + 601)`.
- 감사 실패(T39)는 `monkeypatch.setattr(<그 서비스 모듈>, "write_audit", 예외를 내는 함수)`. 서비스 모듈은 `from app.core.audit import write_audit`로 가져오므로 **그 서비스 모듈의 이름**을 바꿔야 잡힌다.
- 위험 지수 시험에서 AI를 바꿔 끼울 때는 `from app.core import risk` 뒤 `monkeypatch.setattr(risk, "predict_week_risk", …)` 또는 `"predict_week_for_display"`. 300ms 초과는 `import app.ai as ai_module; monkeypatch.setattr(ai_module, "predict_week_risk", 느린 함수)`.
- N27·N28·프로필 테스트는 `"Cache-Control"` 헤더가 `no-store`인지 본다.
- 기대값을 바꿔서 통과시키지 않는다. 표와 구현이 다르면 구현을 고치고, 표가 틀렸다고 보이면 멈추고 보고한다.

## 6. 실행

```bash
pytest -q                                  # 전부(성능 제외)
pytest -q tests/test_step4_requests.py     # 한 파일
pytest -q -k T17                           # 한 테스트
pytest -m perf -s                          # STEP 9 성능 확인만
python -S -m unittest -v tests.test_risk_model   # STEP 7 AI 모듈만(DB 없이)
```
- 실패하면 **실패한 테스트 하나만** 다시 돌리면서 고친다. 전체는 단계 끝에 한 번 돌린다.
- 보고에는 단계 끝 `pytest -q`의 마지막 줄을 그대로 붙인다.
