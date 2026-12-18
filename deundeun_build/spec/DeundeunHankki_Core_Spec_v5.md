# 든든한끼 코어 백엔드 구현 명세 v5 (확정본)

- 작성: 2026-12-18 KST · 확정: 2026-12-19 · 담당: 서예찬(팀장, 코어 백엔드) · v5.1(2026-12-19): 아이디도 서버가 자동 생성(§5.7, N27) · **v5.3(2026-12-19): 위험 지수 단계·AI 모듈·시연 간편 로그인 반영, v5.2 변경 포함 → `spec/v5.3_변경.md`가 이 문서보다 우선**
- 기준: 구현 지시서 8판(서예찬 코어) + 팀 결정문 1~14번 + 2026-12-18 회의 확정 사항
- 개정(v5, 확정본): 2026-12-19 팀장 결정으로 남은 결정을 모두 닫았다. 이 판부터 기본안·보류·논의 항목은 없다.
  - 기본안이던 값과 규칙 48곳을 모두 [확정]으로 바꿨다. 값은 그대로이고, 설정 모듈 한 곳(§4)에 모으는 규칙도 그대로다.
  - 팀 12번(적합성 기준표): 재고·품목 기능이 범위 밖이므로 이번 범위에서 제외(§1.4, §19)
  - 팀 13번(그래프 위험도): → v5.3: 그래프를 쓰지 않는다. 날짜별 최종 위험 지수와 단계를 숫자로 보여 준다(`v5.3_변경.md` 결정 21, V1)
  - 경로 이름은 이 문서가 기준이고 프론트가 맞춘다(§10.2)
  - DB는 이준민 수정본(2026-12-19)에 코어 패치를 더한 판이 기준이다(§18). 가상 식사처 `is_virtual`, 15개 동 좌표, 복지관 2곳 좌표 반영
- 개정(v4): 2026-12-18 밤 팀장 결정과 DB v3 실행 검증을 반영했다.
  - 논의 9 확정: 도시락 신청·취소 마감은 배송일 전날 18:00(§8.4)
  - 논의 10 확정: 긴급 마감 미설정 시 막지 않고 "이용 정보 없음"(§8.10)
  - SEOUL_RULE 기관의 요일·시간은 `DEFAULT`로 표시(§8.18)
  - DB 정책 판정 규칙: 소득 기준 초과는 `UNKNOWN`(§8.8)
  - 시드 기준일·키·비밀번호를 시드 맨 위 한 곳으로(§13, §14.4, §14.5)
  - 시연 범위 서울 중구, 동 이름 검증은 `admin_dongs`(§1.2)
  - 담당자의 가구 등록(N27)과 비밀번호 재설정(N28), 감사 action 2개 추가
  - 가구 좌표는 거주 행정동의 기준 좌표로 저장(§1.2, N27)
  - 계정 발급과 로그인 보호(§5.7), AI 위험도 연동 계약(§8.19), 실행·배포(§3.7), 구현 순서(§20) 추가
  - 연호 님 AI 모듈 회신 반영(§8.19), 지도 응답 `is_virtual`(§10.1의 10번), 가상 식사처는 코어가 직접 패치(§18의 19번)
  - DB 반영 현황표(§18), 테스트 T44~T50 추가
- 이 문서 하나만 읽고 구현할 수 있도록, 8판에서 그대로 유지되는 규칙도 모두 다시 적었다.

---

## 0. 구현 모델이 가장 먼저 지킬 규칙

### 0.1 우선순위
1. 최종 SQL(`db/` 폴더, DB v5): 테이블·컬럼·제약의 실제 이름과 타입
2. 이 문서

구현 지시서 8판의 규칙은 이 문서에 모두 옮겼다("[8판]" 표시). 8판 원문은 참고자료에만 두고 구현에 쓰지 않는다.

위에 있는 것이 우선한다. 이 문서가 요구하는 테이블이나 컬럼이 최종 SQL에 없으면, 그 기능만 "DB 대기"로 보고하고 나머지는 계속 구현한다. 이름이 다르면 최종 SQL의 이름을 쓴다.

### 0.2 태그 뜻
| 태그 | 뜻 | 구현 방법 |
|---|---|---|
| **[확정]** | 팀이나 회의에서 정한 규칙 | 그대로 구현한다. 바꾸지 않는다 |
| **[8판]** | 8판 규칙을 그대로 유지 | 그대로 구현한다 |

- v4까지 기본안이던 항목도 v5에서 모두 [확정]으로 바꿨다. 숫자·시간 같은 값은 설정 모듈 한 곳(§4)에 모아서, 나중에 코드 수정 없이 값만 바꿀 수 있게 한다.

### 0.3 하지 말 것 (MUST NOT)
- 이 문서에 없는 기능, 테이블, 컬럼, 상태값, 오류 코드, SSE 이벤트, 경로를 만들지 않는다.
- DDL 실행, `create_all()`, 마이그레이션 자동 실행을 하지 않는다. → v5.3: 예외 하나, 시연 자동 준비(`app/demo_bootstrap.py`). `v5.3_변경.md` V11
- 시드·검증 SQL(03, 04, 05 등)을 자동으로 실행하지 않는다. TRUNCATE와 COMMIT이 들어 있다. → v5.3: 같은 예외(V11). 시드의 입력 구간만 시연 전용 스키마에 실행한다
- 공유 DB에 쓰는 테스트를 하지 않는다.
  - 쓰기 테스트는 `TEST_DATABASE_URL`에서만 한다.
  - `TEST_DATABASE_URL`이 비어 있거나 `DATABASE_URL`과 같으면 테스트를 시작하지 않는다.
- 비밀값(키, 비밀번호, 토큰 원문, 시드 비밀번호)을 코드, 로그, 응답에 남기지 않는다. 발급 응답에서 토큰 원문을 한 번 보여 주는 경우만 예외다.
- 모르는 값을 추측해서 채우지 않는다. 값이 없으면 `null`과 정보 상태(§8.18)를 돌려준다.
- §1.4 "제외 범위"에 있는 기능을 구현하지 않는다.
- 전체 코드나 SQL을 다시 출력하지 않는다. 추가 문서, 예제 앱, 중복 ORM 계층도 만들지 않는다. [8판]

### 0.4 반드시 할 것 (MUST)
- 경로, 필드명, 상태값, 오류 코드는 이 문서의 철자를 그대로 쓴다. 기존 프론트 호출과 다르면 프론트에 맞춰 바꾸지 말고, 차이를 보고한다.
- 업무 시각은 모두 `business_now()`와 `business_today()`(§3.6)로 계산한다. 업무 시각이란 오늘 날짜, 마감, 배식 시간, 근무시간, 운영일, "오늘의 식사 체크"를 말한다.
- [확정] 값은 설정 모듈 한 곳에 모은다. 예: `app/core/settings.py` 또는 기존 설정 모듈.
- 기존 함수와 의존성을 재사용한다. 변경한 범위부터 검사하고, 마지막에 통합 검증을 한다. [8판]

### 0.5 완료 보고 형식 [8판]
보고에는 다음만 적는다.
- 실행한 명령
- 통과한 항목과 검증하지 못한 항목
- 측정 결과
- 팀 연동 차이
- "DB 대기" 항목

---

## 1. 범위

### 1.1 서비스 3종 [확정]
| service_type | 이름 | 이용 방식 | 신청 직후 상태 |
|---|---|---|---|
| `LUNCHBOX` | 도시락 배달 | 배송형. 담당자 승인을 거친다 | 수혜자가 신청하면 `PENDING`, 담당자가 만들면 `CONFIRMED` |
| `FREE_MEAL` | 무료급식소(경로식당 포함) | 방문형. 출석 인증번호로 확인한다 | `CONFIRMED` (즉시 확정) |
| `MEAL_CARD` | 아동급식카드(꿈나무카드) 가맹점 | 계획형. 결제·예약 연동은 없다 | `PLANNED` |

- 경로식당은 별도 서비스가 아니라 `FREE_MEAL` 기관의 한 종류다. [확정]
  - 선정제와 개방형을 구분하지 않는다.
  - 기관의 "급식대상" 원문(`target_text`)을 화면에 그대로 보여 준다.
  - 실제 선정 여부는 담당자가 확인한다.
- 동행식당과 나눔가게는 `MEAL_CARD` 이용 계획과 지도 조회 자원으로 묶는다. [팀 1번]

### 1.2 대상 지역 [확정]
서울특별시만 다룬다. 서울 밖 주소의 가구나 기관은 시드에 넣지 않고, 지도 검색도 서울 범위만 다룬다. 전국 확장은 향후 과제(§19)다.
- 시연 시드는 **서울 중구 15개 행정동**만 넣는다. [확정] 동 이름 검증(§10.1의 10번)은 DB의 `admin_dongs` 테이블로 한다.
- **가구 좌표는 거주 행정동 기준이다.** [확정] `households.lat`, `lng`에는 그 가구가 사는 행정동의 기준 좌표(`admin_dongs.center_lat`, `center_lng`)를 넣는다. 실제 주소의 좌표는 저장하지 않는다.
  - 동 기준 좌표는 그 동 주민센터의 좌표로 한다. DB 담당이 지오코더로 한 번 구해 넣고, 출처를 `coord_source`에 적는다. [확정]
  - 그래서 홈 추천(§10.1의 7번)과 지도 검색의 거리는 "우리 동 기준" 거리다. 화면에도 그렇게 적는다.

### 1.3 역할
| 담당 | 범위 |
|---|---|
| 서예찬 (코어) | 이 문서의 API, 업무 규칙, 공용 함수 |
| 이준민 (DB) | 최종 스키마, 시드, 대상자 정책 판단 정보, 공공데이터 적재 |
| 정연호 (AI) | 날짜별 위험도(7일)와 요인, 여유가 있으면 상담 챗봇. 코어는 값을 받아 연결만 한다(§8.19) [확정] |
| 김동원 (프론트) | 수혜자 모바일 웹, 담당자 관제 웹, 기관 표시·관리 화면 |

8판 공용 함수 인터페이스를 유지한다. 기존 것이 없을 때만 만든다. [8판]
- `get_db()`, `get_current_user()`, `require_admin(user)`, `require_household(user, household_id)`
- `get_nearby_places(db, lat, lng, radius=1000, category=None)` (읽기 전용)
- `await publish_event(channel, event, data)`

### 1.4 제외 범위: 구현하지 않는다 [확정]
- **재고 관련:** 재고, 품목, 출고 차감, 품목 적합성 검사(당뇨식·연식·조리 여부), `build_foodpack`
- **삭제된 서비스:** 푸드팩, 푸드뱅크, 월 25개 한도
- **사진 분석:** 식사 사진 분석과 부족 영양소(`deficient_nutrients`) 표시
- **방학 관련(팀 14번 삭제):** 학사 일정, 방학, 선제 확인 배지(`system_check`), `CHILD_CHECK_SNAPSHOT_PATH`, 위험도 방학 가중치
- **신원 확인 수단:** 기관용 계정·역할, QR 카드, 사진 대조, 생체 인증, 신분증 확인
- **외부 연동:** SMS·알림톡 발송, AI 안부전화, IoT 장비 연동
- **보호자 전용 역할:** 보호자는 가구 계정을 같이 쓴다(§5.5)
- **근무시간 외 미충족 수요 별도 기록:** `SOS_EMERGENCY`, `NIGHT_WEEKEND_GAP` (팀 7·11번 수정)
- **적합성 기준표(팀 12번):** 저작 단계 같은 품목 적합성 판정은 하지 않는다. 지도의 `is_low_sodium`은 표시만 한다(차단하지 않음). [확정]
- **8판에서 이미 제외:** 회원가입, 대상자 배정, 배송 단계(배송 중·완료) 변경 [8판]
  - 수혜자가 스스로 가입하는 기능은 없다. 계정은 담당자가 가구를 등록할 때(N27)만 생긴다. [확정]
  - 미등록자 중 대상자를 찾아 주는 기능도 없다. 복지 선정 과정에서 이미 확인된 사람을 담당자가 등록한다.

---

## 2. 8판 대비 변경 요약

### 2.1 삭제
- `GET /api/admin/inventory`
- 승인 API의 `items` 입력, 재고 잠금·차감, 오류 코드 `ITEM_INCOMPATIBLE`, `STOCK_CHANGED`, `OPEN_DELIVERY_EXISTS`
- `build_foodpack`, `excluded_items`, `ai_summary`
- `support` 객체(`case_id`, `delivery_status`, `pack_items`, `expected_delivery_at`)와 홈·관제의 "최신 배송" 표시
- SSE `SUPPORT_APPROVED` (§11의 `SCHEDULE_CHANGED`로 대체)
- `system_check`, `CHILD_CHECK_SNAPSHOT_PATH`, 꿈나무카드 방학 판정 규칙
- 홈 응답의 `deficient_nutrients`(사진 분석 결과)
- 후속 처리 API의 "진행 중 배송 없음 → 409" 조건

### 2.2 변경
- `POST /api/admin/supports/approve`: PENDING 도시락 신청을 승인하는 용도로 바뀐다(§10.2 N4). 팀 5번이 말한 "도시락 신청 승인 + 긴급 당일 도시락"은 두 경로로 나눈다. 승인은 N4, 긴급은 N6이고, 같은 서비스 함수를 쓴다. [확정]
- `needs_follow_up`의 정의가 바뀌고, `sos_category`가 추가된다(§8.11).
- `GET /api/admin/households`와 `GET /api/app/home/{household_id}`의 응답 필드가 바뀐다(§10.1).
- 로그인 토큰: 역할별 만료, 수혜자 토큰 자동 연장, 토큰 버전(`tv`) 클레임(§5).
- 후속 처리 API: 검사 순서를 고정하고, 모든 활성 SOS에 쓸 수 있게 한다(§8.11).
- 모든 업무 시각 계산은 업무 시계(§3.6)를 거친다.

### 2.3 추가
- 신청·회차 모델(`support_requests`, `support_schedules`)과 상태 모델(§6, §7)
- 신청, 승인, 거절, 긴급, 취소, 일정 조회, 정책 목록, 기관 목록 API
- 기관 링크(표시용·관리용), 출석 인증번호, 정원
- "식사 확인 필요" 목록과 결과 입력
- 필요 끼니 주간표
- 강제 로그아웃, 토큰 갱신
- 업무 시계(시연 시계) 조회·변경

### 2.4 그대로 유지 [8판]
- 로그인, 지역 공백 조회, 프로필 조회(복호화와 감사), 감사 로그 조회
- 식사 체크와 SOS 접수(멱등 키 포함), 후속 처리(일부 수정)
- 식사처 지도 검색과 `SEARCH_EMPTY` 기록
- SSE 2종, 헬스 체크

---

## 3. 기술 기반

### 3.1 스택 [8판]
- Python 3.11 이상, FastAPI, Uvicorn **단일 워커**
- SQLAlchemy 2.0 Session과 바인딩 `text()`, psycopg2-binary, Pydantic v2, python-dotenv, PyJWT
- `httpx`는 연호 파트와 함께 쓴다.
- 빈 저장소에서 시작한다(2026-12-19 확정). 다음 구성으로 만든다: `app/{main,config,database,auth,sse}.py`, `app/core/{routes,service,schemas,settings}.py`, `app/ai/`(연호 님 모듈을 그대로 복사), `tests/`, `requirements.txt`, `.env.example`. 파일이 너무 커지면 `app/core/` 안에서 기능별로 나눠도 된다.
- 응답은 Pydantic 응답 모델로 정의하고, `/docs`를 제공한다.

### 3.2 환경변수
| 이름 | 필수 | 설명 |
|---|---|---|
| `DATABASE_URL` | 필수 | 운영·시연 DB |
| `TEST_DATABASE_URL` | 테스트 시 필수 | 격리 DB. `DATABASE_URL`과 같으면 테스트 거부 |
| `JWT_SECRET_KEY` | 필수 | |
| `JWT_ALGORITHM` | 선택 | 기본 `HS256`. 서버에서 고정하고, 토큰 헤더의 알고리즘 값은 믿지 않는다 |
| `DB_ENC_KEY` | 필수 | 프로필 복호화 키 |
| `AI_API_KEY` | 선택 | 없어도 코어는 동작해야 한다 [8판] |
| `FRONTEND_ORIGINS` | 선택 | CORS 허용 주소, 쉼표로 구분. `http://localhost:3000`과 `http://localhost:5173`은 항상 허용 [8판] |
| `ATTENDANCE_CODE_SECRET` | 필수 | 출석 인증번호 생성 키(§8.12) |
| `BENEFICIARY_TOKEN_TTL_DAYS` | 선택 | 기본 30 [확정 11번] |
| `ADMIN_TOKEN_TTL_HOURS` | 선택 | 기본 8 [확정] |
| `URGENT_LUNCHBOX_CUTOFF` | 선택 | 형식 `HH:MM`. 미설정이면 막지 않고 "이용 정보 없음"을 준다. 근거 없는 값을 넣지 않는다 [확정 10번] |
| `DEMO_MODE` | 선택 | 기본 `false` |
| `DEMO_NOW` | 선택 | ISO 8601, `+09:00` 포함. `DEMO_MODE=true`일 때 업무 시계의 시작 시각 |

삭제된 환경변수: `CHILD_CHECK_SNAPSHOT_PATH`

### 3.3 DB 엔진 [8판 + 추가]
```python
create_engine(
    DATABASE_URL,
    pool_size=5, max_overflow=2, pool_pre_ping=True,
    connect_args={"sslmode": "require"},
    hide_parameters=True,   # 추가: 예외 메시지에 바인딩 값(DB_ENC_KEY 포함)이 찍히지 않게
    echo=False,
)
```
- psycopg2는 파라미터를 SQL 문자열 안에 넣어서 보낸다. 그래서 복호화 키가 DB 서버 쪽 오류 로그에 남을 수 있다. 앱 로그에는 SQL 인자를 절대 남기지 않는다.

