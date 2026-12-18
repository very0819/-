# 03. 공통 구현 규약 (모든 단계에서 지킨다)

- 이 파일은 **명세가 정하지 않은 "어떻게 만들지"**를 하나로 정한다. 단계마다 새로 정하지 말고 여기를 따른다.
- 우선순위: `db/*.sql`(이름) > `spec/v5.3_변경.md` > `spec/DeundeunHankki_Core_Spec_v5.md`(동작) > 이 파일(구조·해석) > 단계 문서. 아래 것이 위 것과 다르게 읽히면 위를 따르고 보고한다.
- §9 "해석"은 명세가 말하지 않는 빈칸을 팀장이 정한 것이다. 그대로 구현한다.

---

## 1. 저장소와 파일 구성

새 저장소 맨 위에 이 묶음을 `deundeun_build/` 폴더로 둔다(읽기 전용, 고치지 않는다).

```
deundeun-core/                        ← 새 git 저장소
  AGENTS.md  CLAUDE.md                ← deundeun_build/repo_template/에서 복사
  pytest.ini  requirements.txt  .env.example  .gitignore
  DeundeunHankki_Risk_Data.json       ← deundeun_build/ai/에서 복사(AI 계수, STEP 7)
  run-local.ps1                       ← STEP 10
  deundeun_build/                     ← 이 묶음
  app/
    __init__.py                       빈 파일
    main.py                           앱 생성, lifespan, 미들웨어, CORS, 예외 처리기, 라우터 등록, 웹 파일(STEP 10)
    config.py                         환경변수 → settings 객체
    database.py                       엔진·세션, 시연 스키마 연결(STEP 10)
    auth.py                           JWT 발급·검증, 의존성, 로그인 서비스, 로그인 실패 제한
    sse.py                            구독 레지스트리·publish_event(STEP 1), 스트림(STEP 9)
    demo_bootstrap.py                 STEP 10: 시연 스키마 자동 준비
    ai/
      __init__.py                     STEP 7: 위험 지수 모듈(이 파일 하나)
    core/
      __init__.py                     빈 파일
      settings.py                     업무 상수 전부(§1.3)
      clock.py                        업무 시계, 근무일, 근무시간, 공휴일 캐시
      errors.py                       ApiError, 예외 처리기
      audit.py                        write_audit
      locks.py                        lock_household, lock_institution
      schemas.py                      요청 Pydantic 모델
      schemas_out.py                  응답 Pydantic 모델
      households.py                   STEP 2: 등록·재설정·프로필·감사 조회 / STEP 4: 관제 행(get_household_rows)
      dates.py                        STEP 3: 날짜 범위, 배송일, 마감, 운영일, 배식 시간, 정보 상태
      policies.py                     STEP 3: 정책 목록, get_policy_status
      institutions.py                 STEP 3: 기관 목록, get_institution
      requests.py                     STEP 4: 신청 생성(N1·N2), 멱등, schedule_out
      approvals.py                    STEP 4: 대기 목록·승인·거절·취소·supersede_plans
      history.py                      STEP 4: 신청 내역(N29·N30)
      links.py                        STEP 5: 기관 링크, 표시·관리 화면, 정원
      attendance.py                   STEP 5: 출석
      sos.py                          STEP 6: 식사 체크·SOS·후속 처리·긴급 도시락
      risk.py                         STEP 8: AI 연결, 위험 단계
      schedule.py                     STEP 8: get_support_schedule, 필요 끼니, 식사 확인
      home.py                         STEP 8: 관제 목록 / STEP 9: 홈, 지역 공백
      places.py                       STEP 9: 지도 검색, place_items
      routes_system.py  routes_auth.py  routes_admin.py  routes_app.py  routes_inst.py  routes_sse.py
    web/                              프론트 범위. 있을 때만 서버가 준다(STEP 10)
  scripts/
    verify_demo_login.py              STEP 10: 실제 시연 서버 확인용(읽기만)
  tests/
    __init__.py  helpers.py  conftest.py
    sql/03_seed_test.sql              ← conftest가 매번 만든다(.gitignore)
    test_step1_auth.py … test_step10_demo.py, test_risk_model.py, test_step9_perf.py
```

- 경로 파일 6개는 **`app/core/` 안**에 둔다(`app/`가 아니다).
- **모듈 이름과 함수 이름은 이 표와 단계 문서의 "만들 파일과 함수"를 그대로 쓴다.** 다른 모듈로 옮기거나, 나누거나, 이름을 바꾸지 않는다. 테스트가 `monkeypatch.setattr(<그 모듈>, "<그 이름>", …)`으로 바꿔 끼우기 때문에 이름이 다르면 테스트가 잡지 못한다. 파일이 길어져도 나누지 않는다.
- 위 표에 없는 `.py` 파일을 `app/` 안에 만들지 않는다(예: `accounts.py`, `needs.py`, `cancels.py`, `mealchecks.py`, `auditlog.py`, `routes_helpers.py`는 만들지 않는다. 그 기능은 표의 모듈에 넣는다).
- 명세 §3.1의 `app/core/{routes,service,schemas,settings}.py`를 기능별로 나눈 것이다(명세가 허용).
- ORM 모델 클래스를 만들지 않는다. SQL은 모두 `sqlalchemy.text()`와 바인딩 값으로 쓴다.

### 1.1 코드 작성 규칙
| 규칙 | 내용 |
|---|---|
| 한 줄 한 문장 | `;`로 문장을 잇지 않는다. `if x: return y`처럼 콜론 뒤에 문장을 붙이지 않는다. 한 줄은 120자 이하 |
| 이름 | 단계 문서의 이름 그대로. 그 밖의 지역 변수도 한 글자 이름(`h`, `s`, `r`)을 쓰지 않는다. 예외: `db`, 반복문의 `i`, `d`(날짜) |
| 타입 힌트 | 단계 문서에 시그니처가 있는 함수는 그 시그니처 그대로 |
| 독스트링 | 서비스 함수(경로가 부르는 함수)마다 한 줄. 어느 명세 항목인지 적는다(예: `"""N4 승인. 명세 §10.2 N4, I-12."""`) |
| SQL | 여러 줄 문자열로 쓰고, 칸 이름을 `SELECT *` 대신 적는다. 예외: 잠근 뒤 다시 읽는 `SELECT *`(§2 잠금), 기관 행 전체 |
| SQL 문자열 고치기 금지 | 실행 직전에 SQL 문자열을 치환·조립하지 않는다(`.replace(...)`, 스키마 이름 끼워 넣기 금지). 바뀌는 것은 바인딩 값뿐이다. 예외: STEP 10의 `seed_body`가 시드 파일을 자르는 것 |
| 예외 | `except Exception:`은 단계 문서가 적은 곳(SSE 발행 실패, AI 호출, 지도 수요 기록, 헬스 체크)에서만 쓴다 |
| 주석 | 명세에 없는 동작을 주석으로 설명하지 않는다. 이유가 필요한 곳만 짧게 |
| 출력 | `print`를 앱 코드에 쓰지 않는다. 로그는 `logging`(비밀값·SQL 인자 금지) |

### 1.2 단계 완료 = 실제로 돌린 테스트
- 단계를 시작하기 전에 테스트 DB에 닿는지 확인한다: `python -c "import psycopg2, os; psycopg2.connect(os.environ['TEST_DATABASE_URL'].replace('+psycopg2',''), sslmode='disable').close(); print('ok')"`(`.env`를 읽지 않으므로 `TEST_DATABASE_URL`을 환경변수로 넣는다).
- 이것이 실패하거나 `pip install -r requirements.txt`가 안 되는 환경이면 **코드를 쓰지 않고 멈춘다.** 보고에 "테스트 실행 불가: (이유)"만 적는다. 테스트 없이 코드만 만들어 단계를 끝내지 않는다.
- 보고의 "통과한 테스트"에는 `pytest -q`의 마지막 줄(예: `52 passed in 31.2s`)을 그대로 붙인다. 이 줄이 없으면 그 단계는 끝나지 않은 것이다.

### 1.3 업무 상수 (`app/core/settings.py`, STEP 1에서 전부 만든다)
```python
from datetime import time

BUSINESS_TZ_NAME = "Asia/Seoul"
WORK_START = time(9, 0)
WORK_END = time(18, 0)
WORK_DAYS = (1, 2, 3, 4, 5)                     # ISO 요일. 공휴일은 holidays 표
ONCE_RANGE_DAYS = 6                             # 단건: 오늘~오늘+6
RECURRING_RANGE_DAYS = 13                       # 정기: 오늘~오늘+13
LUNCHBOX_DEADLINE_TIME = time(18, 0)            # 배송일 전날 18:00 (신청·취소)
FREE_MEAL_CANCEL_TIME = time(18, 0)             # 이용일 전날 18:00 (취소)
DEFAULT_OPERATING_DAYS = (1, 2, 3, 4, 5)
DEFAULT_MEAL_WINDOW = {"BREAKFAST": (time(7, 30), time(9, 0)),
                       "LUNCH": (time(11, 30), time(13, 0)),
                       "DINNER": (time(17, 30), time(19, 0))}
LUNCHBOX_DEFAULT_MEAL_SLOT = "LUNCH"
MEAL_CHECK_GRACE_MINUTES = 30
ATTENDANCE_CODE_DIGITS = 4
ATTENDANCE_MAX_WRONG = 5
MEAL_CARD_UNIT_PRICE = 10000
DEFAULT_MONTHLY_VOUCHER_LIMIT = 150000
REPEATED_NO_SHOW_DAYS = 14
REPEATED_NO_SHOW_COUNT = 2
PLACES_MAX_RADIUS_M = 5000
HOME_RECOMMEND_RADIUS_M = 1000
HOME_RECOMMEND_LIMIT = 3
RECENT_UNMET_LIMIT = 20
AUDIT_LIST_LIMIT = 50
SCHEDULE_DEFAULT_DAYS = 7                       # N9·N10 기본
SCHEDULE_LIST_DEFAULT_DAYS = 14                 # N29·N30 기본
SCHEDULE_QUERY_MAX_DAYS = 14
LOGIN_MAX_WRONG = 5
LOGIN_WINDOW_SECONDS = 600
LOGIN_LOCK_SECONDS = 600
LOGIN_ID_MAX_TRIES = 5
PASSWORD_LENGTH = 10
AI_TIMEOUT_MS = 300
AI_WINDOW_DAYS = 7                              # 위험 지수를 계산하는 날짜 수(오늘 포함)
RISK_BAND_THRESHOLDS = {"ADULT": (35, 70), "CHILD": (40, 80)}   # (MEDIUM 시작, HIGH 시작)
NIGHT_START = time(18, 0)                       # 지도 수요 기록 시간대: 이후 NIGHT
NIGHT_END = time(8, 0)                          # 이전 NIGHT
SLOTS = ("BREAKFAST", "LUNCH", "DINNER")
SLOT_ORDER = {"BREAKFAST": 0, "LUNCH": 1, "DINNER": 2}
```
- 이 값들을 다른 파일에 숫자로 다시 쓰지 않는다. 단계마다 확인한다:
  `grep -rnE "time\(18|time\(9|10000|150000|days=6|days=13|>= ?(35|40|60|70|80)\b" app/ --include=*.py | grep -v "app/core/settings.py" | grep -v "app/ai/"`
  결과가 비어 있어야 한다.