### 3.4 세션과 트랜잭션 규칙
- **인증 세션 반납:** 인증 의존성(`get_current_user` 등)은 DB를 조회한 직후 트랜잭션을 끝내서 커넥션을 풀에 돌려준다. 조회 후 `rollback()`을 하거나, 짧은 별도 Session을 `with` 블록으로 쓴다. 인증에 쓴 세션이 요청이 끝날 때까지 커넥션을 쥐고 있으면 안 된다.
- **쓰기 경로:** 모든 쓰기 경로는 새 Session의 `with db.begin():` 블록 안에서 처리한다. 대상은 신청, 승인, 거절, 취소, 긴급 도시락, 출석, SOS, 후속 처리, 식사 확인 결과, 필요 끼니 변경, 정원 변경, 링크 발급, 강제 로그아웃, 가구 등록, 비밀번호 재설정, 프로필 감사, `SEARCH_EMPTY` 기록이다.
- **스레드와 이벤트 루프:** 동기 SQL은 스레드풀에서 실행한다. SSE 발행(`await publish_event`)은 커밋이 끝난 뒤 이벤트 루프에서 한다.
- **격리 수준:** READ COMMITTED 기준이다. 행을 잠근 뒤에는 최신 상태를 별도 SELECT로 다시 읽는다. [8판]
- **감사 실패:** 감사 기록이 실패하면 전체를 롤백한다. [8판]
- **업무 시각 칸:** 앱이 INSERT하는 행의 업무 시각 칸은 앱이 `business_now()` 값을 직접 넣는다. 여기에는 `meal_logs`의 기록 시각, 신청 시각, 출석 시각, 확인 결과 시각이 포함된다. 칸 이름은 최종 SQL을 따른다. 감사 로그의 생성 시각만 DB 기본값(실제 시각)을 쓴다.

### 3.5 SSE [8판]
- 단일 Uvicorn 워커, `text/event-stream`, 구독자마다 크기가 정해진 `asyncio.Queue`, heartbeat 15초.
- 스트림을 열 때 인증에 쓴 DB 세션은 바로 반납한다.
- 연결 종료, JWT 만료, 큐 포화 중 하나가 생기면 그 구독만 종료하고 정리한다.
- 알림 발행에 실패해도 이미 커밋된 요청을 다시 실행하지 않는다.
- 프론트는 Bearer 헤더를 넣은 `fetch`로 연결하고, 이벤트를 받거나 재연결할 때 REST로 다시 조회한다.
- Nginx를 쓰면 SSE 경로에 `proxy_buffering off`를 걸고, 읽기 타임아웃을 heartbeat보다 길게 잡는다. 이 내용은 배포 담당자에게 전달한다.

### 3.6 업무 시계 [확정: 시연 시계]
- `business_now()`
  - `DEMO_MODE=false`: 실제 현재 시각(Asia/Seoul)을 돌려준다.
  - `DEMO_MODE=true`: 서버 메모리에 저장된 "기준 업무 시각"에, 그 기준을 정한 뒤 흐른 실제 시간을 더해 돌려준다. 시작값은 `DEMO_NOW`다. 서버를 재시작하면 `DEMO_NOW`로 돌아간다.
- `business_today()`: `business_now()`의 KST 날짜.
- **근무일:** 월~금이면서 공휴일 테이블(§6.2 `holidays`)에 없는 날. [확정]
- **근무시간:** 근무일의 09:00~18:00 KST. [팀 11번]
- **시연 시각 변경:** `PUT /api/admin/demo/clock`(§10.2 N26). `DEMO_MODE=true`일 때만 동작한다. [확정]
- **업무 시계를 쓰지 않는 것:** JWT의 `iat`·`exp`, 감사 로그 생성 시각, 기존 트리거가 기록하는 시각.