## 2. 설정·DB 연결

### config.py
- `load_dotenv(override=False)`를 먼저 부른다. 이미 있는 환경변수(테스트·실행 스크립트가 넣은 값)가 이긴다.
- `settings`는 모듈 전역 객체 하나다. 값은 **요청 때마다 `settings.xxx`로 읽는다**(테스트가 `monkeypatch.setattr(settings, "demo_mode", False)`로 바꿀 수 있게). 함수 기본값이나 모듈 상수로 복사해 두지 않는다.
- 필드: `database_url, database_require_ssl(bool, 기본 True), jwt_secret_key, jwt_algorithm("HS256"), db_enc_key, ai_api_key(None), frontend_origins(list), attendance_code_secret, beneficiary_token_ttl_days(30), admin_token_ttl_hours(8), urgent_lunchbox_cutoff(time|None), demo_mode(bool, 기본 False), demo_now(datetime|None), demo_auto_seed(bool, 기본 False)`.
- bool 환경변수는 소문자로 바꿔 `"true"`일 때만 True.
- 필수 값(`DATABASE_URL`, `JWT_SECRET_KEY`, `DB_ENC_KEY`, `ATTENDANCE_CODE_SECRET`, 그리고 `DEMO_MODE=true`일 때 `DEMO_NOW`)이 없으면 `RuntimeError("필수 환경변수 없음: JWT_SECRET_KEY")`처럼 **이름만** 알리고 멈춘다. 값은 출력하지 않는다.
- `DEMO_NOW`는 `datetime.fromisoformat`. 시간대가 없으면 `RuntimeError("DEMO_NOW에 시간대(+09:00)가 필요합니다")`.
- `URGENT_LUNCHBOX_CUTOFF`: 빈 문자열이면 `None`, 있으면 `datetime.time`.

### database.py
```python
_engine = None
_Session = sessionmaker(autoflush=False, expire_on_commit=False)
_demo_schema: str | None = None
_demo_listener = None

def configure_engine(url: str, *, require_ssl: bool) -> None:
    global _engine
    _engine = create_engine(url, pool_size=5, max_overflow=2, pool_pre_ping=True,
                            connect_args={"sslmode": "require" if require_ssl else "disable"},
                            hide_parameters=True, echo=False)
    _Session.configure(bind=_engine)

def is_configured() -> bool: ...          # _engine is not None
def get_engine(): ...
def new_session() -> Session: ...
def demo_active() -> bool: ...            # _demo_schema is not None (STEP 1부터. STEP 10 전에는 늘 False)
def demo_schema() -> str | None: ...
def activate_demo_schema(schema: str) -> None: ...    # STEP 10
def deactivate_demo_schema() -> None: ...             # STEP 10, 테스트용
```
- `main.py` lifespan: `if not database.is_configured(): database.configure_engine(settings.database_url, require_ssl=settings.database_require_ssl)`. 테스트는 conftest가 먼저 테스트 DB로 설정하므로 lifespan이 덮어쓰지 않는다.
- `database.py`에 SQL 실행 도우미(`one`, `rows` 같은)를 두지 않는다. 서비스는 `db.execute(text(...), {...})`를 직접 쓴다.

### 세션 쓰는 법
- 쓰기: `with new_session() as db, db.begin():` 한 블록이 트랜잭션 하나다. 블록 안에서 `commit()`을 부르지 않는다.
- 읽기만: `with new_session() as db:`.
- 인증 의존성은 자기 세션을 열고 조회 직후 닫는다(명세 §3.4).

### 잠금 (core/locks.py, 명세 §9.1)
```python
def lock_household(db, household_id) -> bool:   # 없으면 False
    row = db.execute(text("SELECT household_id FROM households WHERE household_id=:h FOR NO KEY UPDATE"),
                     {"h": household_id}).first()
    return row is not None

def lock_institution(db, institution_id) -> dict | None:   # 잠근 뒤 최신 행을 돌려준다
    return db.execute(text("SELECT * FROM institutions WHERE institution_id=:i FOR UPDATE"),
                      {"i": institution_id}).mappings().first()
```
- 순서는 항상 가구 → 기관. 잠근 뒤 판단에 쓰는 행은 **잠근 다음에 다시 SELECT한 값**을 쓴다.

### SQL 값 넘기기
- 배열: `CAST(:days AS SMALLINT[])`, `= ANY(CAST(:ids AS BIGINT[]))`에 파이썬 list. UUID: `CAST(:key AS UUID)`에 문자열.
- 시각: KST가 붙은 aware `datetime`을 넘긴다. DB에서 받은 `TIMESTAMPTZ`는 응답 전에 `to_kst(dt)`로 바꾼다(Supabase 세션 시간대가 UTC라서 그대로 내보내면 `+00:00`이 된다).
- `IntegrityError`의 제약 이름은 `e.orig.diag.constraint_name`으로 본다. 쓰는 이름:
  - `users_login_id_key` (N27이 자동 생성한 아이디가 겹침 → 새 아이디로 다시 시도)
  - `uq_support_requests_idempotency` (신청 멱등 키)
  - `uq_support_schedules_occupied_slot` (칸 점유)
  - `uq_institution_links_active` (활성 링크)
  - `uq_meal_logs_household_request` (SOS 멱등 키, `ON CONFLICT`로 처리하므로 보통 예외가 안 난다)

## 3. 경로(라우트) 모양

모든 경로 함수는 `async def`이고, DB 일은 서비스 함수(동기)를 `run_in_threadpool`로 돌린다. SSE는 서비스가 돌려준 이벤트를 **커밋 뒤에** 보낸다.

```python
from app import sse

@router.post("/api/app/support-requests", response_model=SupportRequestOut)
async def create_support_request_app(body: SupportRequestIn,
                                     user: CurrentUser = Depends(require_beneficiary),
                                     idem: str | None = Header(None, alias="Idempotency-Key")):
    result, events = await run_in_threadpool(requests.create_request, user, body, idem, None)
    await sse.send_events(events)
    return result
```
- 서비스 함수는 `(응답 dict, 이벤트 목록)`을 돌려준다. 이벤트는 `(channel, event, data)` 튜플이다.
- `sse.send_events(events)`는 `app/sse.py`에 있다(STEP 1). 안에서 `await publish_event(...)`를 모듈 전역 이름으로 부르고, 예외는 이벤트 이름만 로그에 남기고 삼킨다.
- 채널 이름은 두 가지뿐: `"admin"`, `f"household:{household_id}"`.
- `SCHEDULE_CHANGED`, `SOS_RESOLVED`는 두 채널에 모두 보낸다. `EMERGENCY_SOS`는 `"admin"`에만.
- 이벤트 만들기 도우미(`app/sse.py`): `schedule_changed(household_id, support_request_id, schedule_ids, date_from, date_to, change) -> list[tuple]`.
- `response_model`에는 명세 필드 이름 그대로의 Pydantic 모델(`schemas_out.py`)을 쓴다. 명세에 없는 필드를 넣지 않는다.
- 요청 본문 모델은 `model_config = ConfigDict(extra="forbid")`. N1에 `household_id`가 오면 422가 된다.
- `Cache-Control: no-store`가 필요한 경로(명세 §13)는 `Response` 인자를 받아 `response.headers["Cache-Control"] = "no-store"`.

## 4. 오류 응답 (core/errors.py)

```python
class ApiError(Exception):
    def __init__(self, status: int, code: str, *, message: str | None = None, reason: str | None = None,
                 failed_dates: list | None = None, existing: dict | None = None):
        ...
```
- 처리기는 `{"detail": {...}}`로 내보내고, 값이 `None`인 칸은 넣지 않는다(명세 §10.0).
- 처리기 4개를 `main.py`에서 등록한다.
  1. `ApiError` → 그 상태와 본문
  2. `RequestValidationError` → 422 `{"detail": {"code": "VALIDATION_ERROR", "message": "입력 형식 오류"}}`. **Pydantic 오류 목록을 그대로 내보내지 않는다**(로그인 비밀번호가 `input`으로 되돌아온다).
  3. `sqlalchemy.exc.OperationalError`, `sqlalchemy.exc.InterfaceError` → 503 `{"detail": {"code": "DB_UNAVAILABLE"}}`. `IntegrityError`는 여기서 잡지 않는다(서비스가 잡는다).
  4. 그 밖의 예외는 FastAPI 기본(500)에 맡긴다. 로그에 SQL 인자를 남기지 않는다.
- 상태 코드 규칙은 명세 §5.6. 업무 규칙 위반에 403을 쓰지 않는다. 예외: 시연 모드 접속 제한(STEP 10)의 403.

## 5. 업무 시계 (core/clock.py, 명세 §3.6)