### 3.7 실행과 배포 [확정]
- **DB 연결:** Supabase 대시보드의 Connect → **Session pooler** 문자열(포트 5432)을 쓴다. 앞부분만 `postgresql+psycopg2://`로 바꾼다. Transaction pooler(6543)는 쓰지 않는다.
- **서버:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`. 워커는 1개다. SSE 구독, 출석·로그인 오답 카운터, 시연 시계가 모두 서버 메모리에 있기 때문이다.
- **배포 위치:** 계속 켜져 있는 서버(Render, Railway, Fly.io 등)에 둔다. 서버리스 함수에는 올리지 않는다.
- **테스트 DB:** 로컬 Docker의 PostgreSQL 16에 `extensions` 스키마를 만들고 pgcrypto를 그 안에 설치한 뒤 01, 02를 실행한다. 로컬 DB는 SSL이 없으므로 테스트 엔진만 `sslmode`를 끈다.
- **환경변수 예시 파일:** `.env.example`을 저장소에 두고, 실제 `.env`는 올리지 않는다.
- 시연 준비 순서는 §14.5를 따른다.

---

## 4. 설정값: 한 곳에 모을 상수
| 이름 | 값 | 태그 | 설명 |
|---|---|---|---|
| `BUSINESS_TZ` | `Asia/Seoul` | [8판] | |
| `WORK_DAYS` | 월~금, 공휴일 제외 | [확정] | |
| `WORK_HOURS` | 09:00~18:00 | [팀 11번] | |
| `ONCE_RANGE_DAYS` | 0~6 (오늘 포함 7일) | [팀 6번] | |
| `RECURRING_RANGE_DAYS` | 0~13 | [팀 6번] | |
| `LUNCHBOX_APPLY_DEADLINE` | **배송일** 전날 18:00 | [확정 9번] | 기관 override가 있으면 그 시각 우선(날짜는 배송일 전날) |
| `LUNCHBOX_CANCEL_DEADLINE` | **배송일** 전날 18:00 | [확정 9번] | 수혜자 취소. 기관 override가 있으면 그 시각 우선 |
| `FREE_MEAL_CANCEL_DEADLINE` | 이용일 전날 18:00 | [팀 7번] | 수혜자 취소 |
| `FREE_MEAL_APPLY_DEADLINE` | 이용일 당일 배식 시작 시각 | [확정] | |
| `MEAL_CARD_DEADLINE` | 없음 | [확정] | |
| `URGENT_LUNCHBOX_CUTOFF` | 미설정 | [확정 10번] | 환경변수. 미설정이면 막지 않음 |
| `DEFAULT_OPERATING_DAYS_FREE_MEAL` | 월~금 | [확정] | 데이터에 요일이 없을 때 |
| `HOLIDAY_OPERATION` | 운영 안 함 | [확정] | FREE_MEAL, 그리고 도시락 배송 |
| `LUNCHBOX_MEAL_DAYS` | 주 7일 (주말·공휴일 포함) | [확정] | 서울시 사업 기준 |
| `LUNCHBOX_DEFAULT_MEAL_SLOT` | `LUNCH` | [확정] | 하루 1식으로 가정 |
| `DEFAULT_MEAL_WINDOW` | 아침 07:30~09:00, 점심 11:30~13:00, 저녁 17:30~19:00 | [확정] | 배식 시간 정보가 없을 때 |
| `MEAL_CHECK_GRACE_MINUTES` | 30 | [확정] | 배식 종료 후 이 시간이 지나야 출석 미확인 |
| `ATTENDANCE_CODE_DIGITS` | 4 | [확정] | |
| `ATTENDANCE_MAX_WRONG` | 5회 (사용자·기관·업무일 단위) | [확정] | |
| `MEAL_CARD_UNIT_PRICE` | 10000 | [확정] | 1식 단가. 해가 바뀌면 값만 교체 |
| `REPEATED_NO_SHOW` | 최근 14일 안에 NO_SHOW 2회 이상 | [확정] | 표시만 한다 |
| `PLACES_MAX_RADIUS_M` | 5000 | [확정] | 지도 검색 반경 상한 |
| `SCHEDULE_QUERY_MAX_DAYS` | 14 | [확정] | 일정 조회 범위 상한 |
| `REGION` | 서울특별시 | [확정] | |
| `LOGIN_MAX_WRONG` | 10분 안에 5회 | [확정] | 같은 `login_id` 기준(§5.7) |
| `LOGIN_LOCK_MINUTES` | 10 | [확정] | |
| `AI_TIMEOUT_MS` | 300 | [확정] | 연호 함수 호출 제한(§8.19) |

---

## 5. 인증과 권한

### 5.1 JWT [8판 + 확정 11번]
- 서버가 정한 알고리즘(`JWT_ALGORITHM`)으로만 검증한다. 서명, `exp` 존재(`options={"require": ["exp"]}`), 만료를 모두 검증한다.
- 클레임: `sub`(user_id), `role`(`ADMIN` | `BENEFICIARY`), `hid`(household_id 또는 null), `tv`(token_version), `iat`, `exp`
- 만료 시각
  - `BENEFICIARY`: 발급 시각 + `BENEFICIARY_TOKEN_TTL_DAYS`(30일)
  - `ADMIN`: 발급 시각 + `ADMIN_TOKEN_TTL_HOURS`(8시간)
- 요청마다 `users.token_version`을 조회한다. 토큰의 `tv`와 다르면 401 `TOKEN_REVOKED`. 조회한 뒤 커넥션은 바로 반납한다(§3.4).

### 5.2 경로별 권한 [8판]
| 경로 | 허용 |
|---|---|
| `/api/auth/login`, `/api/system/**` | 누구나 |
| `/api/admin/**` | `ADMIN`만 |
| `/api/app/**` | `BENEFICIARY`만. 본인 가구만 접근 가능 |
| `/api/inst/**` | 기관 링크 토큰(§5.4) |

- 수혜자의 가구는 `households.user_id`로 확인한다.
- 경로나 본문의 `household_id`가 본인 가구가 아니거나, 계정에 연결된 가구가 없으면 403을 돌려준다.
- 화면 전환은 해당 계정의 토큰으로만 할 수 있다.

### 5.3 수혜자 토큰 자동 연장과 강제 로그아웃 [확정 11번]
- 사용자가 직접 로그아웃하기 전에는 로그아웃되지 않게 한다. 다만 만료 없는 토큰은 만들지 않는다.
- **자동 연장:** 프론트는 웹을 열 때와, 열어 둔 상태라면 하루 한 번 `POST /api/app/auth/refresh`를 부른다. 그러면 새 30일 토큰을 받는다.
- **자동 만료:** 30일 동안 한 번도 열지 않은 기기의 토큰만 만료된다. 그때는 다시 로그인한다.
- **로그아웃 버튼:** 프론트가 저장된 토큰을 지운다. 서버는 부르지 않는다. [확정]
- **강제 로그아웃:** 담당자가 `POST /api/admin/households/{household_id}/force-logout`를 부른다. 그 가구 사용자의 `token_version`이 1 올라가고, 기존 토큰은 모두 401이 된다. 휴대폰을 잃어버렸을 때 쓴다.
  - 이미 열려 있는 SSE 연결은 다음 재연결 때부터 끊긴다. [확정]
- **담당자 토큰:** 자동 연장이 없다. 만료되면 다시 로그인한다. [확정]

### 5.4 기관 링크 토큰 [확정 8·13번]
- 기관 계정은 없다. 담당자가 기관마다 두 종류의 링크를 발급한다.
  - `DISPLAY`: 인증번호 표시용. 읽기 전용이다. 이용자들 앞 화면에 띄운다.
  - `MANAGE`: 정원 입력용. 담당자가 기관 직원에게만 전달한다.
- **토큰 생성:** `secrets.token_urlsafe(32)`. DB에는 SHA-256 해시만 저장한다. 원문은 발급 응답에서 한 번만 보여 준다.
- **재발급:** 같은 기관, 같은 종류로 다시 발급하면 이전 토큰은 즉시 무효가 된다.
- **DISPLAY 토큰으로 볼 수 있는 것:** 그 기관의 오늘 인증번호와 날짜뿐이다. 개인정보는 전혀 보여 주지 않는다.
- **MANAGE 토큰으로 할 수 있는 것:** 그 기관의 정원 조회와 변경뿐이다.
- **잘못된 토큰:** 토큰이 틀리거나, 무효이거나, 종류가 맞지 않으면 401 `INVALID_LINK`.

### 5.5 보호자 [확정 14번]
- 아동이나 지적장애인처럼 스스로 체크하기 어려운 사람은 보호자가 가구 계정으로 대신 쓴다.
- 같은 계정으로 여러 기기에서 동시에 로그인해도 된다.
- 감사 기록에는 같은 계정으로 남는다. 누가 눌렀는지는 구분하지 않는다.

### 5.6 HTTP 상태 코드 [8판]
| 코드 | 쓰는 경우 |
|---|---|
| 401 | 인증 실패, 토큰 만료, 토큰 폐기, 잘못된 기관 링크 |
| 403 | 역할이나 소유권 위반. 업무 규칙 위반에는 쓰지 않는다 |
| 404 | 권한 확인을 통과한 뒤 대상이 없을 때 |
| 409 | 업무 규칙 충돌 |
| 422 | 입력 형식이나 범위 오류 |
| 429 | 시도 횟수 초과(출석 번호, 로그인) |
| 503 | DB 장애 |
| 200 | 성공. 새로 만들어도 200 [확정] |


### 5.7 계정 발급과 로그인 보호
- **계정이 생기는 경로는 하나다.** 담당자가 가구를 등록하면(N27) 계정이 같이 생긴다. 수혜자 회원가입은 없다. [확정]
- **아이디:** 서버가 `dd` + 무작위 숫자 6자리(예: `dd384920`)로 만든다. 담당자도 수혜자도 정하거나 바꾸지 않는다(N27). [확정 v5.1]
- **비밀번호를 잊었을 때:** 수혜자가 직접 바꾸는 화면은 없다. 담당자가 재설정(N28)해서 새 비밀번호를 전달한다. [확정]
- **로그인 실패 제한** [확정]
  - 같은 `login_id`로 10분 안에 5회 틀리면, 그 아이디의 로그인을 10분 동안 막는다. 막힌 동안에는 429 `TOO_MANY_ATTEMPTS`.
  - 횟수는 단일 워커의 메모리 카운터로 센다. 서버를 다시 시작하면 초기화된다. 성공하면 그 아이디의 횟수를 지운다.
  - 없는 아이디와 틀린 비밀번호는 같은 401 `UNAUTHORIZED`로 답한다. 아이디가 있는지 알려 주지 않는다.
  - 비밀번호 재설정(N28)을 하면 그 아이디의 횟수와 잠금도 지운다.
- **화면 안내(프론트):** 로그인 화면에 "비밀번호를 잊으셨으면 담당 복지사에게 연락하세요"를 보여 준다.

---

## 6. 데이터 항목: DB 담당과 맞출 논리 모델
실제 테이블과 컬럼 이름은 최종 SQL을 따른다. 아래는 코어가 필요로 하는 항목이다.

### 6.1 기존 8판 항목을 그대로 쓰는 것
- `users`: `login_id`, `password_hash`, `role`, `display_name`. **`token_version` 정수 칸 추가 필요**
- `households`
  - 기본: `user_id`, 마스킹 이름, `dong_name`, `household_type`, 위치
  - 위험도: `risk_score`, `risk_level`, `predicted_d_day` → **v5.3: 화면·API에서 읽지도 쓰지도 않는다(8판 잔재, 추후 삭제). `v5.3_변경.md` V1**
  - 상태: `sos_active`, `voucher_balance`, `monthly_voucher_limit`
  - 암호화 칸 4개: `full_name`, `phone`, `detail_address`, `medical_note`의 `*_enc`
- `meal_logs`: `CHECK`/`PHOTO`, `check_status`(`GOOD`/`LOW`/`SOS`). SOS 멱등 키용 `request_id`는 DB 협의 사항(§9.2)
- `audit_logs`, `unmet_need_logs`, 뷰 `v_dong_food_gap`
- 함수 `fn_nearby_meal_places(:lat, :lng, :radius, :category)`: 거리순으로 12열을 돌려준다. 전화번호와 태그는 추가 조인이 필요하고, 영업 중인지는 판단하지 않는다.
- 트리거: `trg_audit_meal_sos`, `trg_unmet_need_on_sos`. 기존 `support_cases`를 계속 쓸지는 최종 스키마를 따른다.

### 6.2 새로 필요하거나 확장할 항목
**`institutions`** (서비스 제공 기관)

기관은 `institutions`, 지도용 식사처는 `meal_places`로 나눈다(DB v4). 카드 가맹점은 `meal_places`에만 넣고 이 테이블에는 넣지 않는다. [확정]

| 칸 | 내용 |
|---|---|
| `institution_id`, `service_type` | `service_type`은 `LUNCHBOX` 또는 `FREE_MEAL` |
| `name`, `address`, `lat`, `lng`, `phone` | |
| `target_text` | 급식대상 원문 |
| `operating_days` | ISO 요일 정수 배열 (월=1 … 일=7), 없으면 null |
| `meal_slot` | 제공 끼니 |
| `meal_start`, `meal_end` | TIME, 없으면 null |
| `capacity_per_slot` | 하루 정원. 정수 ≥ 0 또는 null [확정 13번] |
| `apply_deadline_override`, `cancel_deadline_override` | TIME. 지금은 전부 null. 값이 있으면 그 시각만 바꾼다(§8.4) [확정 9번] |
| `urgent_cutoff_override` | TIME. 지금은 null(§8.10) [확정 10번] |
| `data_source` | `PUBLIC_FREE_MEAL` / `SEOUL_RULE` / `VIRTUAL` |
| `data_ref_date` | 공공데이터의 데이터기준일자, 없으면 null |
| `is_virtual` | 가상 기관 여부 |

**`holidays`**
- `holiday_date`, `name`, `is_virtual`(시연용 가상 휴무일 여부)

**`household_meal_needs`** (가구별 필요 끼니 주간표)
- `household_id`, `weekday`(1~7), `meal_slot`, `need`(`NEED` 또는 `SELF`)
- 행이 없으면 §8.14의 기본값을 쓴다.

**`support_requests`** (신청 원본)
- `support_request_id`, `household_id`
- `requested_by`(user_id), `requester_role`
- `service_type`, `request_type`(`ONCE` | `RECURRING`)
- `institution_id`(MEAL_CARD는 null 가능), `place_id`(MEAL_CARD 가맹점, 선택)
- `start_date`, `end_date`, `repeat_days`(정수 배열), `meal_slot`
- `is_urgent`, `eligibility_exception`, `reason_code`
- `client_request_id`(Idempotency-Key 값), `request_hash`, `created_at`(업무 시각)
- 유일 제약: `(requested_by, client_request_id)`

**`support_schedules`** (날짜·끼니별 회차)
- `schedule_id`, `support_request_id`
- `household_id`: 중복 검사에 쓰므로 필수
- `service_type`, `institution_id`, `place_id`, `service_date`, `meal_slot`, `status`, `is_walkin`
- 확정: `confirmed_by`, `confirmed_at`
- 취소: `cancelled_by`, `cancelled_at`, `cancel_reason_code`
- 출석: `attended_at`
- 식사 확인: `check_outcome`(`ATE` | `NOT_EATEN` | `NO_CONTACT` | null), `check_attempts`(기본 0), `check_resolved_at`
- 권장 부분 유일 인덱스: `(household_id, service_date, meal_slot) WHERE status IN ('CONFIRMED','ATTENDED')`. 앱도 잠금 안에서 같은 검사를 한다.
- 배송일은 저장하지 않고 계산한다(§8.3).

**`institution_links`**
- `link_id`, `institution_id`, `kind`(`DISPLAY` | `MANAGE`), `token_hash`, `created_at`, `revoked_at`

**대상자 정책 판단 정보** (DB가 정리해서 제공, 코어는 읽기만) [확정 1번]
- `household_id`, `policy_id`, `status`(`ELIGIBLE` | `INELIGIBLE` | `UNKNOWN`), `unknown_requirement_codes`(배열)
- 거동 불편 여부는 DB와 협의를 마쳤다. 정책 판단은 DB 값으로 하므로 코어가 직접 읽지 않는다. [확정]

**`policies`, `policy_requirements`**
- `policies`: `policy_id`, `service_type`, `name`, `source_note`(화면 하단 출처 한 줄)
- `policy_requirements`: `requirement_code`, `policy_id`, `label`, `how_to_confirm`(확인 안내 문구)

**가구 연락인 유무**
- `has_contact_person`(bool). DB가 제공한다. 값이 없으면 false로 본다. [확정]

### 6.3 값 목록 (enum)
| 이름 | 값 |
|---|---|
| `meal_slot` | `BREAKFAST`, `LUNCH`, `DINNER` |
| `service_type` | `LUNCHBOX`, `FREE_MEAL`, `MEAL_CARD` |
| `request_type` | `ONCE`, `RECURRING` |
| 회차 `status` | `PENDING`, `CONFIRMED`, `ATTENDED`, `PLANNED`, `NO_SHOW`, `CANCELLED`, `REJECTED`, `SUPERSEDED` |
| `display_status` | 위 값 + `EXPIRED`, `ATTENDANCE_UNCONFIRMED` |
| `need` | `NEED`, `SELF` |
| `slot_state` | `COVERED_SERVICE`, `COVERED_SELF`, `PENDING`, `PLANNED`, `GAP` |
| 정책 `eligibility` | `ELIGIBLE`, `INELIGIBLE`, `UNKNOWN` |
| `check_outcome` | `ATE`, `NOT_EATEN`, `NO_CONTACT` |
| `info_status` | `CONFIRMED`, `DEFAULT`, `UNKNOWN` |
| `sos_category` | `URGENT_SUPPORT_NEEDED`, `FOLLOW_UP_NEEDED` |
| 후속 처리 `outcome` [8판] | `NO_CONTACT`, `REFERRED`, `RESOLVED` |
| 링크 `kind` | `DISPLAY`, `MANAGE` |
| 식사 체크 `check_status` [8판] | `GOOD`, `LOW`, `SOS` |
| 거절 `reason_code` | `INELIGIBLE`, `NOT_AVAILABLE`, `DUPLICATE`, `OTHER` |
| 긴급 `reason_code` | `SOS_RESPONSE`, `DELIVERY_FAILED`, `OTHER` |
| 취소 `reason_code` | `USER_REQUEST`, `NOT_AVAILABLE`, `OTHER` |

---

## 7. 상태 모델 [확정]

### 7.1 저장되는 상태
| 상태 | 뜻 | 칸 점유 | 그래프 | 종료 상태 |
|---|---|---|---|---|
| `PENDING` | 도시락 승인 대기 | 아니오 | 대기 (부족에 포함) | 아니오 |
| `CONFIRMED` | 확정. 담당자 승인 또는 즉시 확정 | **예** | 확보 | 아니오 |
| `ATTENDED` | 무료급식소 출석 | **예** | 확보 | 예 |
| `PLANNED` | 카드 이용 계획 | 아니오 | 계획 (부족에 포함) | 아니오 |
| `NO_SHOW` | 담당자가 미출석을 확인함 | 아니오 | 부족 | 예 |
| `CANCELLED` | 취소 | 아니오 | 부족 | 예 |
| `REJECTED` | 담당자 거절 | 아니오 | 부족 | 예 |
| `SUPERSEDED` | 같은 끼니에 확정이 생겨 밀려난 계획 | 아니오 | 표시 안 함 | 예 |

- `APPROVED`라는 상태는 쓰지 않는다. 승인 결과는 `CONFIRMED`로 저장하고, 누가 확정했는지는 `confirmed_by`에 남긴다.
- 종료 상태는 바꿀 수 없다. 바꾸려 하면 409 `INVALID_STATE_TRANSITION`.
- `SUPERSEDED`된 계획은 확정 건이 나중에 취소돼도 되살리지 않는다.

### 7.2 계산하는 상태 (저장하지 않음)
- `EXPIRED` (만료): `PENDING`인데 기준일 < `business_today()`인 경우.
  - 기준일은 LUNCHBOX면 배송일(§8.3), 그 밖의 서비스면 `service_date`.
- `ATTENDANCE_UNCONFIRMED` (출석 미확인): 아래 조건을 모두 만족하는 경우.
  - FREE_MEAL이고 상태가 `CONFIRMED`
  - `service_date`가 오늘
  - `business_now()` > 배식 종료 시각 + `MEAL_CHECK_GRACE_MINUTES`
- 응답에는 저장값 `status`와 계산값을 반영한 `display_status`를 함께 준다.

### 7.3 상태 이동 경로
| 서비스 | 현재 | 다음 | 누가 | API |
|---|---|---|---|---|
| LUNCHBOX | (없음) | PENDING | 수혜자 | N1 |
| LUNCHBOX | (없음) | CONFIRMED | 담당자 | N2, N6(긴급) |
| LUNCHBOX | PENDING | CONFIRMED | 담당자 | N4 |
| LUNCHBOX | PENDING | REJECTED | 담당자 | N5 |
| LUNCHBOX | PENDING, CONFIRMED | CANCELLED | 수혜자(마감 전, 긴급 아닌 건) 또는 담당자(언제든) | N7, N8 |
| FREE_MEAL | (없음) | CONFIRMED | 수혜자, 담당자 | N1, N2 |
| FREE_MEAL | (없음) | ATTENDED (`is_walkin=true`) | 수혜자 | N19 |
| FREE_MEAL | CONFIRMED | ATTENDED | 수혜자 (같은 기관일 때) | N19 |
| FREE_MEAL | CONFIRMED | NO_SHOW | 담당자 | N21 (결과 `ATE` 또는 `NOT_EATEN`) |
| FREE_MEAL | CONFIRMED | CANCELLED | 수혜자(마감 전) 또는 담당자 | N7, N8 |
| MEAL_CARD | (없음) | PLANNED | 수혜자, 담당자 | N1, N2 |
| MEAL_CARD | PLANNED | CANCELLED | 수혜자, 담당자 (마감 없음) | N7, N8 |
| MEAL_CARD | PLANNED | SUPERSEDED | 시스템 | 같은 칸에 CONFIRMED나 ATTENDED가 생기는 같은 트랜잭션에서 |

### 7.4 칸 점유
같은 `(household_id, service_date, meal_slot)`에 `CONFIRMED`나 `ATTENDED` 회차가 있으면 그 칸은 점유된 것이다. 한 칸에는 점유 회차가 하나만 있을 수 있다. [팀 4번]

---

## 8. 핵심 업무 규칙

### 8.1 날짜 범위 [팀 6번]
- **단건(`ONCE`):** `start_date`와 `end_date`가 같아야 하고, 오늘 ≤ 날짜 ≤ 오늘+6.
- **정기(`RECURRING`):**
  - `start_date` ≤ `end_date`이고, 두 날짜 모두 오늘 ~ 오늘+13 안에 있어야 한다.
  - 종료일은 필수이고 자동 연장은 없다.
  - `repeat_days`는 1~7 사이 값이 하나 이상, 중복 없이 들어 있어야 한다.
  - 회차를 만드는 날짜는 범위 안에서 ISO 요일이 `repeat_days`에 들어 있는 날이다. 그런 날이 하나도 없으면 422 `NO_MATCHING_DATES`.
- 단건은 `repeat_days`가 `[]`이어야 한다. 다르면 422 `INVALID_REPEAT_DAYS`.
- 오늘보다 이전 날짜는 422 `PAST_DATE`, 범위 밖 날짜는 422 `OUT_OF_RANGE`.

### 8.2 운영일과 제공 끼니
- **FREE_MEAL** [확정]
  - 운영일은 `operating_days`에 그 요일이 있고 공휴일이 아닌 날이다. 공공데이터에 토요일 운영이 있으면 토요일도 운영한다.
  - `operating_days`가 null이면 월~금으로 본다(정보 상태 `DEFAULT`).
  - 신청한 `meal_slot`이 기관의 `meal_slot`과 다르면 `MEAL_NOT_PROVIDED`.
  - 배식 시간이 null이면 `DEFAULT_MEAL_WINDOW`를 쓴다(정보 상태 `DEFAULT`).
- **LUNCHBOX**
  - 식사는 주 7회, 주말과 공휴일에도 있다. [확정, 서울시 저소득 어르신 급식지원사업 기준]
  - 제공 끼니는 기관의 `meal_slot`이고, 기본값은 `LUNCH`다. [확정] 기관이 제공하지 않는 끼니를 신청하면 `MEAL_NOT_PROVIDED`.
  - 배송은 근무일에만 한다(§8.3).
- **MEAL_CARD:** 운영일을 검사하지 않는다. 아침, 점심, 저녁 모두 계획할 수 있다. [확정]
- **공휴일:** `holidays` 테이블에 있는 날이다. 시연용 가상 휴무일도 포함한다. [확정]

### 8.3 도시락 배송일 [확정]
- 식사일이 근무일이면 배송일은 식사일과 같다.
- 식사일이 근무일이 아니면, 식사일보다 앞에 있는 가장 가까운 근무일이 배송일이다.
  - 예: 2026-12-26(토) 식사 → 12-25(금)가 공휴일이므로 배송일은 12-24(목).
- 배송일은 저장하지 않고 매번 계산한다.
- 배송일 < `business_today()`이면 그 날짜는 `DELIVERY_DATE_PASSED`로 신청할 수 없다.

### 8.4 마감
| 서비스 | 신청 마감 | 수혜자 취소 마감 |
|---|---|---|
| LUNCHBOX | **배송일(§8.3) 전날 18:00** [확정 9번] | **배송일 전날 18:00** [확정 9번] |
| FREE_MEAL | 이용일 당일 배식 시작 시각 [확정] | 이용일 전날 18:00 [팀 7번] |
| MEAL_CARD | 없음 [확정] | 없음 [확정] |

- **도시락 마감의 기준일은 이용일이 아니라 배송일이다.** [확정 9번] 배달이 이미 나간 뒤에 신청이나 취소를 받지 않기 위해서다. 식사일이 근무일이면 배송일과 같으므로 결과도 같다.
  | 식사일 | 배송일 | 신청·취소 마감 |
  |---|---|---|
  | 2026-12-22(화) | 12-22 | 12-21(월) 18:00 |
  | 2026-12-25(금, 공휴일) | 12-24(목) | 12-23(수) 18:00 |
  | 2026-12-26(토) | 12-24(목) | 12-23(수) 18:00 |
  | 2026-12-27(일) | 12-24(목) | 12-23(수) 18:00 |
  | 2027-02-09(화, 대체공휴일) | 2027-02-05(금) | 2027-02-04(목) 18:00 |
- 배송일 전날이 근무일이 아니어도 그 날짜의 18:00을 그대로 쓴다. 날짜를 더 앞당기지 않는다. [확정]

- 마감은 두 함수에서만 계산한다.
  - `apply_deadline(service_type, institution, service_date) -> datetime | None`
  - `cancel_deadline(service_type, institution, service_date) -> datetime | None`
  - 기관 override 칸(`*_deadline_override`, TIME)에 값이 있으면 그 시각을 쓴다. 날짜는 위 표의 기준일(도시락은 배송일 전날, 급식소 취소는 이용일 전날, 급식소 신청은 이용일 당일)을 그대로 쓴다. 없으면 위 표의 시각을 쓴다. 지금 override는 전부 null이다.
- 신청 마감이 지난 날짜는 `APPLY_DEADLINE_PASSED`. 담당자가 만드는 신청에도 같은 신청 마감을 적용한다. 긴급 도시락만 예외다(§8.10). [확정]
- 수혜자 취소 마감이 지나면 409 `CANCEL_DEADLINE_PASSED`. 담당자는 마감과 관계없이 취소할 수 있다. [팀 7번]
- 긴급 도시락은 수혜자가 취소할 수 없다: 409 `URGENT_CANCEL_NOT_ALLOWED`. [확정]
- 당일에 만든 FREE_MEAL 예약은 만들어지는 순간 이미 취소 마감이 지나 있다. 그래서 수혜자가 직접 취소할 수 없다. 이건 의도된 결과다.
- 응답에는 `deadline_info`(정보 상태)를 같이 준다. override가 없으면 `DEFAULT`다. 화면은 "기본값"으로 표시한다. [확정 9번]
- 기관마다 다른 실제 신청 시간은 자료가 없어 넣지 않는다. 확인되면 그 기관의 override 칸에 값만 넣는다. [확정 9번]

### 8.5 중복 규칙
- (a) 어떤 서비스든 만들려는 칸이 이미 점유돼 있으면 `SLOT_ALREADY_COVERED`. [팀 4번]
- (b) LUNCHBOX를 만들 때, 같은 칸에 LUNCHBOX `PENDING`이 이미 있으면 `SLOT_PENDING_EXISTS`. [확정]
- (c) MEAL_CARD를 만들 때, 같은 칸에 `PLANNED`가 이미 있으면 `PLAN_ALREADY_EXISTS`. [확정]
- (d) `CONFIRMED`나 `ATTENDED`를 만들 때 같은 칸의 `PLANNED`는 같은 트랜잭션에서 `SUPERSEDED`로 바꾼다. [팀 4번]
- (e) `PENDING`은 칸을 점유하지 않는다. 대신 승인할 때 다시 검사한다. [확정]
- (f) 출석할 때의 처리는 §8.12에 따른다.

### 8.6 신청 생성 처리 순서 (N1, N2 공통)
1. 입력 형식을 검증한다. 실패하면 422.
2. 권한을 확인한다. 수혜자는 토큰의 가구로만 신청한다. 담당자는 `household_id`가 있는지 확인한다(없으면 404).
3. 멱등 키를 확인한다(§9.2).
4. 날짜 목록을 만든다(§8.1).
5. 새 Session의 `with db.begin():` 안에서 가구 행을 `FOR NO KEY UPDATE`로 잠근다. FREE_MEAL이면 이어서 기관 행을 `FOR UPDATE`로 잠근다(§9.1).
6. 날짜마다 아래를 모두 검사하고, 실패 사유를 전부 모은다. 첫 실패에서 멈추지 않는다.
   - 공휴일 `HOLIDAY` (FREE_MEAL만)
   - 운영 요일이 아님 `NOT_OPERATING_DAY` (FREE_MEAL만)
   - 제공하지 않는 끼니 `MEAL_NOT_PROVIDED`
   - 배송일이 지남 `DELIVERY_DATE_PASSED` (LUNCHBOX만)
   - 신청 마감이 지남 `APPLY_DEADLINE_PASSED`
   - 칸 점유 `SLOT_ALREADY_COVERED`
   - 승인 대기 중복 `SLOT_PENDING_EXISTS` (LUNCHBOX만)
   - 계획 중복 `PLAN_ALREADY_EXISTS` (MEAL_CARD만)
   - 정원 초과 `CAPACITY_FULL` (FREE_MEAL만)
7. 하나라도 실패하면 전체를 롤백하고 409를 돌려준다. [팀 9번]
   ```json
   {"detail": {"code": "SCHEDULE_CONFLICT", "failed_dates": [{"date": "2026-12-25", "meal_slot": "LUNCH", "reason": "HOLIDAY"}]}}
   ```
8. 모두 통과하면 아래를 같은 트랜잭션에서 기록한다.
   - `support_requests` 1행
   - `support_schedules` N행
   - 같은 칸 계획의 `SUPERSEDED` 처리
   - 감사 기록 `SUPPORT_REQUEST_CREATED`
9. 커밋한 뒤 SSE `SCHEDULE_CHANGED`를 보낸다.
10. 응답의 `warnings`에는 해당하는 것을 넣는다: `ELIGIBILITY_UNKNOWN`, `LOW_BALANCE`, `AFTER_HOURS_QUEUED`.

생성 상태는 이렇게 정해진다.
- 수혜자의 LUNCHBOX → `PENDING`
- 담당자의 LUNCHBOX → `CONFIRMED`, `confirmed_by`에 담당자 기록
- FREE_MEAL → `CONFIRMED`
- MEAL_CARD → `PLANNED`

### 8.7 정원 [확정 13번]
- FREE_MEAL 기관의 `capacity_per_slot`을 쓴다. 기관 직원이 관리 링크(§10.2 N18)로 입력한다.
- 값이 null이면 정원을 제한하지 않는다. 정보 상태는 `UNKNOWN`이고, 화면에는 "정원 정보 없음"을 보여 준다.
- 값이 있으면, (기관, 날짜, 끼니)의 예약 수가 정원 이상일 때 `CAPACITY_FULL`.
  - 예약 수 = 상태가 `CONFIRMED`인 회차 + `ATTENDED` 중 `is_walkin=false`인 회차
- 예약 없이 현장에서 출석하는 사람(walk-in)은 정원과 관계없다. 현장 배식은 기관이 판단한다.
- 정원을 줄여도 기존 예약은 그대로 둔다. 줄인 뒤 들어오는 새 예약만 막는다.
- 동시에 예약이 들어오면 기관 행 `FOR UPDATE` 잠금으로 순서를 정한다.

### 8.8 정책 요건 [확정 1·12번]
- 정책 판단 값은 DB가 제공한 대상자 판단 정보만 읽는다. 코어가 나이나 소득을 직접 계산하지 않는다.
- 판단 정보 행이 없으면 `UNKNOWN`으로 본다. [확정]
- **DB 판정 규칙** (DB 뷰 `v_household_policy_eligibility`가 계산한다. 코어는 읽기만 한다) [확정]
  - `INELIGIBLE`: 확실히 대상이 아닐 때만 쓴다.
    - 나이 기준 미달: 도시락 65세 미만, 급식소 60세 미만, 카드 18세 이상
    - 도시락: 거동 불편이 아니라고 확인됨(`has_mobility_issue=false`)이고 중증 장애도 아님
    - 카드: 결식 우려가 없다고 확인됨(`has_child_meal_risk=false`)
  - `UNKNOWN`: 소득이 미확인이거나 **소득 기준을 넘는 경우**. 소득 기준을 넘어도 다른 선정 경로가 있기 때문이다. 어르신은 4순위(구청장이 인정하는 결식 우려), 아동은 한부모 가족이나 교사·공무원 추천이 그 경로다. 미확인 요건 코드는 소득 코드(`*_INCOME`)를 쓴다.
  - 소득 기준표는 DB에 있는 가장 최근 연도 값을 쓴다.
- **정책 목록(수혜자):** `ELIGIBLE`과 `UNKNOWN`만 보여 준다. `UNKNOWN`에는 미확인 요건과 확인 안내 문구를 붙인다. 순서는 `policy_id` 오름차순이다. 가나다순 정렬은 하지 않는다. [확정]
- **신청할 때:**
  - LUNCHBOX와 FREE_MEAL은 요건이 `UNKNOWN`이어도 신청을 받는다. 이때 `warnings`에 `ELIGIBILITY_UNKNOWN`을 넣는다.
  - FREE_MEAL의 응답과 화면에는 기관의 `target_text`를 보여 준다.
  - LUNCHBOX는 담당자가 승인할 때 요건을 확인한다.
- 요건이 `INELIGIBLE`이면 409 `INELIGIBLE`. 긴급 도시락의 예외는 §8.10을 따른다. [확정: 403은 권한 위반에만 쓴다]
- 출석(§8.12)은 요건을 검사하지 않는다. 현장 배식은 기관이 판단한다. [확정]

### 8.9 근무시간 외 [팀 11번 수정본]
- 담당자 처리가 필요한 신청, 즉 수혜자의 LUNCHBOX 신청이 근무시간 외에 들어오면 `PENDING`으로 저장한다. `warnings`에는 `AFTER_HOURS_QUEUED`를 넣고, 프론트는 "다음 근무 시작 시 순차 확인" 안내를 보여 준다.
- FREE_MEAL과 MEAL_CARD는 근무시간과 관계없이 바로 처리한다. [팀 8번]
- SOS는 시간과 관계없이 항상 실시간 SSE를 보낸다.
- 담당자 대기 목록(N3)은 이용일이 가까운 순서로 정렬한다. LUNCHBOX는 배송일을 기준으로 한다. [확정]

### 8.10 긴급 도시락 [확정 5번]
- 담당자만 만들 수 있다. 수혜자의 긴급 수단은 SOS 하나다.
- 만들면 바로 `CONFIRMED`가 된다.
  - `is_urgent=true`, `service_date`는 오늘, 배송일도 오늘
  - `meal_slot`은 기관이 제공하는 끼니(기본 `LUNCH`)
- 조건:
  - 오늘이 근무일이어야 한다. 아니면 409 `URGENT_NOT_AVAILABLE`, `reason=NOT_WORKING_DAY`.
  - 긴급 마감: 기관 override나 `URGENT_LUNCHBOX_CUTOFF`가 있으면 `business_now()`가 그 시각 이전이어야 한다. 지났으면 409 `URGENT_NOT_AVAILABLE`, `reason=AFTER_CUTOFF`.
  - 둘 다 없으면 막지 않는다. 응답에 `deadline_info="UNKNOWN"`을 넣고, 화면에는 "이용 정보 없음, 기관 확인 필요"를 보여 준다. **[확정 10번]**
  - 지금은 둘 다 설정하지 않는다. 정기 배달 출발 시각(예: 신당 09:20~09:30)은 긴급 마감의 근거로 쓰지 않는다. [확정 10번]
  - 그 칸이 이미 점유돼 있으면 409 `SLOT_ALREADY_COVERED`.
- 요건:
  - 도시락 정책이 `ELIGIBLE`이 아니면 요청에 `eligibility_exception=true`와 `reason_code`가 있어야 한다. 없으면 409 `ELIGIBILITY_EXCEPTION_REQUIRED`.
  - 감사 기록 `URGENT_LUNCHBOX_CREATED`의 요약에 예외 여부를 남긴다.
- SOS 해제는 §8.11의 경로 ①을 따른다.
- 수혜자는 취소할 수 없다. 담당자가 취소하면 그 회차가 "식사 확인 필요" 목록에 `URGENT_CANCELLED`로 올라간다(§8.13).
- `Idempotency-Key` 헤더가 필수다.

### 8.11 SOS [8판 + 확정 6번]
- **SOS 접수:** 8판 식사 체크 API(§10.1의 8번)로 받는다. "도시락을 못 받았어요" 버튼도 같은 SOS 접수를 쓴다. [확정]
- **최신 SOS:** 같은 가구의 `meal_logs` 중 `CHECK`이면서 상태가 `SOS`인 행 가운데 `log_id`가 가장 큰 것.
- **SOS 분류(`sos_category`, 계산):** `sos_active=true`일 때만 계산한다. [확정]
  - 오늘 그 가구에 `CONFIRMED`나 `ATTENDED` 회차가 하나라도 있으면 `FOLLOW_UP_NEEDED`(후속 확인 필요). 지원이 잡혀 있는데 SOS가 온 경우라 전화로 확인한다.
  - 하나도 없으면 `URGENT_SUPPORT_NEEDED`(긴급 지원 필요).
  - `needs_follow_up` = (`sos_category == FOLLOW_UP_NEEDED`)
- **SOS가 풀리는 경로는 두 가지뿐이다.** [확정]
  - ① 긴급 도시락 생성에 성공했고, `reviewed_sos_log_id`가 null이 아니며 최신 SOS의 `log_id`와 같고, `sos_active=true`인 경우 → `sos_active=false`.
    - `reviewed_sos_log_id`가 최신 SOS와 다르면 해제하지 않는다. 승인창을 연 뒤 새 SOS가 들어온 경우로, 새 SOS를 지키는 규칙이다. [8판 경합 규칙 유지]
  - ② 후속 처리에서 `RESOLVED`를 기록한 경우.
- **SOS를 풀지 않는 것:** 미래 날짜 도시락 확정, 일반 승인, 무료급식소 예약과 출석, 카드 이용 계획, `GOOD`/`LOW` 식사 체크. [확정]
- **SOS 이후 출석:** 활성 SOS의 기록 시각 이후 오늘 `ATTENDED`가 있으면 관제 행에 `attended_after_sos=true`를 표시한다. 자동으로 해제하지 않는다. [확정]
- **위험도:** `risk_score`, `risk_level`, `predicted_d_day`는 어떤 처리로도 바꾸지 않는다. [8판]
- **후속 처리 API 검사 순서:** 아래 순서를 지킨다. [8판 검토 반영]
  1. `log_id`가 그 가구의 `CHECK`·`SOS` 행이 아니면 404.
  2. 그 `log_id`에 `RESOLVED` 종료 기록(감사 `SOS_FOLLOW_UP`)이 이미 있으면:
     - 같은 `outcome`이면 200과 현재 상태
     - 다른 `outcome`이면 409 `OUTCOME_CONFLICT`
  3. `log_id`가 최신 SOS가 아니거나 `sos_active=false`이면 409 `SOS_NOT_LATEST_ACTIVE`.
  4. 처리한다.
  - "진행 중 배송 없음 409"는 삭제한다. 모든 활성 SOS에 후속 처리를 할 수 있다.

### 8.12 출석 인증번호 [확정 8번 + 팀 결정 2번 원안]
- **인증번호 생성:** 기관과 날짜마다 다른 4자리 숫자다. 저장하지 않는다. [확정]
  ```python
  digest = hmac.new(ATTENDANCE_CODE_SECRET.encode(), f"{institution_id}|{yyyy_mm_dd}".encode(), hashlib.sha256).digest()
  code = str(int.from_bytes(digest[:4], "big") % 10000).zfill(4)
  ```
- **표시:** 표시 링크 화면(N16)에 보여 준다. 운영일이 아니면 번호 대신 "오늘은 운영하지 않는 날"을 안내한다.
- **입력:** 수혜자가 모바일 웹에서 `institution_id`와 4자리 번호를 입력한다.
- **처리 순서:**
  1. 4자리 숫자가 아니면 422 `INVALID_CODE_FORMAT`.
  2. 기관이 없거나 FREE_MEAL이 아니면 404.
  3. 같은 사용자·기관·업무일에 틀린 입력이 이미 5회면 429 `TOO_MANY_ATTEMPTS`. 횟수는 단일 워커의 메모리 카운터로 세도 되고, 재시작하면 초기화된다. [확정]
  4. 오늘이 그 기관의 운영일이 아니면 409 `NOT_OPERATING_DAY`.
  5. `business_now()`가 배식 시작~종료 시각 밖이면 409 `ATTENDANCE_WINDOW_CLOSED`.
  6. 번호가 다르면 409 `INVALID_CODE`, 틀린 횟수 +1.
  7. 가구 행을 잠근 뒤 같은 칸의 상황에 따라 처리한다.
     - 같은 기관의 `ATTENDED`가 이미 있음 → 200, `already=true`. 통신이 불안해 같은 요청이 다시 올 수 있으므로 오류로 보지 않는다. [확정 8번]
     - 같은 기관의 FREE_MEAL `CONFIRMED`가 있음 → 그 행을 `ATTENDED`로 바꾼다. [팀 10번]
     - 다른 서비스나 다른 기관의 회차로 칸이 점유돼 있음 → 409 `SLOT_ALREADY_COVERED`. 응답의 `existing`에 `service_type`, `institution_name`, `meal_slot`을 넣는다. [확정: 출석 거절]
     - 예약이 없음 → `ATTENDED` 새 행을 만든다. `is_walkin=true`이고 정원과 관계없다. [팀 10번]
     - 같은 칸에 `PLANNED`가 있으면 `SUPERSEDED`로 바꾼다.
  8. 감사 기록 `ATTENDANCE_RECORDED`, 커밋한 뒤 SSE `SCHEDULE_CHANGED`.
- **출석 거절 화면(프론트):** 문구 안의 끼니와 서비스 이름은 `existing` 값으로 바꾼다. 버튼은 SOS 접수를 부른다. [확정]
  > 오늘 점심은 도시락으로 등록되어 있어요. 식사는 기관 안내에 따라 주세요.
  > 도시락을 받지 못하셨다면 아래 버튼을 눌러 주세요. [도시락을 못 받았어요]
- 출석은 요건을 검사하지 않는다.

### 8.13 "식사 확인 필요" 목록 [확정]
- 저장하지 않고 조회할 때 계산하는 목록이다. 대상은 두 가지다.
  - **(A) `reason=ATTENDANCE_MISSING`**: 아래 조건을 모두 만족하는 회차.
    - FREE_MEAL이고 상태가 `CONFIRMED`, `service_date`가 오늘
    - 출석 미확인(§7.2)
    - 그 가구에 오늘 `GOOD` 식사 체크가 없음
    - `check_outcome`이 null이거나 `NO_CONTACT`
  - **(B) `reason=URGENT_CANCELLED`**: 오늘의 긴급 도시락 회차를 담당자가 취소했고, `check_outcome`이 null이거나 `NO_CONTACT`인 경우.
- **정렬 순서:**
  1. `sos_active`가 true인 가구 먼저
  2. `has_contact_person=false`인 가구 먼저
  3. `risk_level`이 높은 순 (8판 값 순서) → **v5.3: 3·4번 대신 AI 오늘 최종 위험 지수(`today_risk`) 내림차순(null 맨 뒤). `v5.3_변경.md` V1**
  4. `risk_score` 내림차순
  5. `household_id` 오름차순
- **결과 입력(N21):**
  - `ATE` 또는 `NOT_EATEN`: `check_outcome`과 `check_resolved_at`을 저장한다. (A)이면 회차 상태를 `NO_SHOW`로 바꾼다. 목록에서 빠진다.
  - `NO_CONTACT`: `check_outcome=NO_CONTACT`로 저장하고 `check_attempts`를 1 올린다. 상태는 바뀌지 않고 목록에 남는다.
  - `NOT_EATEN`이면 관제 가구 행에 `today_not_eaten=true`가 표시된다(계산). 그 뒤 조치(긴급 도시락 등)는 담당자가 직접 한다. [확정]
- 근무시간 외에도 계산되고, 담당자는 다음 근무를 시작할 때 본다. [확정]

### 8.14 필요 끼니와 일정 집계
- **필요 끼니 기본값:** 모든 가구가 `BREAKFAST=SELF`, `LUNCH=NEED`, `DINNER=NEED`. [확정]
- **가구별 설정:** 담당자가 요일×끼니 주간표로 바꿀 수 있다. 바꾸면 감사 기록 `MEAL_NEED_CHANGED`를 남긴다. [확정]
- **공용 함수:** `get_support_schedule(db, household_id, start_date, end_date)`. 홈, 관제, AI가 함께 쓴다.
  - 지원이 없는 날짜도 날짜 행을 반드시 만든다.
  - 칸마다 `slot_state`를 정한다. 위에서부터 먼저 해당하는 것을 쓴다. [확정: PENDING이 PLANNED보다 우선]
    1. `COVERED_SERVICE`: 칸이 점유돼 있음 (`need` 값과 관계없음)
    2. `COVERED_SELF`: `need=SELF`
    3. `PENDING`: `need=NEED`이고 만료되지 않은 `PENDING`이 있음
    4. `PLANNED`: `need=NEED`이고 `PLANNED`가 있음
    5. `GAP`: 위 어느 것도 아님
  - 칸 정보: `meal_slot`, `need`, `slot_state`, `source`(`SERVICE` | `SELF` | null), `schedule_id`, `service_type`, `institution_name`, `status`, `display_status`, `delivery_date`(LUNCHBOX만), `is_urgent`, `can_cancel`, `cancel_deadline`, `deadline_info`
  - 날짜별 합계
    - `covered` = `COVERED_SERVICE` + `COVERED_SELF`
    - `shortage`(부족) = `PENDING` + `PLANNED` + `GAP`
    - `planned`, `pending`
  - 7일이면 분모는 21이다.
  - 화면에서는 `COVERED_SELF`와 `COVERED_SERVICE`를 같은 "확보"로 보여 주고, `source`로만 구분한다. [확정]
  - 식사 체크(`GOOD`/`LOW`/`SOS`)와 식사 확인 결과는 칸을 채우지 않는다. [확정 4번]
  - AI 칸 `baseline_risk`, `projected_risk`, `factors`는 §8.19의 연호 님 함수가 채운다. 함수가 없거나 실패하면 null이다. → **v5.3: `risk_band`도 함께, 오늘~오늘+6 날짜만. 모듈은 `ai/DeundeunHankki_Risk_Spec.md`. `v5.3_변경.md` V1·V10**

### 8.15 카드 이용 계획 [확정]
- 상태는 `PLANNED`이고 마감이 없다. 결제나 예약 연동은 없다.
- `voucher_balance` < `MEAL_CARD_UNIT_PRICE`(10000)이면 `warnings`에 `LOW_BALANCE`를 넣는다. 신청을 막지는 않는다.
- `place_id`(가맹점)는 선택 입력이다. 가맹점 운영 시각은 검사하지 않고 표시만 한다. [확정]

### 8.16 반복 미출석 [확정 7번]
이용 제한 같은 불이익은 주지 않는다. 최근 14일 안에 `NO_SHOW`가 2회 이상이면 관제 행에 `repeated_no_show=true`를 표시한다. [확정: 기간과 횟수]

### 8.17 미충족 수요 [확정 7번]
- SOS의 미충족 수요는 기존 트리거(`trg_unmet_need_on_sos`)만 기록한다. 앱은 따로 기록하지 않는다.
- 앱이 직접 쓰는 미충족 수요는 지도 검색 결과 0건일 때의 `SEARCH_EMPTY` 하나뿐이다(§10.1의 10번).
- `SOS_EMERGENCY`와 `NIGHT_WEEKEND_GAP` 코드는 쓰지 않는다.

### 8.18 정보 상태 표시 [확정]
- 확인된 정보만 넣고, 나머지는 기본값으로 채운다.
- 기관 정보의 각 항목에 `info_status`를 붙여서 돌려준다.
  - `CONFIRMED`: 공공데이터 등에서 확인한 값
  - `DEFAULT`: 값이 없어 기본값을 쓴 경우. 화면에 "기본값"으로 표시한다.
  - `UNKNOWN`: 값이 없고 기본값도 쓰지 않는 경우. 화면에 "이용 정보 없음"으로 표시한다.

- **서울시 기준으로 채운 값** [확정]: `data_source=SEOUL_RULE`인 기관의 운영 요일과 배식 시간은 값이 있어도 `CONFIRMED`가 아니라 `DEFAULT`로 표시한다. 서울시 사업 기준(경로식당 주 6회 등)을 적용한 추정값이기 때문이다. 동작(운영일 판정, 출석 시간 판정)은 그 값을 그대로 쓴다.

| 항목 | 값이 없을 때 |
|---|---|
| 운영 요일 | `DEFAULT` (월~금) |
| 배식 시간 | `DEFAULT` (`DEFAULT_MEAL_WINDOW`) |
| 정원 | `UNKNOWN` (제한 없음) |
| 신청 마감, 취소 마감 | `DEFAULT` (§8.4 표) |
| 긴급 마감 | `UNKNOWN` |


### 8.19 AI 위험도 연동 계약 [확정: DB v4 입력 뷰 기준]
- **입력 1 (가구):** DB 뷰 `v_household_risk_inputs`의 그 가구 한 행에서 아래 11칸만 골라 dict로 넘긴다. `masked_name`, `dong_name`, `household_type`은 넘기지 않는다. 값은 가공하거나 채우지 않고, SQL NULL은 Python `None`으로 둔다.
  - 칸: `household_id`, `risk_model_type`(`ADULT` 18세 이상 / `CHILD` 18세 미만), `age`, `age_band`, `household_size`, `household_size_band`, `income_band`, `self_rated_health`, `voucher_balance`, `adult_model_eligible`, `sos_active`
  - 확인되지 않은 값(`*_verified=false`)은 뷰가 null로 준다. null은 "모름"이다. `voucher_balance`가 0이면 확인된 0원이고, null이면 미확인이다.
  - `adult_model_eligible`은 소득을 보지 않는다. 성인 소득이 null이어도 연령대·가구원 수 구간·주관적 건강이 있으면 true다(시드 DB로 확인).
  - 아동용 적용 플래그는 두지 않는다. 연호 님 함수가 `risk_model_type=CHILD`와 칸의 null 여부로 판단한다. [확정: 연호 회신]
- **입력 2 (일정):** `get_support_schedule`의 7일 결과에서 날짜별 `date`, `covered`, `shortage`, `planned`, `pending`, 칸별 `meal_slot`·`need`·`slot_state`·`service_type`·`status`.
  - `slot_state=PLANNED`는 항상 꿈나무카드(`MEAL_CARD`) 이용 계획이다(§7). 카드 잔액 부족 배점은 이것과 `voucher_balance`로 판단할 수 있다.
  - 한 칸에 `PENDING`과 `PLANNED`가 함께 있으면 `slot_state`는 `PENDING`이다(§8.14). 이때도 `status`로 카드 계획 여부를 볼 수 없으니, 필요하면 칸의 `service_type`을 본다.
- **함수 (연호 님 코드 묶음 `deundeun-ai-v4`):** → **v5.3: 코어 저장소의 `app/ai/__init__.py`(STEP 7, `ai/DeundeunHankki_Risk_Spec.md`)로 바뀐다. 함수 이름·계약은 같다. V10**
  - 서버 시작(lifespan)에서 `initialize_risk_model()`을 한 번 부른다. False면 성인 기본 점수만 null로 나오고 서버는 정상 시작한다.
  - 홈·일정 조회에서는 `await predict_week_for_display(risk_input, days)`를 부른다. 이 함수가 300ms 제한, 예외, None, 빠진 날짜를 모두 null로 처리한다. 코어는 타임아웃을 한 번 더 감싸지 않는다.
  - 안쪽 계산 함수: `predict_week_risk(risk_input: dict, days: list[dict]) -> dict | None`.
  - 반환: `{"YYYY-MM-DD": {"baseline_risk": int|None, "projected_risk": int|None, "factors": list[str]|None}, ...}`. 위험도는 0~100.
  - 어느 모델(성인·아동)을 쓸지, 입력이 부족할 때 null을 줄지는 함수가 정한다. 코어는 관여하지 않는다.
- **호출 위치:** 홈(§10.1의 7번 `week`)과 일정 조회(N9, N10)에서만 그 가구 하나로 부른다. 관제 목록(§10.1의 4번)처럼 여러 가구를 한 번에 보여 주는 곳에서는 부르지 않는다. → **v5.3: 관제 목록(4번)·N20·N4/N6의 `household`는 `predict_week_risk`를 동기로 부른다. `v5.3_변경.md` V1**
- **실패 처리:** `AI_TIMEOUT_MS`(300ms)를 넘기거나, 예외가 나거나, None이면 그 날짜의 세 칸을 null로 둔다. 요청은 정상 응답한다.
- **금지:** 요청 경로에서 LLM을 부르지 않는다. 결과를 DB에 저장하지 않는다. `risk_score`, `risk_level`, `predicted_d_day`를 바꾸지 않는다(§8.11).
- **상담 챗봇(연호 님, 여유가 있을 때):** 읽기 전용이다. 개인정보(이름, 연락처, 주소, 의료 메모)를 LLM에 보내지 않고, 대화를 저장하지 않는다.
- **화면 표시(팀 13번 → v5.3 결정 21)** [확정] 그래프를 그리지 않는다. 아래 네 줄은 v5.3 V1 "화면 표시"로 대체됐다
  - 날짜마다 "위험 지수 {`projected_risk`}"와 서버가 준 `risk_band`의 단계 이름(긴급·주의·낮음·정보 부족)을 보여 준다.
  - `baseline_risk`는 "기본 위험 지수 N" 숫자 하나로 따로 보여 준다. 단계 기준은 모델별이다(성인 0~34/35~69/70+, 아동 0~39/40~79/80+, V1).
  - `factors`는 그 날짜를 눌렀을 때 문구로 보여 준다.
  - 어떤 날짜의 `projected_risk`가 null이면 그 날짜는 "정보 부족"과 확보·부족 끼니 수로 보여 준다.
- `AI_TIMEOUT_MS`(300)는 AI 모듈 안(`_DEADLINE_SECONDS`)에도 같은 값으로 고정돼 있다. 바꾸려면 두 곳을 같이 바꾼다.

---

## 9. 잠금과 멱등성

### 9.1 잠금 순서 [8판 + 추가]
가구 행(`households`)을 `FOR NO KEY UPDATE`로 잠근 다음, 기관 행(`institutions`)을 `institution_id` 오름차순으로 `FOR UPDATE` 잠근다. 다른 순서로 잠그지 않는다. 재고 잠금은 없다.

### 9.2 Idempotency-Key
| 경로 | 헤더 |
|---|---|
| `POST /api/app/meal-check` (SOS일 때만) | 필수 [8판] |
| `POST /api/app/support-requests` | 필수 |
| `POST /api/admin/support-requests` | 필수 |
| `POST /api/admin/supports/urgent` | 필수 |

- 헤더가 없거나 UUID 형식이 아니면 422 `IDEMPOTENCY_KEY_REQUIRED`.
- **SOS** [8판]: 같은 가구에서 같은 키로 다시 보내면 원래 `log_id`, 현재 `sos_active`, `deduplicated=true`로 200을 준다.
  - DB 방식: `meal_logs.request_id`(UUID) 칸과 `(household_id, request_id)` UNIQUE 제약이 둘 다 있으면 쓴다. 신규 SOS는 키와 함께 같은 INSERT로 저장하고, 충돌하면 `ON CONFLICT (household_id, request_id) DO NOTHING RETURNING log_id`를 실행한 뒤 별도 SELECT로 기존 행을 찾는다.
  - 메모리 방식: 칸이나 제약이 없으면 단일 워커 안에서 가구별 **스레드 잠금**으로 "키 조회 → 커밋 → 메모리 등록"을 한 번에 하나씩 처리한다. 이 방식은 서버를 재시작하면 중복을 막지 못한다. 완료 보고에 이 점을 적는다.
  - 둘 중 해당하는 한 방식만 구현한다. 커밋 전에는 키나 성공 응답을 확정하지 않는다. CORS에 `Idempotency-Key`를 허용한다.
- **신청**:
  - 같은 요청자, 같은 키, 같은 본문이면 처음 결과를 그대로 200으로 준다(`deduplicated=true`). 본문 비교는 정규화한 JSON의 SHA-256(`request_hash`)으로 한다.
  - 같은 키인데 본문이 다르면 409 `IDEMPOTENCY_KEY_REUSED`.
  - 커밋 전에 실패한 요청은 같은 키로 다시 시도할 수 있다.
- **상태 이동으로 멱등이 되는 경로:** 승인, 거절, 취소, 출석, 식사 확인 결과. [확정]
  - 이미 목표 상태면 200과 현재 상태(`already=true`)를 준다.
  - 다른 종료 상태면 409 `INVALID_STATE_TRANSITION`.
- **프론트 키 규칙** [8판 검토 반영]
  - 버튼을 누를 때 UUID를 하나 만들고, 보내는 동안 버튼을 잠근다.
  - 응답을 못 받았으면 같은 키로 다시 보낸다.
  - 확정되지 않은 키가 남아 있으면 버튼을 다시 눌러도 그 키로 보낸다.
  - 응답을 받은 다음 누를 때부터 새 키를 쓴다.
  - 미확정 키는 계정·가구별로 보관한다.

### 9.3 커밋 후 알림 [8판]
SSE는 커밋한 뒤에만 보낸다. 알림이 실패해도 커밋된 요청을 다시 실행하지 않는다.

---

## 10. API

### 10.0 공통 규칙
- 요청과 응답은 JSON이다. 시각은 ISO 8601에 `+09:00`을 붙이고, 날짜는 `YYYY-MM-DD`다. JSONB 값은 JSON으로 그대로 준다. [8판]
- 오류 본문 형식. 해당하는 칸만 넣는다.
  ```json
  {"detail": {"code": "…", "message": "…", "reason": "…", "failed_dates": [], "existing": {}}}
  ```
- **오류 코드표**

| 상태 | code | 뜻 |
|---|---|---|
| 401 | `UNAUTHORIZED` / `TOKEN_EXPIRED` / `TOKEN_REVOKED` / `INVALID_LINK` | 인증 실패 / 만료 / 강제 로그아웃 / 기관 링크 오류 |
| 403 | `FORBIDDEN` | 역할이나 소유권 위반 |
| 404 | `NOT_FOUND` | 대상 없음 |
| 409 | `SCHEDULE_CONFLICT` | 신청·승인 실패. `failed_dates[].reason`은 아래 9가지 |
| 409 | `SLOT_ALREADY_COVERED` | 단건 처리(출석, 긴급)에서 칸이 점유됨. `existing` 포함 |
| 409 | `INELIGIBLE` | 요건 미충족 |
| 409 | `ELIGIBILITY_EXCEPTION_REQUIRED` | 긴급 도시락 요건 예외 표시 누락 |
| 409 | `URGENT_NOT_AVAILABLE` | `reason`: `NOT_WORKING_DAY` 또는 `AFTER_CUTOFF` |
| 409 | `URGENT_CANCEL_NOT_ALLOWED` | 수혜자의 긴급 도시락 취소 |
| 409 | `CANCEL_DEADLINE_PASSED` | 수혜자 취소 마감 지남 |
| 409 | `INVALID_STATE_TRANSITION` | 허용되지 않는 상태 이동 |
| 409 | `REQUEST_EXPIRED` | 승인할 수 있는 회차가 없음 |
| 409 | `IDEMPOTENCY_KEY_REUSED` | 같은 키, 다른 본문 |
| 409 | `NOT_OPERATING_DAY` / `ATTENDANCE_WINDOW_CLOSED` / `INVALID_CODE` | 출석 관련 |
| 409 | `OUTCOME_CONFLICT` / `SOS_NOT_LATEST_ACTIVE` | 후속 처리 관련 |
| — | ~~`LOGIN_ID_TAKEN`~~ | v5.1에서 삭제. 아이디를 서버가 만들어서 중복 오류가 없다 |
| 422 | `INVALID_DONG` | 가구 등록 때 중구 행정동이 아님 |
| 409 | `DONG_COORDINATES_MISSING` | 가구 등록 때 그 동의 기준 좌표가 DB에 없음 |
| 422 | `VALIDATION_ERROR` / `PAST_DATE` / `OUT_OF_RANGE` / `NO_MATCHING_DATES` / `INVALID_REPEAT_DAYS` / `IDEMPOTENCY_KEY_REQUIRED` / `INVALID_CODE_FORMAT` / `INVALID_RANGE` | 입력 오류 |
| 429 | `TOO_MANY_ATTEMPTS` | 출석 번호를 5회 틀림, 또는 로그인 실패 제한(§5.7) |
| 503 | `DB_UNAVAILABLE` | DB 장애 |

- **`failed_dates[].reason`과 화면 문구**: 문구는 프론트가 코드에 맞춰 붙인다.

| reason | 화면 문구 |
|---|---|
| `HOLIDAY` | 공휴일이라 운영하지 않아요 |
| `NOT_OPERATING_DAY` | 기관이 운영하지 않는 요일이에요 |
| `MEAL_NOT_PROVIDED` | 이 기관은 그 끼니를 제공하지 않아요 |
| `DELIVERY_DATE_PASSED` | 배송일이 지나 신청할 수 없어요 |
| `APPLY_DEADLINE_PASSED` | 신청 마감이 지났어요 |
| `SLOT_ALREADY_COVERED` | 이미 다른 지원이 잡힌 끼니예요 |
| `SLOT_PENDING_EXISTS` | 승인 대기 중인 도시락이 있어요 |
| `PLAN_ALREADY_EXISTS` | 이미 이용 계획이 있어요 |
| `CAPACITY_FULL` | 정원이 찼어요 |

### 10.1 유지하거나 변경하는 경로 (8판 기준)

**1. `POST /api/auth/login`** [8판 + 변경]
- 요청: `{login_id, password}`
- 응답: `{access_token, token_type: "bearer", role, user_id, household_id, display_name}`
- 비밀번호는 `extensions.crypt(:raw_pw, password_hash)`로 검증한다. `ADMIN`의 `household_id`는 null이다.
- 변경: 역할별 만료(§5.1)와 `tv` 클레임.

**2. `POST /api/app/auth/refresh`** (신규, BENEFICIARY)
- 유효한 토큰으로 부르면 새 토큰을 준다. 응답 형식은 로그인과 같다.

**3. `GET /api/admin/regional-gaps`** [8판]
- 응답: `{gaps, recent_unmet_needs}`
- `gaps`는 `v_dong_food_gap` 전체(누적값), `recent_unmet_needs`는 최신 `unmet_need_logs` 20건. → **v5.3: 위험 칸 3개를 빼고 정렬을 바꾼다. `v5.3_변경.md` V5**

**4. `GET /api/admin/households`** [변경]
- 배열 항목:
  - 8판 칸: `household_id`, `masked_name`, `dong_name`, `household_type`, `risk_score`, `risk_level`, `predicted_d_day`, `sos_active`, `active_sos_log_id`(SOS가 비활성이면 null) → **v5.3: 위험 칸 3개 대신 `baseline_risk`, `today_risk`, `risk_band`(모델별 기준). `v5.3_변경.md` V1**
  - SOS 관련: `sos_category`, `needs_follow_up`, `attended_after_sos`, `today_not_eaten`
  - 상태 표시: `meal_check_needed`(§8.13 목록에 있는지), `repeated_no_show`, `has_contact_person`, `pending_request_count`
  - 일정: `uncovered_meals_7d`(오늘부터 7일의 `shortage` 합계), `next_support_date` → **v5.3: `today_slots`, `week_days` 추가. `v5.3_변경.md` V2**
- 정렬: `sos_active` 내림차순, `risk_score` 내림차순, `household_id` 오름차순. [8판] → **v5.3: `risk_score` 대신 `today_risk`(null 맨 뒤). `v5.3_변경.md` V1**
- 한 번에 몰아서 계산한다. 가구마다 AI를 따로 부르지 않는다.
- 삭제: `delivery_status`, `system_check`

**5. `GET /api/admin/households/{household_id}/profile`** [8판]
- 응답: `{household_id, full_name, phone, detail_address, medical_note}`
- `*_enc` 칸 4개는 이 API에서만 `extensions.pgp_sym_decrypt(…, :enc_key)`로 복호화한다.
- 담당자와 가구 ID를 담은 `PROFILE_VIEW` 감사를 커밋한 뒤에 응답한다. 감사에 실패하면 평문을 응답하지 않는다.
- `Cache-Control: no-store`. 민감값과 SQL 인자는 로그에 남기지 않는다.

**6. `GET /api/admin/audit-logs`** [8판] → **v5.3: 항목에 `actor_name`, `target_label` 추가. `v5.3_변경.md` V4**
- 최신 감사 로그 최대 50건 배열.

**7. `GET /api/app/home/{household_id}`** [변경] → **v5.3: 응답에 `dong_name`, `lat`, `lng`(거주 행정동 기준 좌표) 추가. `v5.3_변경.md` V9**
- 응답 칸:
  - 8판 칸: `household_id`, `voucher_balance`, `monthly_voucher_limit`, `sos_active`, `checked_today`(업무일 오늘 CHECK가 있는지)
  - `today`: `{date, slots: [...]}` (`get_support_schedule`의 오늘 행)
  - `next_support`: `{schedule_id, service_type, service_date, meal_slot, status, display_status, institution_name, delivery_date} | null`. 오늘 이후 가장 가까운 `CONFIRMED`, `PENDING`, `PLANNED` 회차.
  - `week`: `{days: [{date, covered, shortage, planned, pending}], covered_total, shortage_total, denominator: 21}` → **v5.3: days 항목에 `baseline_risk`, `projected_risk`, `factors`, `risk_band` 추가. V1**
  - `recommended_places`: 가구 위치 기준 최대 3곳. `fn_nearby_meal_places`를 쓰고, 0건이어도 `SEARCH_EMPTY`를 기록하지 않는다.
- 삭제: `support`, `deficient_nutrients`(사진 분석 삭제)

**8. `POST /api/app/meal-check`** [8판]
- 요청: `{household_id, check_status}` (`GOOD` / `LOW` / `SOS`)
- 응답: `{log_id, household_id, check_status, sos_active, deduplicated}`
- 세 값 모두 `CHECK`로 저장한다. 기록 시각은 `business_now()`를 넣는다(§3.4).
- `SOS`일 때만 `Idempotency-Key`가 필수다(§9.2). 새 SOS가 생기면 기존 트리거가 `sos_active`, 감사, 미충족 수요를 처리한다.
- 커밋한 뒤 신규 SOS일 때만 담당자에게 `EMERGENCY_SOS`를 보낸다.
- `GOOD`과 `LOW`는 SOS를 해제하지 않는다.

**9. `POST /api/admin/households/{household_id}/sos/{log_id}/follow-up`** [8판 + 변경]
- 요청: `{outcome}` (`NO_CONTACT` / `REFERRED` / `RESOLVED`)
- 응답: `{household_id, log_id, outcome, sos_active, needs_follow_up}`
- 가구 잠금과 트랜잭션을 쓴다. 검사 순서는 §8.11을 따른다.
- `NO_CONTACT`와 `REFERRED`는 SOS를 활성 상태로 둔다. `RESOLVED`는 담당자가 당사자의 도움 요청이 해소된 것을 확인했을 때만 고르고, `sos_active=false`로 바꾼다.
- 처리할 때마다 기존 `audit_logs`에 기록한다: 담당자, ADMIN, `SOS_FOLLOW_UP`, `meal_logs`, `log_id`, 결과 코드(요약). 자유문이나 상담 내용은 저장하지 않는다.
- `RESOLVED`를 커밋한 뒤 양쪽에 `SOS_RESOLVED`를 보낸다.

**10. `GET /api/app/places`** [8판]
- 쿼리: `lat`, `lng`, `radius=1000`, `category?`, `dong_name?`
- 응답: `{places, unmet_need_logged, message}`
- 입력 검증: 좌표 범위, 반경은 양수이면서 `PLACES_MAX_RADIUS_M` 이하 [확정], 카테고리는 SQL에 정의된 값만.
- 장소마다 `is_virtual`(시연용 가상 장소 여부)을 넣는다. 값은 `meal_places.is_virtual`을 그대로 쓴다. 이 칸은 코어 패치(§18의 19번)로 생기므로, 지도 검색(구현 8단계)은 패치 뒤에 만든다. 프론트는 true면 "시연용" 배지를 달고 전화 버튼을 숨긴다. [확정]
- `fn_nearby_meal_places`로 조회하고, 성공한 뒤 동 필터까지 적용해서 0건이면 `SEARCH_EMPTY`를 기록한다.
  - 동 이름은 등록된 이름만 허용한다. 동을 입력하지 않으면 집계에 거주 동을 쓰고, `search_filter`에 `dong_source=HOME`을 남긴다. 그 밖의 필터는 분류와 반경만 저장한다.
  - 시간대(KST, 업무 시계 기준): 토·일 → `WEEKEND`, 평일 18:00 이후 또는 08:00 이전 → `NIGHT`, 나머지 → `DAYTIME`.
- 결과
  - 기록 성공: `unmet_need_logged=true`, 메시지 "조건에 맞는 등록 식사처가 없습니다"
  - 결과 있음: `false`, `null`
  - 조회 실패: 503
  - 기록만 실패: 롤백한 뒤 빈 목록, `false`, "검색 결과 없음, 수요 기록 실패"
- `Cache-Control: no-store`.
- 프론트는 사용자가 직접 검색할 때만 부른다. 자동 미리 불러오기나 자동 재시도는 하지 않는다. 사용자가 다시 누르면 별도 검색으로 집계한다.
- 데이터: 무료급식소와 아동급식카드 가맹점 공공데이터(§14), 서울 범위.

**11. `GET /api/sse/admin`, `GET /api/sse/app/{household_id}`** [8판]
- 각각 ADMIN 전용, 본인 가구 전용. 이벤트는 §11.

**12. `GET /api/system/health`** [8판]
- `SELECT 1`이 성공하면 `{status: "ok"}`, 실패하면 503 `{status: "unavailable"}`.

**삭제:** `GET /api/admin/inventory`

### 10.2 신규 경로
경로 이름과 동작은 이 문서가 기준이다. 프론트(김동원)는 이 이름에 맞추고, 기존 프론트 코드와 다른 곳은 구현 보고(§0.5)에 목록으로 적는다. [확정]

**N1. `POST /api/app/support-requests`** (BENEFICIARY, `Idempotency-Key` 필수)
- 요청:
  ```json
  {"service_type": "FREE_MEAL", "request_type": "ONCE", "institution_id": 2, "place_id": null,
   "start_date": "2026-12-21", "end_date": "2026-12-21", "repeat_days": [], "meal_slot": "LUNCH"}
  ```
- 대상 가구는 토큰에서 정한다. 본문에 `household_id`를 받지 않는다.
- `institution_id`는 LUNCHBOX와 FREE_MEAL에서 필수다. MEAL_CARD는 null이고, `place_id`는 선택이다.
- 처리는 §8.6을 따른다.
- 응답:
  ```json
  {"support_request_id": 10, "service_type": "FREE_MEAL", "deduplicated": false,
   "schedules": [{"schedule_id": 31, "service_date": "2026-12-21", "meal_slot": "LUNCH", "delivery_date": null,
                  "status": "CONFIRMED", "display_status": "CONFIRMED", "can_cancel": false,
                  "cancel_deadline": "2026-12-20T18:00:00+09:00", "deadline_info": "DEFAULT"}],
   "institution": {"name": "…", "target_text": "…"},
   "warnings": [{"code": "ELIGIBILITY_UNKNOWN"}]}
  ```

**N2. `POST /api/admin/support-requests`** (ADMIN, `Idempotency-Key` 필수)
- 요청은 N1과 같고 `household_id`가 추가된다.
- LUNCHBOX는 바로 `CONFIRMED`가 된다.

**N3. `GET /api/admin/support-requests?status=PENDING`** (ADMIN)
- 정렬: 가장 이른 기준일 오름차순. LUNCHBOX는 배송일이 기준이다.
- 항목: `{support_request_id, household_id, masked_name, service_type, request_type, dates, first_due_date, created_at, requester_role, eligibility, warnings}`

**N4. `POST /api/admin/supports/approve`** (ADMIN)
- 요청: `{support_request_id}`
- 처리 순서:
  1. 가구를 잠근다.
  2. 그 신청의 `PENDING` 회차 중 기준일 ≥ 오늘인 것만 승인 대상으로 잡는다. 지난 회차는 `PENDING`으로 남고, 화면에는 만료로 보인다. [확정]
  3. 승인 대상이 하나도 없으면 409 `REQUEST_EXPIRED`.
  4. 승인 대상마다 칸 점유를 다시 검사한다. 하나라도 걸리면 전체를 실패시키고 409 `SCHEDULE_CONFLICT`와 `failed_dates`를 준다.
  5. 모두 통과하면 `CONFIRMED`로 바꾸고 `confirmed_by`에 담당자를 기록한다. 같은 칸의 `PLANNED`는 `SUPERSEDED`로 바꾼다.
  6. 감사 `SUPPORT_APPROVED`, 커밋한 뒤 `SCHEDULE_CHANGED`.
- SOS는 해제하지 않는다. [확정]
- 응답: `{support_request_id, schedules, household}`. `household`는 갱신된 관제 행이다.
- 대상 회차가 이미 전부 `CONFIRMED`면 200 `already=true`.

**N5. `POST /api/admin/supports/reject`** (ADMIN)
- 요청: `{support_request_id, reason_code}`
- `PENDING` 회차를 모두 `REJECTED`로 바꾼다. 감사 `SUPPORT_REJECTED`, 커밋한 뒤 `SCHEDULE_CHANGED`.

**N6. `POST /api/admin/supports/urgent`** (ADMIN, `Idempotency-Key` 필수)
- 요청: `{household_id, institution_id, reviewed_sos_log_id, eligibility_exception, reason_code}`
  - `reviewed_sos_log_id`는 정수 또는 null. 프론트는 긴급 지원 창을 열 때 확인한 `active_sos_log_id`를 고정해서 보낸다. SSE로 목록이 바뀌어도 이 값은 자동으로 바꾸지 않는다.
  - `eligibility_exception`은 기본 false.
- 처리는 §8.10, §8.11 ①을 따른다.
- 응답: `{schedule, sos_released, household, deadline_info}`
- 커밋한 뒤 `SCHEDULE_CHANGED`를 보내고, SOS가 풀렸으면 `SOS_RESOLVED`도 보낸다.

**N7. `POST /api/app/schedules/{schedule_id}/cancel`** (BENEFICIARY)
- 본인 가구의 회차만 취소할 수 있다. 다른 가구 회차면 403.
- 긴급 도시락은 409 `URGENT_CANCEL_NOT_ALLOWED`.
- 취소 마감이 지났으면 409 `CANCEL_DEADLINE_PASSED`. MEAL_CARD는 마감이 없다.
- 누가 만든 회차인지는 따지지 않는다. 긴급이 아니면 본인 가구 회차는 마감 전까지 취소할 수 있다. [확정]
- 처리 결과: `CANCELLED`, 감사 `SCHEDULE_CANCELLED`, `SCHEDULE_CHANGED`. 취소는 회차 하나 단위다. [팀 7번]

**N8. `POST /api/admin/schedules/{schedule_id}/cancel`** (ADMIN)
- 요청: `{reason_code?}`
- 마감과 관계없이 종료 상태가 아닌 회차를 취소할 수 있다.
- 긴급 도시락을 취소하면 §8.13 (B) 목록에 올라간다.

**N9. `GET /api/app/schedule?start_date&end_date`** (BENEFICIARY)
**N10. `GET /api/admin/households/{household_id}/schedule?start_date&end_date`** (ADMIN)
- 기본 범위는 오늘부터 오늘+6. 범위가 14일을 넘으면 422 `INVALID_RANGE`.
- 응답은 `get_support_schedule`의 결과다:
  ```json
  {"household_id": 1, "start_date": "…", "end_date": "…", "denominator": 21,
   "days": [{"date": "…", "covered": 2, "shortage": 1, "planned": 0, "pending": 0,
             "baseline_risk": null, "projected_risk": null, "factors": null, "risk_band": "UNKNOWN",
             "slots": [{"meal_slot": "BREAKFAST", "need": "SELF", "slot_state": "COVERED_SELF", "source": "SELF"}]}]}
  ```

**N11. `GET /api/app/policies`** (BENEFICIARY)
- 응답: `[{policy_id, name, service_type, eligibility, unknown_requirements: [{code, label, how_to_confirm}], source_note}]`
- `ELIGIBLE`과 `UNKNOWN`만 담고, `policy_id` 오름차순으로 준다.

**N12. `GET /api/admin/households/{household_id}/policies`** (ADMIN)
- 형식은 N11과 같고, `INELIGIBLE`도 포함한다. [확정]

**N13. `GET /api/app/institutions?service_type=&lat=&lng=`** (BENEFICIARY)
- 서울의 LUNCHBOX와 FREE_MEAL 기관 목록이다.
- 항목: `{institution_id, service_type, name, address, phone, target_text, meal_slot, meal_start, meal_end, operating_days, capacity_per_slot, is_virtual, data_ref_date, info: {operating_days, meal_window, capacity, apply_deadline, cancel_deadline, urgent_cutoff}}`. `info`의 각 값은 `info_status`다.
- `lat`과 `lng`가 있으면 거리순, 없으면 이름순. [확정]

**N14. `GET /api/admin/institutions`** (ADMIN)
- N13의 항목에 `links: {display_issued, manage_issued}`가 추가된다.

**N15. `POST /api/admin/institutions/{institution_id}/links`** (ADMIN)
- 요청: `{kind}` (`DISPLAY` | `MANAGE`)
- 응답: `{institution_id, kind, token, page_path}`. `page_path`는 `/inst/display/{token}` 또는 `/inst/manage/{token}`이다(프론트 페이지 경로).
- 같은 종류의 이전 토큰은 무효가 된다. 감사 `INSTITUTION_LINK_ISSUED`.

**N16. `GET /api/inst/display/{token}`** (DISPLAY 토큰)
- 응답: `{institution_name, business_date, is_operating_day, meal_slot, meal_start, meal_end, code, message, demo_notice}`
  - 운영일이 아니면 `code`는 null이고, `message`는 "오늘은 운영하지 않는 날입니다".
  - `demo_notice`는 `DEMO_MODE`일 때 true다. 화면에 "예약·출석은 시연용 가상 데이터"를 표시한다.
- 개인정보는 넣지 않는다. `Cache-Control: no-store`.

**N17. `GET /api/inst/manage/{token}`** (MANAGE 토큰)
- 응답: `{institution_name, meal_slot, capacity_per_slot, capacity_info_status}`

**N18. `PUT /api/inst/manage/{token}/capacity`** (MANAGE 토큰)
- 요청: `{capacity_per_slot}` (0 이상의 정수 또는 null)
- 감사 `CAPACITY_CHANGED`. 행위자는 기관 링크다.

**N19. `POST /api/app/attendance`** (BENEFICIARY)
- 요청: `{institution_id, code}`
- 처리는 §8.12를 따른다.
- 응답: `{schedule_id, status: "ATTENDED", already, is_walkin, meal_slot, institution_name}`

**N20. `GET /api/admin/meal-checks`** (ADMIN)
- §8.13의 목록이다.
- 항목: `{schedule_id, household_id, masked_name, dong_name, reason, institution_name, meal_slot, meal_end, has_contact_person, sos_active, risk_level, risk_score, check_attempts}` → **v5.3: `risk_level`, `risk_score` 대신 `today_risk`, `risk_band`. `v5.3_변경.md` V1**

**N21. `POST /api/admin/meal-checks/{schedule_id}/result`** (ADMIN)
- 요청: `{outcome}` (`ATE` / `NOT_EATEN` / `NO_CONTACT`)
- 응답: `{schedule_id, status, check_outcome, check_attempts, in_list}`
- 감사: `ATE`와 `NOT_EATEN`은 `MEAL_CHECK_RESOLVED`, `NO_CONTACT`는 `MEAL_CHECK_ATTEMPT`. 커밋한 뒤 `SCHEDULE_CHANGED`.

**N22. `GET /api/admin/households/{household_id}/meal-needs`** (ADMIN)
- 응답: `{household_id, is_default, grid: {"1": {"BREAKFAST": "SELF", "LUNCH": "NEED", "DINNER": "NEED"}, …, "7": {…}}}`

**N23. `PUT /api/admin/households/{household_id}/meal-needs`** (ADMIN)
- 요청: `{grid}`. 21칸이 모두 들어 있어야 한다. 빠지면 422.
- 저장한 뒤 감사 `MEAL_NEED_CHANGED`. 요약에는 바뀐 칸만 코드로 남긴다(예: `1:LUNCH:SELF`).

**N24. `POST /api/admin/households/{household_id}/force-logout`** (ADMIN)
- 응답: `{household_id, token_version}`. 감사 `FORCE_LOGOUT`.

**N25. `GET /api/system/clock`** (공개)
- 응답: `{business_now, business_today, demo_mode, demo_auto_login}`. 프론트는 시연 모드일 때 "시연 시각: …" 라벨을 보여 준다. → **v5.3: `demo_auto_login` 추가. V11**

**N26. `PUT /api/admin/demo/clock`** (ADMIN, `DEMO_MODE=true`일 때만)
- 요청: `{business_now}` (ISO 8601, `+09:00`)
- 시연 모드가 아니면 404. 감사 `DEMO_CLOCK_CHANGED`.

**N27. `POST /api/admin/households`** (ADMIN) — 가구 등록과 계정 발급 [확정]
- 회원가입 대신 담당자가 가구와 계정을 함께 만든다.
- 요청:
  ```json
  {"full_name": "홍길동", "phone": "010-0000-0000", "detail_address": "서울특별시 중구 …",
   "medical_note": null, "dong_name": "신당동",
   "household_type": "ELDERLY_ALONE", "age": 78, "household_size": 1,
   "recognized_income": null, "has_mobility_issue": true, "disability_severity": "NONE",
   "has_child_meal_risk": null, "has_contact_person": false,
   "voucher_balance": 0, "monthly_voucher_limit": 150000, "income_band": null, "self_rated_health": null}
  ```
  - 필수: `full_name`, `phone`, `detail_address`, `dong_name`, `household_type`, `age`, `household_size`, `disability_severity`. 나머지는 생략하면 null 또는 DB 기본값이다.
  - 소득, 거동, 결식 우려처럼 모르는 값은 null로 둔다. 정책 판단은 DB 뷰가 `UNKNOWN`으로 계산한다.
- **동 검증:** `dong_name`이 `admin_dongs.adm_dong_name`에 없으면 422 `INVALID_DONG`.
- **좌표** [확정]: 서버가 `admin_dongs`에서 `dong_name`의 `center_lat`, `center_lng`를 읽어 가구 좌표로 넣는다. 요청에서 좌표를 받지 않는다.
  - 그 동의 기준 좌표가 비어 있으면 롤백하고 409 `DONG_COORDINATES_MISSING`.
- **마스킹 이름:** 서버가 `full_name`으로 만든다. 2자는 `김*`, 3자 이상은 첫 글자 + `*` × (길이−2) + 끝 글자(예: `김*철`).
- **아이디와 첫 비밀번호:** 둘 다 서버가 `secrets`로 만든다. 아이디는 `dd` + 숫자 6자리(요청에서 받지 않는다). 비밀번호는 10자를 만든다. 헷갈리는 문자(0, O, 1, l, I)는 뺀다. DB에는 `extensions.crypt(:pw, extensions.gen_salt('bf'))` 해시만 저장한다.
- **처리:** 새 Session의 `with db.begin():` 안에서 `users`(role=`BENEFICIARY`, `display_name`=마스킹 이름, `token_version`=1)와 `households`를 넣는다. 암호화 칸 4개는 `extensions.pgp_sym_encrypt(:value, :enc_key)`로 넣는다. `medical_note`가 null이면 null로 둔다.
  - `risk_score`, `risk_level`, `predicted_d_day`, `sos_active`는 DB 기본값을 쓴다.
  - **확인 플래그** (DB v4 `households`): `household_size_verified`는 true로 넣는다(담당자가 직접 입력한 값이므로). `voucher_balance_verified`는 요청에 `voucher_balance`가 있을 때만 true, 없으면 false다. false인 값은 AI 입력 뷰에서 null로 나간다(§8.19).
  - 만든 아이디가 이미 있으면(`login_id` 유일 제약) 롤백하고 새 아이디로 다시 시도한다. 최대 5번까지, 그래도 겹치면 500.
  - 감사 `HOUSEHOLD_REGISTERED`(대상 households). 요약은 코드만 남긴다(예: `ELDERLY_ALONE`).
- **응답:** `{household_id, user_id, login_id, initial_password, masked_name, dong_name, lat, lng}` (`lat`, `lng`는 동 기준 좌표)
  - `initial_password`는 이 응답에서 한 번만 보여 준다. 다시 볼 수 없고, 잃어버리면 N28로 새로 만든다.
  - `Cache-Control: no-store`. 비밀번호와 개인정보를 로그에 남기지 않는다.
- 담당자는 아이디와 첫 비밀번호를 대상자나 보호자에게 직접 전달한다. 전달 기능(SMS 등)은 만들지 않는다(§1.4).

**N28. `POST /api/admin/households/{household_id}/reset-password`** (ADMIN) [확정]
- 그 가구 계정의 비밀번호를 새로 만든다. 규칙은 N27의 첫 비밀번호와 같다.
- 같은 트랜잭션에서 `token_version`을 1 올린다. 기존 로그인은 모두 401 `TOKEN_REVOKED`가 된다.
- 감사 `PASSWORD_RESET`(대상 users). 요약 `TV=3`.
- 응답: `{household_id, login_id, new_password, token_version}`. `new_password`는 한 번만 보여 준다. `Cache-Control: no-store`.
- 가구에 연결된 계정이 없으면 404.

---

## 11. SSE 이벤트
| 이벤트 | 데이터 | 받는 쪽 | 보내는 때 |
|---|---|---|---|
| `EMERGENCY_SOS` [8판] | `{log_id, household_id, masked_name, dong_name}` | 관제 | 신규 SOS를 커밋한 뒤(중복은 제외) |
| `SOS_RESOLVED` [8판] | `{household_id, log_id}` | 관제와 해당 가구 | `RESOLVED` 처리 또는 긴급 도시락으로 SOS가 풀린 뒤 |
| `SCHEDULE_CHANGED` | `{household_id, support_request_id, schedule_ids, date_from, date_to, change}` | 관제와 해당 가구 | 생성, 승인, 거절, 취소, 출석, 미출석, 계획 대체를 커밋한 뒤 |

- `change` 값: `CREATED`, `APPROVED`, `REJECTED`, `CANCELLED`, `ATTENDED`, `NO_SHOW`, `SUPERSEDED`
- 이벤트를 받은 쪽은 REST로 다시 조회한다. 재연결할 때도 REST로 상태를 복구한다. [8판]

---

## 12. 감사 기록 action 목록
요약(summary)에는 코드만 남긴다. 이름, 자유문, 건강 정보, 상담 내용은 넣지 않는다.

| action | 대상 | summary 예 |
|---|---|---|
| `PROFILE_VIEW` [8판] | households | 없음 |
| `SOS_FOLLOW_UP` [8판] | meal_logs | `RESOLVED` |
| `SUPPORT_REQUEST_CREATED` | support_requests | `LUNCHBOX:RECURRING:4` |
| `SUPPORT_APPROVED` | support_requests | `CONFIRMED:3` |
| `SUPPORT_REJECTED` | support_requests | `INELIGIBLE` |
| `SCHEDULE_CANCELLED` | support_schedules | `USER_REQUEST` |
| `URGENT_LUNCHBOX_CREATED` | support_schedules | `SOS_RESPONSE:EXCEPTION=1:SOS_RELEASED=1` |
| `ATTENDANCE_RECORDED` | support_schedules | `WALKIN=0` |
| `MEAL_CHECK_RESOLVED` | support_schedules | `NOT_EATEN` |
| `MEAL_CHECK_ATTEMPT` | support_schedules | `NO_CONTACT:2` |
| `MEAL_NEED_CHANGED` | households | `1:LUNCH:SELF` |
| `INSTITUTION_LINK_ISSUED` | institutions | `DISPLAY` |
| `CAPACITY_CHANGED` | institutions | `20` 또는 `NULL` |
| `FORCE_LOGOUT` | users | `TV=3` |
| `DEMO_CLOCK_CHANGED` | 없음 | `2026-12-21T11:40` |
| `HOUSEHOLD_REGISTERED` | households | `ELDERLY_ALONE` |
| `PASSWORD_RESET` | users | `TV=3` |

- 기존 `audit_logs`의 action CHECK 제약과 행위자 칸이 위 값을 허용하는지는 DB 확인 사항이다(§18). 기관 링크처럼 사용자가 아닌 행위자도 포함된다.
- DB가 새 테이블에 감사 트리거를 만들면, 앱은 같은 action을 중복으로 기록하지 않는다.

---

## 13. 보안과 개인정보
- 엔진에 `hide_parameters=True`를 설정하고, 로그에 SQL 인자와 민감값을 남기지 않는다(§3.3).
- 복호화는 프로필 API에서만 한다. 목록, SSE, 기관 화면에는 마스킹된 이름만 쓴다.
- 기관 표시 화면과 관리 화면에는 개인정보를 전혀 넣지 않는다.
- 기관 링크 토큰은 해시로 저장하고, 재발급하면 이전 것을 무효로 한다(§5.4).
- 출석 번호는 5회까지만 틀릴 수 있다(§8.12).
- 수혜자 토큰은 30일 자동 연장, 담당자 토큰은 8시간이다. 강제 로그아웃이 가능하다(§5).
- `Cache-Control: no-store`를 붙이는 응답: 프로필, 지도 검색, 기관 표시·관리, 가구 등록(N27), 비밀번호 재설정(N28).
- 첫 비밀번호와 재설정 비밀번호는 응답에서 한 번만 보여 주고, 원문을 저장하거나 로그에 남기지 않는다.
- 가구의 실제 주소 좌표는 저장하지 않는다. 좌표는 동 기준 좌표뿐이고, 상세 주소는 암호화 칸에만 있다(§1.2).
- 시연용 경로(N26)는 시연 모드가 아니면 404다. → v5.3: 시연 자동 준비 스키마를 쓰는 동안은 모든 경로가 이 PC(127.0.0.1·::1)에서만 열린다(V11)
- 시드의 키와 비밀번호는 코드나 로그에 복사하지 않는다. [8판]
- 시드 SQL에도 실제 키와 비밀번호를 적지 않는다. [확정] 시드 파일 맨 위의 설정 한 곳(`_seed`)에 자리표시자만 두고, 실행하는 사람이 실행 직전에 채운다. 채운 파일은 저장소에 올리지 않는다. → v5.3: 예외로 공개 시연 비밀번호 `Demo1234`는 코드 상수 하나에 둔다(시연 자동 준비 전용, V11)
  - 시드의 암호화 키는 서버의 `DB_ENC_KEY`와 같아야 프로필 조회(§10.1의 5번)가 된다.

---

## 14. 데이터 출처와 시드

### 14.1 출처
| 용도 | 출처 | 쓰는 항목 |
|---|---|---|
| FREE_MEAL 기관 | 공공데이터포털 **전국무료급식소표준데이터** (식별자 15013107, 연간 갱신) | 시설명, 소재지 주소, 운영기관명, 전화번호, 급식장소, 급식대상, 급식시간, 급식요일, 운영시작·종료일자, 위도, 경도, 데이터기준일자 |
| MEAL_CARD 가맹점 (지도) | 공공데이터포털 **전국아동복지급식정보표준데이터** (식별자 15034530) | 가맹점명, 주소, 위도, 경도, 전화번호, 평일·토요일·공휴일 운영 시각, 배달 시각, 관리기관 |
| LUNCHBOX 규칙 | 서울시 **저소득 어르신 급식지원사업**: 도시락배달은 65세 이상, 주 7회 / **서울밥상**: 복지관 등 거점수행기관이 배송, 일주일 치를 평일에 나눠 배송 | 대상 나이, 횟수, 배송 방식 |
| 정책 출처 문구 | 위 자료와 서울시 아동급식 안내 | 정책 화면 하단의 출처 한 줄(`source_note`) |

### 14.2 공공데이터 변환 규칙 [확정]
- **급식시간**
  - 정규식 `(\d{1,2}):(\d{2})\s*[-~]\s*(\d{1,2}):(\d{2})`로 시작과 종료 시각을 뽑는다.
  - 앞에 붙은 말로 끼니를 정한다: 조식 → `BREAKFAST`, 중식 → `LUNCH`, 석식 → `DINNER`.
  - 앞에 붙은 말이 없으면 시작 시각으로 정한다: 10:30 전 → `BREAKFAST`, 16:00 전 → `LUNCH`, 그 이후 → `DINNER`.
  - 시작 시각만 있으면(예: `중식(12:00)`) 종료 시각은 시작+60분으로 하고, 정보 상태는 `DEFAULT`다.
  - 변환에 실패하면 null로 두고 기본 배식 시간을 쓴다(`DEFAULT`).
- **급식요일**
  - `월+화+수…` 형식은 ISO 요일 숫자로 바꾼다. `매일`은 1~7이다.
  - 그 밖의 형식(예: `주1회(별도 공지)`)은 null로 두고 기본값을 쓴다(`DEFAULT`).
- **운영 기간:** 시연일이 운영시작·종료일자 범위 밖이면 그 기관은 시드에서 뺀다.
- **위도, 경도, 데이터기준일자:** 그대로 쓴다.

### 14.3 도시락 기관과 무료급식소 [확정: 2026-12-18 중구 조사 반영]
- 공공데이터에는 기관별 배송 일정이 없다. 무료급식소 표준데이터에도 서울 중구의 운영 중인 행이 없다(1건 있으나 2024-07-26 운영 종료).
- 그래서 중구청 시설 안내와 언론으로 식사 사업이 확인된 복지관 2곳(신당·중림 종합사회복지관)을 실명으로 넣는다.
  - 서비스마다 기관 행을 하나씩 둔다(복지관 1곳 = 도시락 행 + 급식소 행).
  - `data_source=SEOUL_RULE`, `is_virtual=false`. 요일·시간 등 서울시 기준으로 채운 값은 `DEFAULT`로 표시한다(§8.18).
  - 출처가 없는 값(배식 시간, 정원, 저염식 여부, 메뉴, 급식대상 문구)은 넣지 않는다.

### 14.4 시연 시드 요구 사항 (DB 담당이 작성, 코어 테스트의 기준)
- **기관**
  - FREE_MEAL·LUNCHBOX: §14.3의 복지관 2곳.
  - 카드 가맹점: 아동복지급식정보 표준데이터의 중구 실제 행 몇 곳. 지어낸 가맹점은 이름에 "(시연)"을 붙이고 전화번호를 비운다.
- **실명 표시:** 실제 기관 이름은 그대로 쓴다. 대신 화면에 "예약·출석은 시연용 가상 데이터"를 표시해서 실제 기관과 연동된 것처럼 보이지 않게 한다.
- **공휴일:** 시연 기간의 공휴일(예: 2026-12-25, 2027-01-01)을 넣는다. 시연일부터 7일 안에 공휴일이 없으면 `is_virtual=true`인 가상 휴무일을 하루 넣어 "정기 신청 전체 실패" 장면을 보여 준다.
- **날짜:** 고정 날짜가 아니라 시연일을 기준으로 상대 날짜로 만든다.
  - 기준일은 시드 맨 위 `_seed.demo_date` 하나로 정한다. 실제 오늘 날짜(`CURRENT_TIMESTAMP`)를 쓰지 않는다. [확정]
  - `demo_date`는 서버의 `DEMO_NOW` 날짜와 같아야 한다. 다르면 시드의 "오늘" 회차가 시연 화면에 나오지 않는다.
  - 시드가 넣는 신청·회차의 생성·확정 시각도 기준일로 정한다(전날 10:00 등). 마감 규칙(§8.4)에 어긋나지 않게 한다.
- **가구 페르소나 4개:** 정책 판단 값은 DB가 넣는다.

| 가구 | 특징 | 기대 정책 판단 | 보여 줄 흐름 |
|---|---|---|---|
| A | 72세, 혼자 사심, 거동 불편, 연락인 있음 | 도시락 ELIGIBLE, 무료급식소 ELIGIBLE | 도시락 신청 → 승인 → 그래프 반영. 같은 점심에 급식소 출석이 거절되고 "도시락을 못 받았어요" → 후속 확인 |
| B | 63세 | 도시락 INELIGIBLE, 무료급식소 ELIGIBLE | 급식소 예약 → 인증번호로 출석. 출석하지 않은 날은 "식사 확인 필요" |
| C | 아동 가구, 보호자가 계정 사용, 카드 잔액 8,000원 | 카드 UNKNOWN (미확인 요건 1개) | 저녁 카드 이용 계획, 잔액 경고, 확인 안내 |
| D | 혼자 사심, 고위험, 연락인 없음 | 도시락 UNKNOWN | SOS → 긴급 지원 필요 → 긴급 도시락(요건 예외) → SOS 해제. "식사 확인 필요" 목록 맨 위 |

- **재시연:** 리허설로 상태가 바뀌므로, 시드 스크립트를 다시 실행해 초기화하는 절차를 둔다. 코어가 자동으로 실행하지 않는다. → v5.3: 자동 준비 방식은 시연 스키마를 지우고 서버를 다시 켠다(`01_SETUP.md` §7)

### 14.5 시연 시계 운영 예 (`DEMO_NOW=2026-12-21T09:30:00+09:00`, 월요일)
| 시각 | 장면 |
|---|---|
| 09:30 | A 도시락 정기 신청 → 승인, D SOS → 긴급 도시락 |
| 11:40 | B 출석 인증번호 입력, A의 출석 거절 화면 |
| 13:40 | 출석 미확인 → "식사 확인 필요" 목록 |
| 19:00 | 근무시간 외 도시락 신청 → `AFTER_HOURS_QUEUED` |

장면 사이의 시각 이동은 N26으로 한다.

**시연 준비 순서** [확정] → v5.3: 두 방식(자동 준비·수동 시드)의 순서는 `01_SETUP.md` §7
1. 시드 맨 위 `_seed`에 `demo_date`(예: `2026-12-21`), 암호화 키, 시연 비밀번호를 채운다.
2. 시드(03)를 실행한다.
3. 서버를 `DEMO_MODE=true`, `DEMO_NOW={demo_date}T09:30:00+09:00`, `DB_ENC_KEY`=1의 키로 다시 시작한다.
4. 리허설 뒤에는 1~3을 다시 한다.

---

## 15. 프론트 연동 메모 (수혜자는 모바일 웹)
- **입력 화면:** 큰 글씨, 한 화면에 질문 하나. 출석 번호 입력란은 `inputmode="numeric"`, 4자리.
- **홈 화면 바로가기:** 앱 설치 없이 브라우저의 "홈 화면에 추가"로 쓰도록 안내한다.
- **토큰 갱신:** 웹을 열 때마다 `POST /api/app/auth/refresh`를 부른다(§5.3).
- **SOS 버튼:** §9.2의 키 규칙을 지킨다. "도시락을 못 받았어요" 버튼도 같은 SOS다.
- **출석 거절:** 409 `SLOT_ALREADY_COVERED`를 받으면 §8.12의 문구와 버튼을 보여 준다.
- **통신이 불안할 때:** 출석을 다시 보내서 `already=true`를 받으면 "출석 완료"로 보여 준다.
- **정보 상태:** `UNKNOWN`은 "이용 정보 없음", `DEFAULT`는 "기본값"으로 표시한다.
- **위험 지수 표시:** → **v5.3: 그래프 없음.** 끼니 칸은 `COVERED_SELF`와 `COVERED_SERVICE`를 같은 "확보" 색으로, `PLANNED`·`PENDING`은 서로 다른 색, `GAP`은 부족 색으로 보여 준다. 날짜별 위험 지수는 숫자와 `risk_band` 단계로, 기본 위험 지수는 숫자 하나로 따로 둔다(§8.19, `v5.3_변경.md` V1).
- **경고:** `AFTER_HOURS_QUEUED`는 "다음 근무 시작 시 순차 확인", `LOW_BALANCE`는 잔액 경고, `ELIGIBILITY_UNKNOWN`은 확인 안내.
- **기관 표시 화면:** PC, 태블릿, 휴대폰에서 모두 큰 숫자와 오늘 날짜가 보이게 반응형으로 만든다.
- **시연 모드:** "시연 시각" 라벨과 "예약·출석은 시연용 가상 데이터"를 표시한다. → v5.3: `demo_auto_login`이 참이면 로그인 화면에 간편 로그인 버튼(V11)
- **긴급 지원 창:** 창을 열 때 확인한 `active_sos_log_id`를 `reviewed_sos_log_id`로 고정한다.

---

## 16. 테스트 (격리 DB, 업무 시계 사용)
특별히 적지 않으면 업무 기준 시각은 **2026-12-21(월) 10:00**이다. 공휴일은 12-25와 2027-01-01이다. 기관 B는 FREE_MEAL, 점심 11:30~13:00, 월~금 운영이다.

테스트에 필요한 사전 데이터(예: 12-21 점심 도시락 CONFIRMED)는 마감 규칙에 걸리지 않도록 업무 시계를 앞으로 돌려 만들거나 시드로 넣는다.

**테스트 DB 준비** [확정 2026-12-19]
- 테스트 DB에는 01 → 02를 한 번 실행한다. 시드 03은 키·비밀번호를 테스트용 값으로 채운 복사본(`tests/sql/03_seed_test.sql`, 저장소에는 자리 표시 버전만)을 쓴다.
- pytest 세션 시작 fixture가 `TEST_DATABASE_URL`에만 그 복사본을 실행해서 초기화한다. 시작 전에 `TEST_DATABASE_URL`이 비어 있지 않고 `DATABASE_URL`과 다른지 먼저 확인하고, 아니면 바로 멈춘다.
- 테스트끼리 영향을 주지 않도록, 데이터를 바꾸는 테스트 모듈 앞에서 시드를 다시 실행하거나 테스트 안에서 만든 행만 검사한다.
- 앱 코드(서버)는 어떤 SQL 파일도 실행하지 않는다(§0.3).

| # | 시나리오 | 기대 결과 |
|---|---|---|
| T01 | ADMIN과 BENEFICIARY로 로그인 | 역할별 만료 시각이 다르고, 토큰에 `tv`가 있음 |
| T02 | 토큰 갱신, 그다음 강제 로그아웃 | 갱신하면 새 토큰. 강제 로그아웃 뒤 기존 토큰은 401 `TOKEN_REVOKED` |
| T03 | 수혜자가 다른 가구의 홈을 조회 | 403 |
| T04 | 정책 목록 | A에는 도시락이 있음. B에는 도시락이 없음. C의 카드는 UNKNOWN과 확인 안내 |
| T05 | FREE_MEAL 단건 12-21 점심 (10:00) | `CONFIRMED` |
| T06 | 같은 신청을 12:00에 | 409 `SCHEDULE_CONFLICT`, 사유 `APPLY_DEADLINE_PASSED` |
| T07 | FREE_MEAL 정기 12-21~2027-01-01, 월·수·금 | 409, `failed_dates`에 12-25와 01-01(`HOLIDAY`). 생성된 행 0건 |
| T08 | FREE_MEAL 정기 12-21~12-30, 월·수 | 4행 `CONFIRMED` |
| T09 | 단건 12-28 (D+7) / 정기 종료일 2027-01-04 (D+14) | 둘 다 422 `OUT_OF_RANGE` |
| T10 | 수혜자 LUNCHBOX 12-22 점심, 그다음 같은 칸을 다른 키로 다시 신청 | 처음은 `PENDING`, 두 번째는 409 사유 `SLOT_PENDING_EXISTS` |
| T11 | LUNCHBOX 12-26(토) | 배송일 12-24(목)으로 표시 |
| T12 | LUNCHBOX 저녁 | 409 사유 `MEAL_NOT_PROVIDED` |
| T13 | T10의 신청 승인 | `CONFIRMED`, `confirmed_by`에 담당자, 일정 칸 `COVERED_SERVICE` |
| T14 | 12-23 점심 도시락이 PENDING인 상태에서 같은 칸에 FREE_MEAL을 확정한 뒤 승인 | 409 `SCHEDULE_CONFLICT` |
| T15 | 12-21~12-24 정기 도시락 PENDING을 12-23(업무 시계)에 승인 | 12-21과 12-22는 PENDING으로 남고 만료로 표시. 12-23과 12-24는 `CONFIRMED` |
| T16 | 거절한 뒤 다시 거절 | `REJECTED`, 두 번째는 200 `already=true` |
| T17 | 같은 키·같은 본문을 동시에 5번 / 같은 키·다른 본문 | 신청 1건만 생김 / 409 `IDEMPOTENCY_KEY_REUSED` |
| T18 | 12-22 도시락 CONFIRMED를 12-21 18:01에 수혜자가 취소, 그다음 담당자가 취소 | 수혜자는 409 `CANCEL_DEADLINE_PASSED`, 담당자는 `CANCELLED` |
| T19 | C의 12-22 점심 카드 계획, 그다음 업무 시계 12-22 11:40에 C가 예약 없이 급식소 출석 | `PLANNED`와 `LOW_BALANCE` 경고. 출석 뒤 계획은 `SUPERSEDED` |
| T20 | 11:40, B의 예약이 있는 상태에서 올바른 번호 입력, 그다음 같은 번호를 다시 보냄 | `ATTENDED` / 200 `already=true` |
| T21 | 11:40, 예약 없는 가구가 출석 | `ATTENDED`, `is_walkin=true`, 정원과 무관 |
| T22 | 12-21 점심 도시락이 CONFIRMED인 A가 급식소에 출석 | 409 `SLOT_ALREADY_COVERED`, `existing` 포함 |
| T23 | 13:40에 출석 / 12-25에 출석 / 번호를 5번 틀린 뒤 6번째 | `ATTENDANCE_WINDOW_CLOSED` / `NOT_OPERATING_DAY` / 429 |
| T24 | 정원 1일 때 두 가구가 동시에 예약 / 정원 null | 한 건 성공, 한 건 `CAPACITY_FULL` / 제한 없음, 정보 상태 `UNKNOWN` |
| T25 | 관리 링크로 정원 변경 / 표시 링크로 정원 변경 시도 / 링크 재발급 뒤 이전 토큰 사용 | 감사 `CAPACITY_CHANGED` / 401 `INVALID_LINK` / 401 |
| T26 | 13:40, B의 예약이 있는데 출석도 GOOD 체크도 없음 | "식사 확인 필요"에 나타남. GOOD 체크가 있으면 나타나지 않음. `NOT_EATEN` 입력 → `NO_SHOW`와 `today_not_eaten`. `NO_CONTACT` 입력 → 목록에 남고 시도 횟수 1 |
| T27 | D가 SOS를 보낸 뒤, 그 `log_id`로 긴급 도시락 생성 (D는 도시락 UNKNOWN이라 `eligibility_exception=true` 포함) | `EMERGENCY_SOS`, 분류 `URGENT_SUPPORT_NEEDED`. 생성 → `CONFIRMED`, SOS 해제, `SOS_RESOLVED` |
| T28 | SOS 41을 보고 창을 연 뒤 42가 도착, 41로 긴급 도시락 생성 (예외 표시 포함) | 도시락은 생기고 SOS는 유지, 분류 `FOLLOW_UP_NEEDED` |
| T29 | 긴급 도시락: 토요일 / 마감 10:00 설정 후 10:30 / 마감 미설정 / INELIGIBLE인데 예외 표시 없음 | `NOT_WORKING_DAY` / `AFTER_CUTOFF` / 생성되고 `deadline_info=UNKNOWN` / `ELIGIBILITY_EXCEPTION_REQUIRED` |
| T30 | 긴급 도시락을 수혜자가 취소 / 담당자가 취소 | `URGENT_CANCEL_NOT_ALLOWED` / "식사 확인 필요"에 `URGENT_CANCELLED`로 나타남 |
| T31 | 12-21 도시락 CONFIRMED인 A가 SOS("도시락을 못 받았어요") | 분류 `FOLLOW_UP_NEEDED` |
| T32 | SOS가 활성인 상태에서 미래 도시락 승인 / 출석 / GOOD 체크 | 모두 SOS가 유지됨. 출석하면 `attended_after_sos=true` |
| T33 | RESOLVED 뒤 같은 RESOLVED 재전송 / NO_CONTACT 재전송 / 지난 log_id로 처리 / 오늘 지원이 없는 SOS에 RESOLVED | 200 / 409 `OUTCOME_CONFLICT` / 409 `SOS_NOT_LATEST_ACTIVE` / 처리됨 |
| T34 | 필요 끼니 기본값으로 7일 일정 조회, 그다음 월~금 점심을 SELF로 변경 | 아침 7칸이 `COVERED_SELF`, 분모 21 / 변경한 칸이 `COVERED_SELF`, 감사 `MEAL_NEED_CHANGED` |
| T35 | GOOD 체크를 한 뒤 일정 조회 | GAP 칸이 그대로 GAP |
| T36 | 모든 처리 전후 비교 | `risk_score`, `risk_level`, `predicted_d_day`가 같음 |
| T37 | 지도 검색 0건 / 홈 추천 0건 / DB 장애 | `SEARCH_EMPTY` 1건 / 기록 없음 / 503, 기록 없음 |
| T38 | 19:00에 수혜자 도시락 신청 / 19:00에 FREE_MEAL 신청 | `PENDING`과 `AFTER_HOURS_QUEUED` / 즉시 `CONFIRMED` |
| T39 | 프로필 조회 / 감사 실패를 일으킨 조회 | `PROFILE_VIEW` 커밋 뒤 평문, `no-store` / 평문 없음 |
| T40 | 각 처리 뒤 SSE / 재연결 | 커밋 뒤 이벤트 1회 / REST 결과가 DB와 같음 |
| T41 | 시연 모드 꺼짐에서 N26 / 켜짐에서 시각 변경 | 404 / 마감 판정이 바뀐 시각 기준으로 달라짐 |
| T42 | 14일 안에 NO_SHOW 2회 | `repeated_no_show=true`, 신청 제한 없음 |
| T43 | SOS 같은 키를 동시에 5번 / 새 키 | `log_id`, 감사, 미충족 수요, SSE가 각 1회 / 즉시 새 SOS [8판] |
| T44 | 수혜자가 12-26(토) 점심 도시락을 업무 시계 12-23(수) 17:59에 신청 / 같은 신청을 18:01에 / 12-24(목) 저녁 19:00에 12-27(일)분 신청 | `PENDING`, `delivery_date=12-24`, `cancel_deadline=12-23T18:00:00+09:00` / 409 사유 `APPLY_DEADLINE_PASSED` / 409 사유 `APPLY_DEADLINE_PASSED`(이용일 전날 기준이었다면 통과했을 경우) |
| T45 | `data_source=SEOUL_RULE`이고 `operating_days`가 있는 기관을 N13으로 조회 | `info.operating_days=DEFAULT`. 운영일 판정은 그 값대로 |
| T46 | `_seed.demo_date=2026-12-21`로 시드를 넣고 `DEMO_NOW=2026-12-21T09:30:00+09:00`로 홈 조회 | A의 오늘 점심이 `COVERED_SERVICE`(도시락), B의 오늘 점심이 급식소 `CONFIRMED` |
| T47 | 기준 좌표가 있는 동으로 가구 등록 / 같은 본문으로 한 번 더 등록 / 중구가 아닌 동 / 기준 좌표가 빈 동 | 200, 가구 좌표 = 동 기준 좌표, 첫 비밀번호로 로그인 성공, 정책 판단이 뷰에 나옴, 감사 `HOUSEHOLD_REGISTERED`, 아이디가 `dd`+숫자 6자리 / 200, 다른 가구·다른 아이디 / 422 `INVALID_DONG` / 409 `DONG_COORDINATES_MISSING` |
| T48 | 비밀번호 재설정 | 이전 토큰 401 `TOKEN_REVOKED`, 이전 비밀번호 로그인 실패, 새 비밀번호 로그인 성공, 감사 `PASSWORD_RESET` |
| T49 | 같은 아이디로 비밀번호 5회 틀림 / 6회째(맞는 비밀번호) / 10분 뒤 / 없는 아이디 | 401 다섯 번 / 429 `TOO_MANY_ATTEMPTS` / 로그인 성공 / 401 `UNAUTHORIZED`(틀린 비밀번호와 같은 응답) |
| T50 | AI 함수가 없음 / 400ms 걸림 / 예외 | 홈·일정 응답은 200, AI 칸만 null, `risk_band`는 `UNKNOWN` |

**성능 확인** [8판]
- 경로별로 20회 이상 측정한다.
- 기준: SSE는 p95 1초 이내, 반경 검색은 p95 100ms 이내, 오류와 누락 0건.
- 검색은 함수 실행 시간과 요청~응답 전 구간을 따로 기록한다.
- 환경(배포 주소 유형, DB 리전, 식사처 행 수, 동시 사용자, 워커 수, 예열 여부)을 함께 기록한다.

---

## 17. 논의사항 처리 결과

### 논의 9: 도시락 마감 → 확정(2026-12-18, 팀장 결정)
- 신청·취소 마감은 **배송일 전날 18:00**이다(§8.4). 주말·공휴일분은 배송일 기준으로 앞당겨진다.
- 기관별 실제 마감은 자료가 없어 넣지 않고, override가 비어 있으면 `DEFAULT`("기본값")로 표시한다.
- 근거: 이용일 기준이면 배달이 나간 뒤에도 주말분 신청·취소를 받게 된다. 신당종합사회복지관은 매일 오전 09:20~09:30에 배달을 출발한다(2025-02 기사).

### 논의 10: 긴급 도시락 마감 → 확정(2026-12-18, 팀장 결정)
- `URGENT_LUNCHBOX_CUTOFF`와 `urgent_cutoff_override`는 비워 둔다. 막지 않고 `deadline_info=UNKNOWN`, "이용 정보 없음, 기관 확인 필요"를 보여 준다(§8.10).
- 값이 확인되면 환경변수나 기관 칸에 값만 넣는다. 코드는 바꾸지 않는다.

### 논의 12: 적합성 기준표 → 이번 범위에서 제외(2026-12-19, 팀장 결정)
- 적합성 판정은 재고·품목(푸드팩) 기능에 붙는 규칙인데, 재고·품목은 이번 범위에서 이미 뺐다(§1.4).
- 식사처의 저염 여부(`is_low_sodium`)는 확인된 값만 표시하고, 판정이나 차단에는 쓰지 않는다.

### 논의 13: 그래프 위험도 변화 → v5.3에서 다시 확정(2026-12-19, 팀장 결정)
- 그래프를 쓰지 않는다. 날짜별 최종 위험 지수와 모델별 단계를 숫자로 보여 준다(§8.19, `v5.3_변경.md` 결정 21·22).

### 남은 결정
- 없음. 이 판에서 새로 정할 것이 생기면 팀장이 정하고, 명세에 [확정]으로 적는다.

---

## 18. DB 반영 현황 (이준민 수정본 2026-12-19 + 코어 패치, 2026-12-19 확인)
임시 PostgreSQL 16에서 새 DB(01→02→03→04), 재실행(01, 05, 03 다시), 이전 DB 업그레이드(05→03) 세 경우를 실행해 확인했다. 아래 이름은 최종 SQL의 실제 이름이다.
- 실행 순서: 새 DB는 `01 → 02 → 03`, 이미 만든 DB는 `05 → 02 → 03`. 검증은 `04`(키·비밀번호를 `_verify`에 03과 같은 값으로 채운 복사본으로, 저장소에 올리지 않는다).

| # | 항목 | 상태 |
|---|---|---|
| 1 | 테이블·컬럼 이름 | 완료. §6.2와 같은 이름이다. 기관은 `institutions`, 지도용 식사처는 `meal_places`(카테고리 `FREE_MEAL`, `MEAL_CARD`, `SHARING_SHOP`) |
| 2 | `users.token_version` | 완료 |
| 3 | SOS 멱등 키 | 완료. `meal_logs.request_id` + `uq_meal_logs_household_request`. 코어는 **DB 방식**만 구현한다(메모리 방식 불필요) |
| 4 | 칸 점유 부분 유일 인덱스 | 완료. `uq_support_schedules_occupied_slot` |
| 5 | 정책 판단 정보 | 완료. 뷰 `v_household_policy_eligibility(household_id, policy_id, service_type, status, unknown_requirement_codes)`. 판정 규칙은 §8.8(v4에서 소득 초과 → `UNKNOWN`) |
| 6 | `has_contact_person` | 완료 |
| 7 | 감사 action·행위자 | 완료. §12 전체와 `INSTITUTION_LINK`, `SYSTEM` 허용 |
| 8 | 새 테이블 감사 트리거 | 없음. 앱이 기록한다. SOS의 `EMERGENCY_SOS` 감사만 트리거가 기록한다 |
| 9 | 공공데이터 적재 | 표준데이터에 중구 운영 행이 없어 복지관 2곳을 직접 넣음(§14.3). 카드 가맹점은 실제 CSV 행을 받기 전까지 시연용 3곳(이름에 "시연", 전화 NULL) |
| 10 | 공휴일 | 완료. 2026-12-25, 2027-01-01, 2027-02-06~09 |
| 11 | 페르소나·상대 날짜·초기화 | 페르소나 완료. 기준일은 v4에서 `_seed.demo_date`로 바꿈(§14.4) |
| 12 | 반경 검색 카테고리 | 완료 |
| 13 | `support_cases` | 없앰. 신청·회차 테이블로 대체 |
| 14 | 동 이름 검증 | v4에서 `admin_dongs`를 01_schema로 옮김 |
| 15 | 가구 등록·재설정 감사 action | v4에서 `HOUSEHOLD_REGISTERED`, `PASSWORD_RESET` 추가. 이미 만든 DB는 `05_patch_v4.sql`을 한 번 실행 |
| 16 | 동 기준 좌표 | 완료(코어 패치 2026-12-19). 15개 동 모두 `admin_dongs`에 입력. 13곳은 중구청 동주민센터 안내 페이지의 주민센터 지도 링크 좌표, 을지로동·신당동은 Google 지도 plus code(±7m). 출처는 `coord_source`에 적었다. 시드 가구 4곳은 COALESCE로 자동으로 동 좌표를 쓴다. 필동 반경 1km 무료급식소 0곳(`SEARCH_EMPTY` 시연)은 그대로다 |
| 17 | AI 입력 확인 플래그 | DB v4 업데이트에서 `households.household_size_verified`, `voucher_balance_verified` 추가. 뷰 `v_household_risk_inputs`가 성인·아동 입력을 나눠 주고, 미확인 값은 null. 시드 4가구는 모두 true |
| 18 | 아동 모델 입력 판단 | 아동용 플래그는 만들지 않는다(연호 회신). 시드 DB에서 연호 님 모듈로 4가구를 계산해 보니 성인 3·아동 1 모두 값이 나왔다 |
| 19 | 가상 식사처 표시 | 완료(코어 패치 2026-12-19, 이준민에게 통보). `meal_places.is_virtual BOOLEAN NOT NULL DEFAULT FALSE`를 01·05에 추가. 03에서 이름이 `시연)`으로 끝나는 5곳을 TRUE로 하고 전화번호를 NULL로 한다. 04의 검증 12로 확인. 지도 검색 응답에 `is_virtual`을 넣는다(§10.1의 10번). `fn_nearby_meal_places`는 바꾸지 않고 `place_id`로 조인한다 |
| 20 | 출처 없는 값 정리 | 완료(이준민 2026-12-19). 복지관 저염·메뉴 비움, `target_text`는 원문만(중림은 NULL), `operating_days` 모두 NULL → 경로식당은 월~금 `DEFAULT`(§8.2), 도시락은 운영일을 보지 않음 |

**DB 남은 작업:** 없음. 복지관 2곳 좌표도 Google 지도 plus code로 교체했다(신당 H235+QR, 중림 HX58+QF).
- 03을 다시 고칠 때 코어 패치 줄(`is_virtual` UPDATE, `admin_dongs` 좌표 UPDATE)과 01·05의 `is_virtual` 줄을 지우지 않는다.
- 카드 가맹점 실제 행(공공데이터 15034530 중구분)은 받으면 시연 행을 대체한다. 받기 전까지는 시연 행으로 시연한다.

---

## 19. 향후 발전 (이번에 구현하지 않음)
- 스마트폰이 없는 사람을 위한 SMS 알림과 응답
- 기관 QR 출석, AI 안부전화, 응급안전안심서비스 장비 연동
- 담당자가 기관 정보(요일, 시간, 마감)를 직접 고치는 화면
- 조손 가구 같은 다인 가구의 대상자별 지원
- 전국 확장
- 기관 정원과 실제 예약 시스템 연동
- 품목 적합성 기준(팀 12번, 재고·품목 기능과 함께)

---

## 20. 구현 순서 (AI에 단계별로 맡길 때) [확정] → v5.3: 최종 단계 구성(STEP 1~10)은 `steps/00_INDEX.md`. 아래 표는 이력이다
한 번에 전체를 만들지 않는다. 단계마다 만들고, 그 단계의 테스트를 격리 DB에서 통과시킨 뒤 다음 단계로 간다. 각 단계의 결과는 §0.5 형식으로 보고한다.

| 단계 | 범위 | 통과할 테스트 |
|---|---|---|
| 1 | 설정·엔진·세션(§3), 업무 시계(N25, N26), 인증·토큰·강제 로그아웃·로그인 제한(§5, §10.1의 1·2번, N24), 헬스 체크 | T01~T03, T41, T49 |
| 2 | 가구 등록·비밀번호 재설정(N27, N28), 프로필·감사 조회(§10.1의 5·6번) | T39, T47, T48 |
| 3 | 공휴일·배송일·마감 함수(§8.1~§8.4), 정책 목록(N11, N12), 기관 목록(N13, N14) | T04, T09, T11, T44, T45 |
| 4 | 신청·승인·거절·취소(N1~N8의 긴급 제외), 중복·정원·멱등(§8.5~§8.9, §9) | T05~T08, T10, T12~T18, T24, T38 |
| 5 | 기관 링크·출석·정원 변경(N15~N19) | T19~T23, T25 |
| 6 | SOS·후속 처리·긴급 도시락(§8.10, §8.11, §10.1의 8·9번, N6) | T27~T33, T43 |
| 7 | 식사 확인 목록·결과(N20, N21), 필요 끼니(N22, N23), 일정 집계·홈·관제(§8.14, §10.1의 3·4·7번, N9, N10), 반복 미출석 | T26, T34~T36, T42, T46 |
| 8 | 지도 검색(§10.1의 10번), SSE(§3.5, §11), AI 연동(§8.19) | T37, T40, T50, 성능 확인 |

- 앞 단계의 테스트는 다음 단계에서도 계속 통과해야 한다.
- 프론트(김동원)와는 STEP 4, STEP 9, STEP 10이 끝날 때 경로·필드 이름을 맞춘다(v5.3).

---

## 부록 A. 발표 질의응답 메모 (구현 대상 아님)
- **출석 거절:** "한 끼에 하나의 지원을 배정해 한정된 자원이 더 많은 분께 돌아가게 합니다. 막는 것은 식사가 아니라 중복 배정이고, 현장 배식은 기관이 판단합니다. 도시락을 받지 못하셨으면 버튼 하나로 담당자에게 바로 연결됩니다."
- **신원 확인:** "저희는 신원을 직접 인증하지 않습니다. 복지 선정 과정에서 이미 대면 확인된 분을 담당자가 등록하고, 로그인과 기관 인증번호로 이용을 확인합니다."
- **스스로 판단하기 어려운 분:** "본인이 아무것도 하지 않아도, 신호가 없으면 시스템이 '식사 확인 필요' 목록에 올리고 담당자가 연락합니다. 보호자는 가구 계정으로 대신 체크할 수 있습니다."
- **데이터 출처:** "기관 정보는 공공데이터를 쓰고, 없는 항목은 기본값이나 '이용 정보 없음'으로 표시합니다. 도시락 규칙은 서울시 사업 기준입니다."
- **위험도:** "승인했다고 위험 점수를 바로 낮추지 않습니다. 지원 확정과 실제 식사는 다르기 때문에, 날짜별 확보 끼니를 따로 보여 줍니다."