```python
KST = ZoneInfo("Asia/Seoul")
def business_now() -> datetime          # KST aware
def business_today() -> date
def set_business_now(dt: datetime) -> None   # N26, 테스트에서 사용. 기준 시각과 그때의 time.monotonic()을 함께 저장
def reset_clock() -> None                # DEMO_NOW로 되돌림 (테스트 fixture)
def holiday_set() -> set[date]           # holidays 표 전체, 처음 한 번 짧은 세션으로 읽고 캐시
def clear_holiday_cache() -> None
def is_holiday(d) / is_work_day(d) / is_work_hours(dt)
def prev_work_day(d) -> date             # d보다 앞의 가장 가까운 근무일
def to_kst(dt) -> datetime
```
- `DEMO_MODE=false`면 `datetime.now(KST)`. `true`면 `기준 시각 + (지금 monotonic − 기준 monotonic)`.
- 근무시간: 근무일이고 `WORK_START <= 시각 < WORK_END`.
- `datetime.now()`, `date.today()`를 업무 판단에 쓰지 않는다. `grep -rn "datetime.now\|date.today" app/`에 `app/core/clock.py`만 나와야 한다.
- 업무 시계를 쓰지 않는 곳: JWT `iat`·`exp`, 감사 생성 시각, 링크 `created_at`·`revoked_at`, 로그인 잠금 시간, AI 모듈의 300ms 측정.

## 6. 감사 기록 (core/audit.py)

```python
def write_audit(db, *, actor_user_id: int | None, actor_role: str, action_type: str,
                target_table: str | None, target_id: int | None, summary: str = "") -> None:
    db.execute(text("""INSERT INTO audit_logs (actor_user_id, actor_role, action_type, target_table, target_id, summary)
                       VALUES (:u, :r, :a, :t, :i, :s)"""), {...})
```
- 서비스 모듈은 `from app.core.audit import write_audit`로 가져와 `write_audit(...)`로 부른다(테스트가 `<서비스 모듈>.write_audit`를 바꿔 끼운다). 다른 감사 도우미 함수를 만들지 않는다.
- 칸 이름은 SQL 그대로: `action_type`(명세의 "action"), `actor_role`은 `ADMIN`/`BENEFICIARY`/`INSTITUTION_LINK`/`SYSTEM`.
- 반드시 업무 쓰기와 **같은 트랜잭션 안에서** 부른다. 실패하면 전체가 롤백된다.
- `summary`에는 명세 §12의 코드 형식만 쓴다. 이름·자유문·비밀번호를 넣지 않는다.
- `EMERGENCY_SOS`는 DB 트리거가 쓴다. 앱이 쓰지 않는다.

## 7. 인증 (app/auth.py, 명세 §5)

```python
@dataclass
class CurrentUser:
    user_id: int; role: str; household_id: int | None; token_version: int
    exp: int          # 토큰 만료(유닉스 초). SSE가 만료 시 연결을 닫을 때 쓴다

def signing_key() -> str
def issue_token(user_id, role, household_id, token_version) -> str
def login(login_id: str, password: str) -> dict
def refresh(user: CurrentUser) -> dict
def force_logout(admin: CurrentUser, household_id: int) -> dict                    # N24
def get_current_user(cred = Depends(HTTPBearer(auto_error=False))) -> CurrentUser   # 동기 함수
def require_admin(user = Depends(get_current_user)) -> CurrentUser                    # 아니면 403 FORBIDDEN
def require_beneficiary(user = Depends(get_current_user)) -> CurrentUser              # 아니면 403, 가구 없으면 403
def require_household(user: CurrentUser, household_id: int) -> None                   # 본인 가구 아니면 403
```
- `signing_key()`: `database.demo_active()`가 거짓이면 `settings.jwt_secret_key`. 참이면 `hmac.new(settings.jwt_secret_key.encode(), ("deundeun-demo:" + database.demo_schema()).encode(), hashlib.sha256).hexdigest()`(v5.3 V11). 발급·검증 모두 이 함수를 그때그때 부른다.
- 토큰 클레임: `sub`=**문자열** `str(user_id)`(PyJWT 2.10부터 `sub`가 문자열이 아니면 검증 실패), `role`, `hid`, `tv`, `iat`, `exp`.
- `iat`·`exp`는 `int(time.time())` 기준(실제 시각). `datetime.now()`를 쓰지 않는다.
- 검증: `jwt.decode(token, signing_key(), algorithms=[settings.jwt_algorithm], options={"require": ["exp", "iat", "sub"]})`.
  - 헤더 없음·형식 오류·서명 오류 → 401 `UNAUTHORIZED`, 만료 → 401 `TOKEN_EXPIRED`.
  - 짧은 세션으로 `SELECT u.token_version, u.role, h.household_id FROM users u LEFT JOIN households h ON h.user_id=u.user_id WHERE u.user_id=:uid` → 행 없음 401 `UNAUTHORIZED`, `tv` 다름 401 `TOKEN_REVOKED`.
  - `household_id`는 토큰의 `hid`가 아니라 **이 조회 결과**를 쓴다(명세 §5.2).
- 로그인 실패 제한: 모듈 전역 dict `{login_id: [실패 시각들]}`과 `{login_id: 잠금 끝 시각}`을 `threading.Lock` 하나로 보호한다. 잠금은 dict를 읽고 쓰는 동안만 잡고, **DB 조회 중에는 잡지 않는다.** 시각은 `_mono()`(= `time.monotonic()`을 감싼 함수, 테스트가 바꿔 끼운다). `reset_login_limits()`, `clear_login_limit(login_id)`, `is_locked(login_id)`, `record_failure(login_id)`를 둔다.

## 8. 상태·서비스 공통 도우미

- `display_status(row, today, now, meal_end=None)` 한 함수(`dates.py`)에서만 계산한다(명세 §7.2). `EXPIRED`의 기준일은 LUNCHBOX면 배송일.
- 끼니 순서: `settings.SLOT_ORDER`.
- 응답의 날짜는 `YYYY-MM-DD`, 시각은 `to_kst()`를 거친 aware datetime(Pydantic이 `+09:00`으로 직렬화).
- 메모리 상태를 가진 모듈은 테스트용 초기화 함수를 둔다: `auth.reset_login_limits()`, `attendance.reset_attempts()`, `sse.reset_subscribers()`, `clock.reset_clock()`, `clock.clear_holiday_cache()`.
- AI 모듈(`app.ai`)을 import하는 곳은 `app/core/risk.py` 하나뿐이다. 다른 모듈은 `risk`를 거친다.

## 9. 해석 (명세가 말하지 않는 빈칸, 팀장 결정)

| # | 주제 | 정한 것 |
|---|---|---|
| I-01 | `failed_dates` 항목 | (날짜, 끼니, 사유) 조합마다 한 항목. 한 날짜에 사유가 둘이면 두 항목. 날짜 오름차순, 같은 날짜는 명세 §8.6 6번의 검사 순서 |
| I-02 | 마감 "지남" | `business_now() >= 마감 시각`이면 지남. 긴급 마감도 같다(`>=`면 `AFTER_CUTOFF`) |
| I-03 | 배식 시간 안 | `시작 <= 현재 시각 <= 종료`. 출석 미확인은 `현재 > 종료 + 30분` |
| I-04 | 근무시간 | 근무일이고 `09:00 <= 시각 < 18:00` |
| I-05 | 422 검사 순서 | ① 형식(`VALIDATION_ERROR`: 단건인데 start≠end, 정기인데 start>end, 기관 필수 누락 등) ② `INVALID_REPEAT_DAYS`(단건에 값 있음, 정기에 비었음·1~7 밖·중복) ③ `PAST_DATE` ④ `OUT_OF_RANGE` ⑤ `NO_MATCHING_DATES` |
| I-06 | 정책 판정 사용 | N1·N2: 그 서비스가 `INELIGIBLE`이면 409 `INELIGIBLE`(세 서비스 모두). `UNKNOWN`이면 `warnings`에 `ELIGIBILITY_UNKNOWN`(세 서비스 모두). 검사 위치는 멱등 키 확인 뒤, 잠금 전 |
| I-07 | 기관·가맹점 입력 | LUNCHBOX·FREE_MEAL은 `institution_id` 필수(없으면 422 `VALIDATION_ERROR`). 기관이 없거나 `is_active=false`거나 `service_type`이 다르면 404 `NOT_FOUND`. MEAL_CARD에 `institution_id`가 오면 422. `place_id`가 있으면 `meal_places`에 있어야 한다(없으면 404) |
| I-08 | 멱등 재확인 | 신청·긴급은 가구를 잠근 **직후** 멱등 키를 한 번 더 조회한다. 동시에 온 같은 키 요청이 칸 점유 오류로 끝나지 않고 `deduplicated=true`를 받게 하기 위해서다 |
| I-09 | 중복 응답 | DB에 있는 그 신청과 회차로 응답을 다시 만든다. `warnings`도 다시 계산한다 |
| I-10 | MEAL_CARD 회차 칸 | `delivery_date=null`, `cancel_deadline=null`, `deadline_info=null`, `institution_name=null`(가맹점 이름은 N29·N30의 `place_name`) |
| I-11 | `can_cancel` | 수혜자 기준. 상태가 PENDING·CONFIRMED·PLANNED이고, 긴급이 아니고, (취소 마감이 없거나 `business_now() < 취소 마감`) |
| I-12 | N4 결과 | 대상(기준일 ≥ 오늘인 PENDING)이 있으면 승인. 없을 때: PENDING이 0개이고 CONFIRMED가 1개 이상이면 200 `already=true`, PENDING이 있지만 모두 만료면 409 `REQUEST_EXPIRED`, 그 밖은 409 `INVALID_STATE_TRANSITION` |
| I-13 | N5 응답·결과 | 응답 `{support_request_id, schedules, already}`. 만료된 것까지 PENDING 전부를 REJECTED로 바꾼다. PENDING이 0개이고 REJECTED가 1개 이상이면 200 `already=true`, 그 밖은 409 `INVALID_STATE_TRANSITION` |
| I-14 | N7·N8 응답·결과 | 응답 `{schedule_id, status, display_status, already}`. 이미 CANCELLED면 200 `already=true`. 다른 종료 상태(ATTENDED, NO_SHOW, REJECTED, SUPERSEDED)는 409 `INVALID_STATE_TRANSITION` |
| I-15 | SSE `SUPERSEDED` | 한 처리에서 PLANNED가 SUPERSEDED로 바뀌면 본래 이벤트 뒤에 `change=SUPERSEDED` 이벤트를 한 번 더 보낸다 |
| I-16 | 홈 `next_support` | `service_date >= 오늘`, 상태 CONFIRMED·PENDING(만료 제외)·PLANNED, 정렬은 날짜 → 끼니 순서 → `schedule_id` |
| I-17 | 홈 `week.days` | 각 날짜 항목에 위험 칸 4개(`baseline_risk`, `projected_risk`, `factors`, `risk_band`)를 넣는다(v5.3 V1) |
| I-18 | 홈 추천 | `fn_nearby_meal_places(가구 lat, lng, HOME_RECOMMEND_RADIUS_M, NULL)`의 앞 `HOME_RECOMMEND_LIMIT`개. 항목 형식은 지도 검색 항목과 같다 |
| I-19 | 지도 검색 입력 | `lat` −90~90, `lng` −180~180, `radius` 정수 1~5000, `category`는 `FREE_MEAL`/`MEAL_CARD`/`SHARING_SHOP`, `dong_name`은 `admin_dongs`에 있어야 한다. 어기면 422 `VALIDATION_ERROR` |
| I-20 | N16 배식 시각 | `meal_start`, `meal_end`는 실제 적용 값(비어 있으면 기본 배식 시간) |
| I-21 | N21 결과 | 목록 대상이 아닌 회차는 409 `INVALID_STATE_TRANSITION`. 이미 ATE/NOT_EATEN이면 같은 결과는 200 현재 상태, 다른 결과(NO_CONTACT 포함)는 409 `INVALID_STATE_TRANSITION` |
| I-22 | SOS "RESOLVED 종료 기록" | `audit_logs`에서 `action_type='SOS_FOLLOW_UP' AND target_table='meal_logs' AND target_id=:log_id AND summary='RESOLVED'`인 행 |
| I-23 | 긴급 도시락 검사 순서 | 키(422) → 가구 없음(404) → 기관이 없거나 LUNCHBOX가 아님(404) → 멱등 조회 → 가구 잠금·멱등 재확인 → `NOT_WORKING_DAY` → `AFTER_CUTOFF` → `ELIGIBILITY_EXCEPTION_REQUIRED`(`eligibility_exception=true`인데 `reason_code`가 없어도 이 오류) → `SLOT_ALREADY_COVERED` |
| I-24 | 긴급 마감 정보 상태 | 기관 `urgent_cutoff_override` 또는 `URGENT_LUNCHBOX_CUTOFF`가 있으면 `CONFIRMED`, 없으면 `UNKNOWN` |
| I-25 | 앱이 넣는 업무 시각 칸 | `support_requests.created_at`, `support_schedules.confirmed_at`·`cancelled_at`·`attended_at`·`check_resolved_at`, `meal_logs.created_at`은 `business_now()`. 그 밖의 `created_at`·`updated_at`은 DB 기본값 |
| I-26 | 감사 실패 응답 | 500. 응답 본문에 평문이 없어야 한다 |
| I-27 | 링크 발급 대상 | 기관 종류를 제한하지 않는다(명세에 제한 없음) |
| I-28 | N3 항목 | PENDING 회차가 하나 이상 있는 신청. `dates`=PENDING 회차 날짜들, `first_due_date`=그 회차들의 기준일 중 가장 이른 날, `eligibility`=그 가구·서비스의 정책 status, `warnings`=UNKNOWN이면 `ELIGIBILITY_UNKNOWN` |
| I-29 | 출석 끼니 | 출석하는 칸의 끼니는 기관의 `meal_slot` |
| I-30 | 정보 상태 계산 | 운영 요일·배식 시간: 값 없음 또는 `data_source='SEOUL_RULE'`이면 `DEFAULT`, 그 밖은 `CONFIRMED`. 정원: null이면 `UNKNOWN`, 값 있으면 `CONFIRMED`. 신청·취소 마감: override 있으면 `CONFIRMED`, 없으면 `DEFAULT`. 회차의 `deadline_info`는 **취소 마감**의 정보 상태 |
| I-31 | N26 응답 | N25와 같은 `{business_now, business_today, demo_mode, demo_auto_login}` |
| I-32 | N18 응답 | N17과 같은 `{institution_name, meal_slot, capacity_per_slot, capacity_info_status}` |
| I-33 | 감사 로그 조회(6번) 항목 | `{audit_id, actor_user_id, actor_role, action_type, target_table, target_id, summary, created_at, actor_name, target_label}`(10칸). `created_at DESC, audit_id DESC`, 최대 50건. 이름 칸 규칙은 v5.3 V4 |
| I-34 | `URGENT_LUNCHBOX_CREATED` 요약 | `{reason_code}:EXCEPTION={0|1}:SOS_RELEASED={0|1}`. `reason_code`가 없으면 맨 앞은 빈 문자열 |
| I-35 | 취소 사유 저장 | N7은 `cancel_reason_code='USER_REQUEST'`. N8은 본문 `reason_code`(없으면 NULL). 감사 요약도 같은 값(없으면 빈 문자열) |
| I-36 | `SCHEDULE_CHANGED` 날짜 | `date_from`·`date_to` = 이번에 바뀐 회차들의 `service_date` 최소·최대. 출석(walk-in)은 `support_request_id=null` |
| I-37 | 즉시 확정의 `confirmed_by` | 담당자가 만든 확정(N2, N6)은 담당자 user_id, 수혜자가 만든 FREE_MEAL은 NULL(시드와 같음). `confirmed_at`은 확정된 모든 회차에 `business_now()` |
| I-38 | 일정 칸의 대표 회차 | `COVERED_SERVICE`는 점유 회차, `PENDING`은 만료 안 된 PENDING 회차, `PLANNED`는 PLANNED 회차의 정보를 칸에 싣는다. `COVERED_SELF`와 `GAP`은 회차 칸(`schedule_id` 등)을 모두 null로 둔다 |
| I-39 | `pending_request_count` | 만료되지 않은 PENDING 회차가 하나 이상 있는 신청 수 |
| I-40 | `SEARCH_EMPTY` 기록 내용 | `search_filter`: `{"radius": r}`에 분류가 있으면 `"category"`, 동을 입력하지 않았으면 `"dong_source": "HOME"`을 더한다. `summary`: `"{동} 반경 {r}m 검색 결과 0건"` |
| I-41 | 위험 지수 호출 | 관제 목록(4번), N20, N4·N6의 `household` 행은 `risk.today_values`(동기 `predict_week_risk`). 홈·N9·N10은 `risk.attach_risk`(비동기 `predict_week_for_display`, 300ms). 두 경로 모두 결과를 V1 규칙 6으로 검증한다 |
| I-42 | 위험 단계·정렬 | `risk_band`는 `risk.risk_band(risk_model_type, P)` 하나로만 정한다(v5.3 V1 기준표). 위험도 정렬은 `today_risk` 높은 값 먼저, null은 맨 뒤. DB `risk_score`·`risk_level`·`predicted_d_day`는 읽지도 쓰지도 않는다 |
| I-43 | 위험 지수 계산 범위 | 업무일 오늘~오늘+6(`AI_WINDOW_DAYS`) 날짜만 AI에 넘기고 값을 채운다. 그 밖의 날짜는 AI 칸 null, `risk_band` `UNKNOWN` |
| I-44 | 신청 내역 범위 | N29·N30 기본 오늘~오늘+13. `start_date`만 오면 그날부터 14일, `end_date`만 오면 오늘부터 그날까지. 상태로 거르지 않는다. 정렬 `service_date` → 끼니 순서 → `schedule_id` |
| I-45 | 신청 내역 역할 칸 | `requester_role` = 연결된 `support_requests.requester_role`(walk-in이면 null). `cancelled_by_role` = `cancelled_by` 사용자의 `users.role`(없으면 null) |
| I-46 | 지역 공백 | `gaps`에서 `high_risk_count`·`avg_risk_score`·`gap_status`를 뺀다. 정렬 `unmet_need_count` 내림차순 → `active_sos_count` 내림차순 → `dong_name` |
| I-47 | N9·N10 범위 | 기본 오늘~오늘+6. `start_date`만 오면 그날부터 7일, `end_date`만 오면 오늘부터 그날까지. 날짜 수가 14를 넘거나 `end < start`면 422 `INVALID_RANGE`. 지난 날짜도 조회할 수 있다(AI 칸은 I-43) |
| I-48 | 시연 자동 준비 | v5.3 V11 처리 순서 그대로. `seed_body`의 시작 표시 줄은 `-- 1. 서울특별시 중구 15개 공식 행정동 코드` |

해석이 더 필요한 곳이 나오면 **추측해서 만들지 말고** 보고의 "질문" 칸에 적고, 그 기능만 미룬다.

## 10. 자주 틀리는 곳 (단계와 관계없이 확인)

1. `datetime.now()` 사용 → `business_now()`로.
2. `audit_logs.action` → 실제 칸은 `action_type`.
3. 회차 테이블 이름 `schedules` → 실제는 `support_schedules`. 신청은 `support_requests`.
4. 기관 칸 `capacity` → 실제는 `capacity_per_slot`. 동 칸 `name` → 실제는 `adm_dong_name`.
5. `households.name` 같은 평문 칸은 없다. `masked_name`과 `*_enc`뿐이다.
6. JWT `sub`에 정수를 넣음 → 문자열로.
7. 커밋 전에 `publish_event`를 부름 → 서비스가 끝난(커밋된) 뒤 라우트에서 `sse.send_events`.
8. 오류를 `HTTPException(detail="...")`로 냄 → `ApiError`로. 본문 모양이 `{"detail": {"code": ...}}`여야 한다.
9. `create_all()`이나 SQL 파일 실행을 앱 코드에 넣음 → 금지. 예외는 STEP 10의 `demo_bootstrap.py` 하나.
10. 상태 값 `APPROVED` → 없다. 승인은 `CONFIRMED`.
11. 위험 단계를 80/60으로 계산 → v5.3 기준표(모델별)로. `risk_band` 함수 하나에서만.
12. 경로 파일을 `app/`에 둠 → `app/core/`.
13. `from app.ai import …`를 서비스 모듈에 씀 → `app/core/risk.py`에서만, try/except로.
14. 업무 숫자(18:00, 10000, 6, 13, 35, 70 …)를 코드에 직접 씀 → `settings.py` 상수.
15. 테스트를 돌리지 않고 "완료" 보고 → §1.2.
