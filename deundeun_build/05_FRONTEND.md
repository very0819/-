# 05. 프론트 구현 지시서 (수혜자 웹 + 관제 웹, v5.3)

- 대상: 프론트를 만드는 사람과 AI 코딩 도구(Codex, Claude Code 등 어떤 모델이든 같은 결과가 나오도록 작성)
- 기준 문서: 백엔드 명세 `spec/DeundeunHankki_Core_Spec_v5.md` + `spec/v5.3_변경.md`. **API 이름·필드·코드는 이 문서와 명세가 원문이다.** 이 문서에 없는 경로나 필드를 지어내지 않는다.
- **화면의 모양(색·글꼴·간격·배치·문구 말투)은 `06_DESIGN.md`가 원문이다.** 이 문서는 무엇을 보여 주고 어느 API를 부르는지, `06_DESIGN.md`는 그것을 어떻게 보이게 하는지 정한다. 둘을 함께 따른다.
- 출발점: 김동원 님의 현재 화면(기능목록-수혜자웹, 기능목록-관제웹, 2026-12-19). 이 문서는 그 화면을 **백엔드에 연결하고, 팀 결정(v5.3)대로 고치는** 지시다.
- 시인성이 약해서 잘 구분되게 프론트를 만들어줘.

## 0. 읽는 순서와 일하는 방식
1. 이 문서 전체 → 2. `06_DESIGN.md` 전체 → 3. `spec/v5.3_변경.md` §0(결정 표)·V1(위험 지수)·V11(간편 로그인) → 4. 필요할 때만 명세의 해당 경로 설명(§10).
- 한 번에 한 화면씩 고친다. 화면마다 §9의 테스트를 같이 쓴다.
- 백엔드 응답 모양이 이 문서와 다르면 **추측해서 맞추지 말고** 차이를 보고한다(백엔드가 명세를 어긴 것일 수 있다).
- 앞으로 화면 기능을 더하거나 뺄 때는 이 문서와 `v5.3_변경.md`를 먼저 고친 뒤에 만든다.
- 화면을 하나 고칠 때마다 `06_DESIGN.md` §10의 확인 목록을 보고, 그 화면의 화면 사진을 찍어 보고에 붙인다.
추가적으로 7일 밥상 띠 부분에서 부족한걸 표현하는 띠 부분이 잘 들어나지 않는다.

---

## 1. 연결 설정

| 항목 | 값 |
|---|---|
| 만드는 방법 | Vite + 바닐라 TypeScript(프레임워크 없음). 화면은 해시 경로(`#/`, `#/admin/...`)로 나눈다 |
| 개발 주소 | 수혜자 `http://localhost:5173/`, 관제 `http://localhost:5173/#/admin` |
| 시연 주소 | `npm run build` 결과 `dist/`의 `index.html`과 `assets/`를 백엔드 저장소 `app/web/`에 그대로 복사하면 백엔드가 같은 주소에서 준다(v5.3 V12): 수혜자 `http://127.0.0.1:8000/`, 관제 `http://127.0.0.1:8000/#/admin` |
| 백엔드 주소 | 환경변수 하나 `VITE_API_BASE_URL`. 개발: `http://127.0.0.1:8000`. 시연 빌드(`app/web`에 넣을 것): `/`(같은 주소). 코드에 주소를 박지 않는다 |
| CORS | 백엔드가 `http://localhost:5173`, `http://localhost:3000`을 항상 허용한다. 다른 주소는 백엔드 `FRONTEND_ORIGINS`에 넣는다 |
| 기관 화면 주소 | `/inst/display/{token}`, `/inst/manage/{token}` (로그인 없이 열리는 프론트 페이지) |
| API 문서 | 백엔드가 켜져 있으면 `{API}/docs` |

**두 가지 모드**
- **연결 모드**: `VITE_API_BASE_URL`이 있으면(값이 `/`인 경우 포함) 모든 데이터를 백엔드에서 받는다.
- **비연결 시연 모드**: 값이 없으면 샘플 데이터로 동작한다. 샘플 가구는 시드와 같은 A~D(김\*철·박\*순·이\*준·최\*호)로 맞춘다.
- **간편 로그인**(v5.3 V11): 연결 모드에서는 `GET /api/system/clock`의 `demo_auto_login`이 true일 때만, 비연결 시연 모드에서는 늘 보인다. 문구·계정은 §4.1.
- 시연 시각 라벨은 연결 모드에서는 `demo_mode`가 true일 때, 비연결 시연 모드에서는 늘 보인다.

---

## 2. 공통 규칙 (모든 화면)

### 2.1 요청·응답 형식
- 요청·응답은 JSON이다. 날짜는 `YYYY-MM-DD`, 시각은 ISO 8601에 `+09:00`이 붙는다. 화면에는 한국 시각 그대로 보여 준다. 브라우저 시간대로 바꾸지 않는다.
- 오류 본문은 항상 `{"detail": {"code": "...", "message": "...", "reason": "...", "failed_dates": [...], "existing": {...}}}` 모양이다. 해당하는 칸만 들어 있다.
  - 화면 문구는 **`code`로 고른다**(§7). `message`는 개발용이라 화면에 그대로 쓰지 않는다.
  - `/api/system/health`만 예외로 `{"status": "ok" | "unavailable"}`다.

### 2.2 로그인과 토큰
- 로그인: `POST /api/auth/login` `{login_id, password}` → `{access_token, token_type, role, user_id, household_id, display_name}`.
  - `role`이 `BENEFICIARY`면 수혜자 웹, `ADMIN`이면 관제 웹으로 보낸다. 수혜자 웹에서 ADMIN이 로그인하면 "담당자는 관제 웹에서 로그인하세요"를 띄우고 관제 로그인 화면 링크를 준다. 반대도 같다.
  - 토큰은 역할별로 따로 저장한다(예: `dd_token_app`, `dd_token_admin`). 같은 브라우저에서 두 웹을 동시에 열 수 있게 하기 위해서다.
- 모든 요청에 `Authorization: Bearer {access_token}`를 붙인다.
- 수혜자 토큰 연장: 웹을 열 때와, 열어 둔 상태면 24시간마다 `POST /api/app/auth/refresh`를 부르고 받은 토큰으로 바꾼다. 담당자 토큰은 연장하지 않는다(8시간).
- 로그아웃 버튼: 저장된 토큰만 지운다. 서버는 부르지 않는다.
- 401 처리(모든 요청 공통): 토큰을 지우고 로그인 화면으로 보낸다. `code`별 안내 문구:
  | code | 로그인 화면 안내 |
  |---|---|
  | `TOKEN_EXPIRED` | 로그인 기간이 끝났어요. 다시 로그인해 주세요 |
  | `TOKEN_REVOKED` | 담당자가 로그아웃시켰어요. 다시 로그인해 주세요 |
  | `UNAUTHORIZED` | (로그인 요청이면) 아이디 또는 비밀번호가 맞지 않아요 / (그 밖) 다시 로그인해 주세요 |
- 로그인 429 `TOO_MANY_ATTEMPTS`: "여러 번 틀려서 10분 동안 로그인할 수 없어요".
- 로그인 화면 고정 문구: "비밀번호를 잊으셨으면 담당 복지사에게 연락하세요". **회원가입·비밀번호 찾기 화면은 없다.**

### 2.3 Idempotency-Key (중복 처리 방지)
아래 4개 요청에는 헤더 `Idempotency-Key: {UUID}`를 **반드시** 붙인다. 없으면 422 `IDEMPOTENCY_KEY_REQUIRED`.
- `POST /api/app/meal-check` (단, `check_status`가 `SOS`일 때만)
- `POST /api/app/support-requests`
- `POST /api/admin/support-requests`
- `POST /api/admin/supports/urgent`

키 규칙(명세 §9.2, 반드시 이대로):
1. 버튼을 누르는 순간 `crypto.randomUUID()`로 키를 만든다. 보내는 동안 버튼을 잠근다.
2. 응답을 못 받았으면(네트워크 오류, 시간 초과) **같은 키**로 다시 보낸다.
3. 확정되지 않은 키가 남아 있으면, 버튼을 다시 눌러도 그 키로 보낸다.
4. 응답(성공이든 4xx든)을 받으면 그 키를 버린다. 다음 누름부터 새 키다.
5. 미확정 키는 계정·가구별로 `localStorage`에 둔다(새로고침 뒤에도 같은 키로 재전송).
- 응답의 `deduplicated: true`는 "이미 처리된 요청"이다. 성공과 같게 보여 준다.

### 2.4 실시간 알림 (SSE)
- 관제: `GET /api/sse/admin`, 수혜자: `GET /api/sse/app/{household_id}`.
- `EventSource`는 헤더를 못 넣으므로 **`fetch`로 열고 스트림을 직접 읽는다**(`Authorization` 헤더 포함). `event:` 줄과 `data:` 줄을 읽어 이벤트를 만든다. `:`로 시작하는 줄(heartbeat)은 무시한다.
- 이벤트 3종:
  | event | data | 받으면 |
  |---|---|---|
  | `EMERGENCY_SOS` | `{log_id, household_id, masked_name, dong_name}` | (관제) SOS 배너·알림 띄우고 관제 목록 다시 조회 |
  | `SOS_RESOLVED` | `{household_id, log_id}` | (둘 다) 관련 화면 다시 조회 |
  | `SCHEDULE_CHANGED` | `{household_id, support_request_id, schedule_ids, date_from, date_to, change}` | (둘 다) 열려 있는 일정·목록 다시 조회 |
- 이벤트 데이터로 화면을 직접 고치지 않는다. **항상 REST로 다시 조회한다.**
- 연결이 끊기면 3초 뒤 다시 연결하고, 다시 연결되면 화면 데이터를 REST로 다시 조회한다. 401이면 로그인 화면으로 보낸다.

### 2.5 시연 시각
- `GET /api/system/clock` → `{business_now, business_today, demo_mode, demo_auto_login}`. `demo_mode`가 true면 위쪽에 "시연 시각: 2026-12-21 09:30"과 "예약·출석은 시연용 가상 데이터"를 보여 준다.
- "오늘", "마감", "배식 시간" 판단은 **브라우저 시계가 아니라 이 값**을 쓴다. 30초마다 다시 읽는다.
- 관제의 시연 시각 버튼(09:30, 11:40, 13:40, 19:00, 다음 날, 직접 고르기): `PUT /api/admin/demo/clock` `{business_now: "2026-12-21T11:40:00+09:00"}`. 404면 버튼을 숨긴다(시연 모드가 아님).

### 2.6 공통 금지
- 백엔드가 판단하는 규칙(마감, 공휴일, 배송일, 정원, 요건, 위험도)을 프론트가 다시 계산해서 막지 않는다. 결과는 서버 응답으로 보여 준다(결정 3).
- 실명·전화·주소는 관제의 "연락처 보기"(프로필 API) 응답에서만 보인다. 저장하지 않는다(`localStorage` 금지). 창을 닫으면 지운다.
- 지도 검색 API를 자동으로 부르지 않는다(결정 11, §4.4).

---

## 3. 이번에 **빼는** 기능 (결정 4·5·6·7)
아래는 연결 모드와 비연결 시연 모드 **모두에서** 코드·메뉴·버튼째로 지운다.

| 화면 | 빼는 것 |
|---|---|
| 수혜자 공통 | [시연] 시연 초기화 버튼 |
| 수혜자 로그인 | 이전 [시연] 빠른 로그인(김\*철, 최\*숙, 박\*준, 이\*진) → §4.1 간편 로그인으로 바꾼다 |
| 관제 로그인 | 이전 [시연] 빠른 로그인(김복지 주무관) → §4.1 간편 로그인으로 바꾼다 |
| 수혜자 홈 | [시연] 바우처 최근 사용 내역 4건 |
| 수혜자 홈 "조금 부족해요" | 끼니 선택, 부족한 점 선택·직접 입력 단계 (버튼은 남기고 바로 `LOW` 전송, §4.2) |
| 수혜자 홈 "잘 먹었어요!" | 끼니 선택 단계 (버튼은 남기고 바로 `GOOD` 전송) |
| 수혜자 식사기록 메뉴 | 메뉴 전체(오늘 뭘 드셨나요, 이번 주 식사·영양 현황). 아래 메뉴는 홈·식사처·지원·내 설정 4개가 된다 |
| 수혜자 식사 신청 | 알레르기 주의 표시 |
| 수혜자 내 설정 | 알레르기, 못 먹는 음식, 씹기 편한 정도, 건강·조리 상황 |
| 관제 공통 | [시연] 시연 초기화 버튼 |
| 관제 위험 예측 | [시연] 한파 시뮬레이션, AI 미응답 상황 버튼 |
| 관제 위험 예측 | [시연] 수혜자 웹 입력 정보(알레르기·식사 기록·부족 피드백) 칸 전체 |
| 관제 조치 버튼 | [시연] 현장 방문 요청, [시연] 오탐 체크 |
| 관제 신청 관리 | [시연] 거절 "기타" 사유 직접 입력칸 |
| 관제 감사 로그 | [시연] 현장 방문 요청·오탐 체크 임시 표시 |

- 데이터 초기화는 사람이 백엔드에서 한다(`01_SETUP.md` §7: 시연 스키마 지우고 서버 재시작, 또는 시드 재실행). 화면에는 초기화 기능이 없다.
- 담당자가 꼭 알아야 하는 건강 정보는 가구 등록의 "건강 메모"(`medical_note`, 서버에 암호화 저장)에 담당자가 적는다.

---

## 4. 수혜자 웹 (화면별 연결)

아래 메뉴: **홈, 식사처, 지원, 내 설정**. 위쪽: 로고, 글씨 크게, (시연 모드면) 시연 시각.
"글씨 크게" 설정과 "화면 내용 소리로 듣기"는 프론트 기능 그대로 둔다(서버와 무관).

### 4.1 로그인
§2.2. 비밀번호 보기·글씨 크게는 그대로.
- **간편 로그인(시연용, v5.3 V11):** §1의 조건일 때만, 아이디·비밀번호 입력란 **아래**에 묶음으로 보인다. 입력란은 그대로 둔다.
  - 수혜자 로그인: "수혜자 A · 김\*철", "수혜자 B · 박\*순", "수혜자 C · 이\*준", "수혜자 D · 최\*호" → `user_a`~`user_d`
  - 관제 로그인: "복지 담당자로 시작" → `admin_junggu`
  - 누르면 일반 로그인과 똑같이 `POST /api/auth/login {login_id, password: "Demo1234"}`를 부른다. 다른 경로를 부르지 않는다. 비연결 시연 모드에서는 샘플 계정으로 들어간다.
  - 묶음 아래 작은 글씨: "발표·실습용 시연 계정입니다".
  - 비밀번호 `Demo1234`는 간편 로그인 코드 한 곳에만 둔다.

### 4.2 홈
**데이터:** `GET /api/app/home/{household_id}` (`household_id`는 로그인 응답 값). 다른 가구 번호면 403이다.
응답 칸: `household_id, voucher_balance, monthly_voucher_limit, sos_active, checked_today, dong_name, lat, lng, today: {date, slots}, next_support, week: {days, covered_total, shortage_total, denominator}, recommended_places`
- `dong_name`, `lat`, `lng`는 **거주 행정동의 기준 좌표**다(주민센터 위치, 실제 집 좌표 아님). 식사처 검색 기준 위치로 쓴다(§4.4).

**바우처 카드 (결정 9, 13)**
- 카드 이름은 항상 **"꿈나무카드"**(고정 문구).
- 카드를 보여 줄지: `GET /api/app/policies`에 `service_type == "MEAL_CARD"` 항목이 있으면(`ELIGIBLE` 또는 `UNKNOWN`) 보여 준다. 없으면 카드 대신 "받을 수 있는 지원 보기" 버튼(→ 지원 메뉴).
- 남은 금액 `voucher_balance`, 총 금액 `monthly_voucher_limit`, 사용한 금액 = `monthly_voucher_limit − voucher_balance`(음수면 0). 남은 비율 막대 = 남은 금액 / 총 금액.
- 경고: `voucher_balance < 10000`이면 "잔액이 얼마 남지 않았어요"(서버 `LOW_BALANCE`와 같은 기준). 20% 기준은 쓰지 않는다.

**오늘 식사는 챙기셨나요? (결정 7, 12)**
| 버튼 | 보내는 것 | 그 뒤 |
|---|---|---|
| 잘 먹었어요! | `POST /api/app/meal-check` `{household_id, check_status: "GOOD"}` (키 없음) | "기록했어요" 확인창 |
| 조금 부족해요 | 같은 경로 `check_status: "LOW"` (키 없음) | "기록했어요. 필요하면 지원을 신청해 보세요" + 식사 신청 버튼 |
| 식사 어려움 (빨간색) | 확인창 → 같은 경로 `check_status: "SOS"` + **Idempotency-Key** | 아래 SOS 상태 |
- 끼니를 묻지 않는다. 서버는 하루 단위로 저장한다.
- `checked_today`가 true면 버튼 위에 "오늘 식사 체크를 했어요"를 작게 보여 준다(버튼은 계속 누를 수 있다).
- **SOS 상태:** `sos_active`가 true면 세 버튼 대신 "담당 복지사님께 연락이 전달됐어요"와 "아직 도움이 필요하면 다시 알리기" 버튼을 보여 준다. 다시 알리기 = 새 키로 SOS를 한 번 더 보낸다. `SOS_RESOLVED` 이벤트나 홈 재조회에서 `sos_active`가 false가 되면 원래 버튼으로 돌아온다.

**오늘 식사 (결정 12)**
- `today.slots`(아침·점심·저녁 3칸)의 `slot_state`로만 표시한다. 식사 체크 결과("먹었어요", "조금 부족")는 칸에 넣지 않는다.
  | `slot_state` | `service_type` | 표시 |
  |---|---|---|
  | `COVERED_SERVICE` | `LUNCHBOX` | 도시락 (`is_urgent`면 "긴급 도시락") |
  | `COVERED_SERVICE` | `FREE_MEAL` | 급식소 (`status == "ATTENDED"`면 "출석 완료") |
  | `COVERED_SELF` | — | 직접 |
  | `PENDING` | `LUNCHBOX` | 승인 대기 |
  | `PLANNED` | `MEAL_CARD` | 카드 이용 계획 |
  | `GAP` | — | 잡혀 있지 않아요 |
- 칸의 `display_status`가 `ATTENDANCE_UNCONFIRMED`면 "출석 확인 안 됨"을 덧붙인다.
- 다음 지원: `next_support`(null이면 "예정된 지원이 없어요"). 날짜 `service_date`, 끼니 `meal_slot`, 종류 `service_type`, 상태 `display_status`, 도시락이면 배송일 `delivery_date`.
- 버튼: **무료급식소 출석하기**(§4.3), **식사 신청하기**(§4.5).
- **수혜자 화면에는 위험 지수·위험 단계를 보여 주지 않는다.** 홈 응답의 `week.days[]`에 위험 칸이 있어도 쓰지 않는다. 위험 지수는 담당자가 판단에 쓰는 값이다. 수혜자에게는 끼니가 확보됐는지만 보여 준다(`06_DESIGN.md` §5.2의 세 그릇).

### 4.3 무료급식소 출석하기
1. 급식소 선택: `GET /api/app/institutions?service_type=FREE_MEAL`. 오늘 `today.slots`에 같은 `institution_name`의 급식소 회차가 있으면 그 기관을 맨 위에 둔다.
2. 번호 입력: 4자리 숫자(`inputmode="numeric"`, `maxlength=4`). 4자리가 아니면 보내지 않는다.
3. `POST /api/app/attendance` `{institution_id, code}` (code는 문자열, 예: `"0427"`).
4. 결과
   | 응답 | 화면 |
   |---|---|
   | 200 `already: false` | "출석 완료" (`is_walkin`이면 "예약 없이 출석했어요") |
   | 200 `already: true` | "출석 완료" (같은 화면. 오류로 보지 않는다) |
   | 409 `SLOT_ALREADY_COVERED` | 출석 거절 화면(아래) |
   | 409 `INVALID_CODE` | "번호가 맞지 않아요. 급식소 화면의 번호를 다시 확인해 주세요" |
   | 409 `ATTENDANCE_WINDOW_CLOSED` | "지금은 배식 시간이 아니에요" |
   | 409 `NOT_OPERATING_DAY` | "오늘은 운영하지 않는 날이에요" |
   | 429 `TOO_MANY_ATTEMPTS` | "오늘은 번호를 더 입력할 수 없어요. 급식소 직원에게 말씀해 주세요" |
   | 422 `INVALID_CODE_FORMAT` | "숫자 4자리를 입력해 주세요" |
- **출석 거절 화면**(명세 §8.12): `detail.existing = {service_type, institution_name, meal_slot}`으로 문구를 채운다.
  > 오늘 {끼니}은 {서비스 이름}으로 등록되어 있어요. 식사는 기관 안내에 따라 주세요.
  > {서비스 이름}을 받지 못하셨다면 아래 버튼을 눌러 주세요. [{버튼}]
  - 서비스 이름: LUNCHBOX "도시락", FREE_MEAL "급식소 예약", MEAL_CARD "카드 이용". 버튼: 도시락이면 "도시락을 못 받았어요", 그 밖은 "식사를 못 받았어요".
  - 버튼 = SOS 전송(§4.2와 같음, 새 키).

### 4.4 식사처 (결정 11)
- **처음 화면:** 홈 응답의 `recommended_places`(최대 3곳)를 보여 준다. **지도 검색 API를 자동으로 부르지 않는다.** 검색 결과가 0건이면 서버가 "미충족 수요"로 기록하기 때문이다.
- **사용자가 종류를 고르거나 "찾기"를 누를 때만** `GET /api/app/places?lat&lng&radius=1000&category=…` 를 부른다.
  - 기준 위치: **홈 응답의 `lat`·`lng`(거주 행정동 기준 좌표)**를 쓴다(결정 20). 화면에 "{dong_name} 기준"이라고 보여 준다. 브라우저 위치나 지도에서 고른 위치로 바꾸지 않는다.
  - `dong_name` 파라미터는 보내지 않는다. 0건일 때 서버가 거주 동으로 미충족 수요를 기록한다.
  - 지도의 처음 중심도 같은 좌표로 둔다.
  - 종류: 전체(파라미터 없음), 무료급식소 `FREE_MEAL`, 아동급식카드 `MEAL_CARD`, 나눔가게 `SHARING_SHOP`.
  - "5km까지 넓혀서 찾기"는 사용자가 누를 때 `radius=5000`으로 한 번 더 부른다(자동 재시도 금지). 5000을 넘기지 않는다.
- 응답 `{places, unmet_need_logged, message}`. `places`가 비면 `message`를 그대로 보여 준다.
- 목록 칸: `category`, `place_name`, `today_menu`, `address`, `distance_m`, `operating_hours`, `phone`. 전화번호를 누르면 `tel:` 링크.
- `is_virtual`이 true면 "시연용" 배지를 달고 전화 버튼을 숨긴다(`phone`은 null이다).
- 카카오맵 키가 있으면 실제 지도, 없으면 간단 지도(지금 그대로).

### 4.5 지원
위쪽 버튼으로 **지원사업 / 식사 신청 / 내 신청** 세 화면을 바꾼다.

**지원사업**
- "내가 받을 수 있는 식사 지원": `GET /api/app/policies` → `[{policy_id, name, service_type, eligibility, unknown_requirements: [{code, label, how_to_confirm}], source_note}]` (이미 `ELIGIBLE`·`UNKNOWN`만 온다, `policy_id` 순서 그대로).
  - `ELIGIBLE` "받을 수 있어요", `UNKNOWN` "확인이 필요해요" + `unknown_requirements`마다 `label`과 `how_to_confirm`.
  - 출처 `source_note`를 작게. "식사 신청하기" 버튼.
- "지금 이용 가능"(그냥드림, 긴급복지지원, 서울시 푸드뱅크·마켓, 아동급식 지원)과 "곧 열려요"(농식품 바우처)는 서버와 무관한 고정 안내다. **전화번호와 출처가 정확한지 프론트 담당이 확인한다.**

**식사 신청** (한 화면에 질문 하나)
1. 어떤 식사: `GET /api/app/policies`에 있는 서비스만 보여 준다. 도시락 배달 `LUNCHBOX`, 무료급식소 `FREE_MEAL`, 아동급식카드 `MEAL_CARD`.
2. 어디에서: LUNCHBOX·FREE_MEAL은 `GET /api/app/institutions?service_type=…`에서 고른다. 항목의 `target_text`(대상), 운영 요일·배식 시간, `info`의 정보 상태를 보여 준다(§8.3). MEAL_CARD는 이 단계를 건너뛴다(`institution_id: null`). 가맹점(`place_id`)은 선택이다.
3. 하루 / 여러 날.
4. 날짜 (결정 3):
   - 하루: 오늘~오늘+6 중 하나. 여러 날: 시작일·종료일 모두 오늘~오늘+13, 요일 1개 이상(월=1 … 일=7).
   - **프론트가 막는 것은 오늘 이전 날짜와 위 범위 밖 날짜뿐이다.** 마감·공휴일·배송일·정원은 막지 않는다. 서버가 판단해서 날짜별 이유로 돌려준다.
5. 끼니: MEAL_CARD만 아침·점심·저녁에서 고른다. LUNCHBOX·FREE_MEAL은 기관의 `meal_slot`을 자동으로 쓴다.
6. 확인 후 신청: `POST /api/app/support-requests` + **Idempotency-Key**
   ```json
   {"service_type": "LUNCHBOX", "request_type": "RECURRING", "institution_id": 1, "place_id": null,
    "start_date": "2026-12-22", "end_date": "2026-12-28", "repeat_days": [1,2,3,4,5,6,7], "meal_slot": "LUNCH"}
   ```
   - 하루 신청이면 `request_type: "ONCE"`, `start_date == end_date`, `repeat_days: []`. 본문에 `household_id`를 넣지 않는다(넣으면 422).
- 결과
  | 응답 | 화면 |
  |---|---|
  | 200 | 서비스별 문구: LUNCHBOX "신청했어요. 담당자 승인을 기다려요", FREE_MEAL "예약이 확정됐어요", MEAL_CARD "이용 계획을 저장했어요". `schedules[]`의 날짜·상태 목록. `warnings[]`마다 §7.3 문구. FREE_MEAL이면 `institution.target_text`도 보여 준다 |
  | 409 `SCHEDULE_CONFLICT` | "신청하지 못했어요. 아래 날짜를 빼고 다시 신청해 주세요" + `failed_dates[]`를 날짜순으로 `{date} {끼니}: {§7.2 문구}`. **아무것도 저장되지 않았다**는 것을 분명히 쓴다 |
  | 409 `INELIGIBLE` | "이 지원의 대상이 아니에요. 담당 복지사에게 문의해 주세요" |
  | 422 `PAST_DATE` / `OUT_OF_RANGE` / `NO_MATCHING_DATES` / `INVALID_REPEAT_DAYS` | §7.1 문구 |
- 이전 질문으로 돌아가기는 그대로.

**내 신청**
- 7일 식사 계획표: `GET /api/app/schedule` (기본 오늘~+6) → `days[].slots[]`를 날짜×끼니 표로. 표시는 §4.2 표와 같다. 확보 끼니 수 = 날짜별 `covered` 합 / `denominator`(21).
- **신청 내역(N29):** `GET /api/app/schedules` (기본 오늘~+13, 14일) → `items[]`. 취소·거절된 것도 모두 나온다.
  - 칸: 날짜 `service_date`, 끼니 `meal_slot`, 종류 `service_type`, 기관 `institution_name`(카드면 `place_name`), 상태 `display_status`(§8.1 문구), 도시락이면 배송일 `delivery_date`.
  - 거절(`REJECTED`)은 "담당자가 승인하지 않았어요", 취소(`CANCELLED`)는 `cancelled_by_role`이 `ADMIN`이면 "담당자가 취소했어요", `BENEFICIARY`면 "내가 취소했어요".
  - **취소 버튼:** `can_cancel`이 true일 때만 보인다. `POST /api/app/schedules/{schedule_id}/cancel` → 성공하면 목록 재조회.
    - 409 `CANCEL_DEADLINE_PASSED` "취소 마감이 지났어요. 담당 복지사에게 연락해 주세요", `URGENT_CANCEL_NOT_ALLOWED` "긴급 도시락은 담당자만 취소할 수 있어요", `INVALID_STATE_TRANSITION` "이미 처리된 식사예요".
    - 200 `already: true`도 성공으로 본다.
  - `cancel_deadline`이 있으면 "{날짜 시각}까지 취소할 수 있어요".

### 4.6 내 설정 (결정 4)
| 항목 | 내용 |
|---|---|
| 내 정보 | 이름 = 로그인 응답 `display_name`(마스킹된 이름), 로그아웃 버튼 |
| 홈 화면에 추가하기 | 휴대폰 홈 화면에 추가하는 방법 안내(그대로) |
| 글씨 크게 | 그대로 |
- 알레르기·못 먹는 음식·씹기·건강 항목은 없다(§3).

---

## 5. 관제 웹 (화면별 연결)

왼쪽 메뉴 7개: 대시보드, 위험 예측·식사 지원, 신청 관리(남은 건수), 식사 확인 필요(남은 건수), 기관·링크, 처리 현황, 감사 로그.
메뉴 아래: **수혜자 웹 링크**(결정 17) = 수혜자 로그인 화면(`/`)을 새 탭으로 연다. 담당자 토큰으로는 수혜자 화면을 볼 수 없다(403). 그리고 로그아웃.

### 5.1 공통
- 로그인: §2.2. ADMIN만.
- 관제 목록 `GET /api/admin/households`를 기본 데이터로 쓴다(아래 칸 표). 화면 진입, SSE 이벤트, 처리 성공 뒤에 다시 조회한다.
- **긴급 SOS 배너:** 관제 목록에서 `sos_active == true`인 가구가 있으면 모든 메뉴 위쪽에 표시. "바로 조치" → 그 가구의 위험 예측 화면. `EMERGENCY_SOS` 이벤트가 오면 알림 소리·표시 후 목록 재조회.
- 메뉴 옆 건수: 신청 관리 = `GET /api/admin/support-requests?status=PENDING`의 개수, 식사 확인 필요 = `GET /api/admin/meal-checks`의 개수.
- 처리 결과 알림(토스트)은 그대로.

**관제 목록 행 칸 (v5.3)**
`household_id, masked_name, dong_name, household_type, baseline_risk, today_risk, risk_band, sos_active, active_sos_log_id, sos_category, needs_follow_up, attended_after_sos, today_not_eaten, meal_check_needed, repeated_no_show, has_contact_person, pending_request_count, uncovered_meals_7d, next_support_date, today_slots[3], week_days[7]`
- **`risk_score`, `risk_level`, `predicted_d_day`는 없다.** 쓰지 않는다(결정 2).
- 목록은 서버가 이미 정렬해서 준다: SOS 먼저 → `today_risk` 높은 순(null 맨 뒤) → 번호.

**위험도 표시 (결정 2, 21, 22)**
| `risk_band` | 이름 | 서버 기준(참고, 프론트는 계산하지 않는다) |
|---|---|---|
| `HIGH` | 긴급 | 성인 70 이상, 아동 80 이상 |
| `MEDIUM` | 주의 | 성인 35~69, 아동 40~79 |
| `LOW` | 낮음 | 성인 0~34, 아동 0~39 |
| `UNKNOWN` | 정보 부족 | AI 값 없음 |
- 표시 모양: 단계 이름 표(`06_DESIGN.md` §6.2)와 숫자 "위험 지수 {today_risk}". `today_risk`가 null이면 숫자 없이 "정보 부족"만.
- 프론트가 숫자로 단계를 다시 계산하지 않는다. `risk_band`를 그대로 쓴다. 기준이 성인·아동마다 다르므로 같은 숫자라도 단계가 다를 수 있다(성인 72는 긴급, 아동 72는 주의). 이것이 정상이다.

### 5.2 대시보드
**요약 숫자** (누르면 그 조건의 가구만 표에 남긴다. 모두 관제 목록에서 센다)
| 숫자 | 조건 |
|---|---|
| 전체 수혜자 | 행 수 |
| 긴급 도움 요청 | `sos_active` |
| 위험도 긴급 | `risk_band == "HIGH"` (이름은 "위험도 긴급". 숫자 기준을 붙이지 않는다) |
| 식사 확인 필요 | `meal_check_needed` |
| 승인 대기 | `pending_request_count > 0` |
| 예정된 지원 없음 | `next_support_date == null` |

**수혜자 현황 표** (20가구씩)
| 열 | 값 |
|---|---|
| 이름 | `masked_name` |
| 가구 유형 | `household_type`: ELDERLY_ALONE "홀몸 어르신", CHILD_RISK "아동", OTHER "기타" |
| 동 | `dong_name` |
| 위험도 | §5.1 표시 |
| 오늘 아침·점심·저녁 | `today_slots[]`의 `slot_state`(§4.2 표와 같은 문구, 담당자용은 짧게: 도시락·급식소·직접·대기·계획·없음) |
| 7일 식사 확보 | `week_days[]` 7칸. 칸 색: `shortage == 0` 확보 색, `pending > 0` 대기 색, `planned > 0` 계획 색, 그 밖 부족 색. 옆에 `uncovered_meals_7d`끼 부족 |
| 다음 지원 | `next_support_date` |
| 확인할 일 | 아래 상태 표시 중 해당하는 것 |
| 자세히 보기 | 위험 예측 화면으로 |

상태 표시(확인할 일, 위험 예측 화면에도 같은 문구)
| 칸 | 문구 |
|---|---|
| `sos_category == "URGENT_SUPPORT_NEEDED"` | 긴급 지원 필요 |
| `sos_category == "FOLLOW_UP_NEEDED"` | 후속 확인 필요 |
| `attended_after_sos` | SOS 뒤 출석 |
| `today_not_eaten` | 오늘 식사 못 함 |
| `meal_check_needed` | 식사 확인 필요 |
| `repeated_no_show` | 반복 미출석 |
| `has_contact_person == false` | 연락인 없음 |
| `pending_request_count > 0` | 승인 대기 {n}건 |

**찾기·정렬** (프론트에서): 이름(`masked_name`)·동 검색, 위험도 선택(긴급·주의·낮음·정보 부족 = `risk_band`), 정렬(위험도순 = 서버 순서 그대로, 이름순).

**가구 등록 (결정 15)** → `POST /api/admin/households`
| 화면 칸 | 보내는 필드 | 필수 | 비고 |
|---|---|---|---|
| 이름 | `full_name` | 예 | |
| 전화번호 | `phone` | 예 | |
| 주소 | `detail_address` | 예 | |
| 행정동 | `dong_name` | 예 | 중구 15개 동 선택 목록: 소공동, 회현동, 명동, 필동, 장충동, 광희동, 을지로동, 신당동, 다산동, 약수동, 청구동, 신당5동, 동화동, 황학동, 중림동 |
| 가구 유형 | `household_type` | 예 | ELDERLY_ALONE / CHILD_RISK / OTHER |
| 나이 | `age` | 예 | 0 이상 정수 |
| 가구원 수 | `household_size` | 예 | 1 이상 |
| 장애 정도 | `disability_severity` | 예 | 화면에서는 선택 항목처럼 보이되 **기본값 `NONE`**으로 보낸다. MILD 경증, SEVERE 중증 |
| 비상 연락인 | `has_contact_person` | 아니오 | 체크 안 하면 false |
| 거동 불편 | `has_mobility_issue` | 아니오 | 예 / 아니오 / **모름(null)** 세 가지 |
| 아동 결식 우려 | `has_child_meal_risk` | 아니오 | 예 / 아니오 / 모름(null) |
| 월 소득인정액 | `recognized_income` | 아니오 | 모르면 비움(null) |
| **소득 구간(새 칸)** | `income_band` | 아니오 | 1~5 또는 모름(null). 아동 위험도 계산에 쓰인다. 안내 문구 "세전 월평균 가구소득 구간" |
| 본인이 느끼는 건강 | `self_rated_health` | 아니오 | 1~5 또는 모름 |
| 급식카드 잔액 | `voucher_balance` | 아니오 | 모르면 비움(null). 0은 "0원 확인됨" |
| 월 한도 | `monthly_voucher_limit` | 아니오 | 비우면 서버 기본 150,000 |
| 건강 메모 | `medical_note` | 아니오 | 서버에 암호화 저장 |
- 아이디 입력칸은 **없다**(서버가 `dd123456` 형식으로 만든다). `login_id`를 보내면 422.
- 성공 응답 `{household_id, user_id, login_id, initial_password, masked_name, dong_name, lat, lng}` → 큰 글씨로 아이디·첫 비밀번호를 보여 주고 "이 화면을 닫으면 다시 볼 수 없어요. 대상자에게 직접 전달하세요"를 띄운다. 복사 버튼. 저장하지 않는다.
- 오류: 422 `INVALID_DONG` "중구 행정동을 골라 주세요", 409 `DONG_COORDINATES_MISSING` "이 동의 기준 위치가 없어요. 관리자에게 알려 주세요", 422 `VALIDATION_ERROR` "입력값을 확인해 주세요".

### 5.3 위험 예측·식사 지원 (가구 한 곳)
**가구 정보:** 관제 목록 행(§5.1) + 상태 표시.

**도움 요청 처리** (`sos_active`일 때만)
- 화면을 여는 순간의 `active_sos_log_id`를 **고정해서 기억한다**(SSE로 목록이 바뀌어도 바꾸지 않는다).
- 버튼 3개 → `POST /api/admin/households/{household_id}/sos/{log_id}/follow-up` `{outcome}`
  | 버튼 | outcome |
  |---|---|
  | 연락 안 됨 | `NO_CONTACT` |
  | 다른 기관에 연계 | `REFERRED` |
  | 해결됨 | `RESOLVED` |
- 응답 `{household_id, log_id, outcome, sos_active, needs_follow_up}`. 409 `SOS_NOT_LATEST_ACTIVE` "새 도움 요청이 들어왔어요. 화면을 새로 고쳐 주세요"(그리고 재조회), `OUTCOME_CONFLICT` "이미 해결로 처리된 요청이에요".

**향후 7일 위험도** (v5.3 V1, 결정 21: 그래프 없음)
- `GET /api/admin/households/{household_id}/schedule` (기본 7일, 오늘부터) → `days[]`.
- **그래프를 그리지 않는다.** 차트 라이브러리를 쓰지 않는다. 7일을 날짜 순서로 한 줄씩(좁은 화면) 또는 7칸 띠(넓은 화면)로 놓고, 날짜마다 아래를 보여 준다(모양은 `06_DESIGN.md` §6.3).
  | 칸 | 값 |
  |---|---|
  | 날짜 | `date` (예: "12월 22일 (화)") |
  | 위험 지수 | `projected_risk` 숫자. null이면 비운다 |
  | 단계 | `risk_band` 이름(긴급·주의·낮음·정보 부족) |
  | 끼니 | `slots[]` 점심·저녁의 확보 여부(그릇 표시). 아침은 작게 |
- 기본 위험 지수: 띠 위에 "기본 위험 지수 {첫 날 baseline_risk}" 숫자 하나. null이면 "기본 위험 지수 정보 부족". 날짜마다 반복하지 않는다.
- 날짜를 누르면 그날 `factors[]` 문구를 목록으로 펼친다. `factors`가 null이면 "판단 근거가 없어요".
- `projected_risk`가 null인 날은 단계 칸에 "정보 부족", 위험 지수 칸 대신 "확보 {covered}끼 / 부족 {shortage}끼".
- 대시보드의 `today_risk`·`risk_band`와 이 띠의 첫 날 값은 같다(같은 AI 계산).

**식사표와 지원**
- 7일 식사표: 위 일정 응답의 `slots`.
- **필요 끼니 바꾸기:** `GET /api/admin/households/{id}/meal-needs` → `{household_id, is_default, grid: {"1": {"BREAKFAST": "SELF", "LUNCH": "NEED", "DINNER": "NEED"}, …, "7": {…}}}`. 요일(1=월…7=일)×끼니마다 "지원 필요"(`NEED`)·"직접"(`SELF`). 저장은 `PUT` 같은 경로 `{grid}`(21칸 **전부** 보낸다).
- 받을 수 있는 지원: `GET /api/admin/households/{id}/policies` (`INELIGIBLE` 포함): `ELIGIBLE` 대상, `UNKNOWN` 확인 필요, `INELIGIBLE` 대상 아님.
- **앞으로의 지원 목록과 취소 (N30):** `GET /api/admin/households/{id}/schedules` (기본 14일, 취소·거절 포함). 각 행에 상태·기관·요청자(`requester_role`). 취소 버튼은 상태가 `PENDING`·`CONFIRMED`·`PLANNED`일 때만 → `POST /api/admin/schedules/{schedule_id}/cancel` `{reason_code}`(선택: `USER_REQUEST` 본인 요청, `NOT_AVAILABLE` 지원 불가, `OTHER` 기타). 담당자는 마감과 관계없이 취소할 수 있다. 긴급 도시락을 취소하면 "식사 확인 필요"에 올라간다고 안내한다.

**조치 버튼**
| 버튼 | 연결 |
|---|---|
| 긴급 도시락 보내기 | §5.3.1 |
| 식사 지원 신청 | `POST /api/admin/support-requests` + **Idempotency-Key**, 본문은 수혜자 신청(§4.5)과 같고 `household_id` 추가. 도시락도 바로 확정된다 |
| 연락처 보기 | `GET /api/admin/households/{id}/profile` → `{household_id, full_name, phone, detail_address, medical_note}`. 창에만 보여 주고 저장하지 않는다. "열람 기록이 감사 로그에 남아요" 안내 |
| 비밀번호 재설정 | 확인창 → `POST /api/admin/households/{id}/reset-password` → `{household_id, login_id, new_password, token_version}`. 새 비밀번호를 한 번만 크게 보여 준다. "로그인된 기기는 모두 로그아웃돼요" |
| 모든 기기 로그아웃 | 확인창 → `POST /api/admin/households/{id}/force-logout` → `{household_id, token_version}` |

#### 5.3.1 긴급 도시락 보내기
- 창을 여는 순간 그 가구의 `active_sos_log_id`를 **고정**한다(`reviewed_sos_log_id`). SOS가 없으면 null.
- 입력: 도시락 기관(`GET /api/admin/institutions?service_type=LUNCHBOX`), 사유(`SOS_RESPONSE` SOS 대응, `DELIVERY_FAILED` 배달 실패, `OTHER` 기타).
- 받을 수 있는 지원(N12)에서 LUNCHBOX가 `ELIGIBLE`이 아니면 "지원 요건 예외로 보냄" 체크를 보여 주고, 체크해야 보낼 수 있다.
- `POST /api/admin/supports/urgent` + **Idempotency-Key** `{household_id, institution_id, reviewed_sos_log_id, eligibility_exception, reason_code}`
- 응답 `{schedule, sos_released, household, deadline_info}`. `sos_released`면 "도움 요청이 해결 처리됐어요", 아니면(그 사이 새 SOS) "새 도움 요청이 있어 SOS는 유지돼요". `deadline_info == "UNKNOWN"`이면 "긴급 마감 정보 없음, 기관 확인 필요".
- 오류: 409 `URGENT_NOT_AVAILABLE` + `reason` `NOT_WORKING_DAY` "오늘은 근무일이 아니라 긴급 도시락을 보낼 수 없어요" / `AFTER_CUTOFF` "오늘 긴급 접수 시간이 지났어요", `ELIGIBILITY_EXCEPTION_REQUIRED` "요건 예외 체크와 사유가 필요해요", `SLOT_ALREADY_COVERED` "오늘 {끼니}에 이미 {existing.service_type}이 있어요".

### 5.4 신청 관리
- `GET /api/admin/support-requests?status=PENDING` → `[{support_request_id, household_id, masked_name, service_type, request_type, dates, first_due_date, created_at, requester_role, eligibility, warnings}]` (서버가 처리 기준일 순으로 정렬).
  - 열: 가구 `masked_name`, 신청 날짜 `dates`, 처리 기준일 `first_due_date`(도시락은 배송일), 접수 시각 `created_at`, 확인할 점(`warnings[]`의 `ELIGIBILITY_UNKNOWN`이면 "요건 확인 필요"). 근무시간 외 여부는 프론트가 계산하지 않는다.
- **승인:** `POST /api/admin/supports/approve` `{support_request_id}`. 409 `SCHEDULE_CONFLICT` → `failed_dates` 날짜별 이유(§7.2), `REQUEST_EXPIRED` "날짜가 모두 지나 승인할 수 없어요", `INELIGIBLE` "대상이 아니에요". 200 `already: true`는 "이미 승인됐어요".
- **거절 (결정 16):** `POST /api/admin/supports/reject` `{support_request_id, reason_code}`. 사유 선택지 4개만, 직접 입력 없음.
  | 화면 | reason_code |
  |---|---|
  | 지원 대상 아님 | `INELIGIBLE` |
  | 지원 불가 | `NOT_AVAILABLE` |
  | 중복 신청 | `DUPLICATE` |
  | 기타 | `OTHER` |
- 무료급식소·카드는 이 목록에 나오지 않는다(바로 확정·계획).

### 5.5 식사 확인 필요
- `GET /api/admin/meal-checks` → `[{schedule_id, household_id, masked_name, dong_name, reason, institution_name, meal_slot, meal_end, has_contact_person, sos_active, today_risk, risk_band, check_attempts}]` (서버 정렬 그대로).
  - 이유: `ATTENDANCE_MISSING` "급식소 출석 확인 안 됨", `URGENT_CANCELLED` "긴급 도시락 취소됨". 위험도는 §5.1 표시.
- 결과 남기기: `POST /api/admin/meal-checks/{schedule_id}/result` `{outcome}`: 식사함 `ATE`, 식사 못 함 `NOT_EATEN`, 연락 안 됨 `NO_CONTACT`.
  - 응답 `{schedule_id, status, check_outcome, check_attempts, in_list}`. `in_list`가 false면 목록에서 뺀다. `NO_CONTACT`는 목록에 남고 시도 횟수가 오른다.
  - 409 `INVALID_STATE_TRANSITION` "이미 다른 결과로 처리됐어요".
- "가구 열기" → 위험 예측 화면.

### 5.6 기관·링크
- `GET /api/admin/institutions` → 항목 `{institution_id, service_type, name, address, phone, target_text, meal_slot, meal_start, meal_end, operating_days, capacity_per_slot, is_virtual, data_ref_date, info, links: {display_issued, manage_issued}}`.
  - 운영 요일 `operating_days`(1=월…7=일), 배식 시간 `meal_start`~`meal_end`, 정원 `capacity_per_slot`(null이면 "정원 정보 없음"). 각 값 옆에 `info`의 정보 상태 배지(§8.3).
- 링크 만들기(무료급식소 행에만): `POST /api/admin/institutions/{id}/links` `{kind: "DISPLAY" | "MANAGE"}` → `{institution_id, kind, token, page_path}`.
  - 화면 주소 = 프론트 주소 + `page_path`. 복사·열어보기 버튼. "이 주소는 지금 한 번만 보여요. 다시 만들면 이전 주소는 열리지 않아요".
  - `links.display_issued`·`manage_issued`로 "발급됨" 표시(주소는 다시 보여 줄 수 없다).

**링크로 열리는 기관 화면 (로그인 없음, 개인정보 없음)**
| 화면 | 연결 |
|---|---|
| 출석 번호 화면 `/inst/display/{token}` | 30초마다 `GET /api/inst/display/{token}` → `{institution_name, business_date, is_operating_day, meal_slot, meal_start, meal_end, code, message, demo_notice}`. 큰 숫자로 `code`, 오늘 날짜, 배식 시간. 운영일이 아니면 `message`("오늘은 운영하지 않는 날입니다"). `demo_notice`면 "예약·출석은 시연용 가상 데이터". PC·태블릿·휴대폰 반응형 |
| 정원 입력 화면 `/inst/manage/{token}` | `GET /api/inst/manage/{token}` → `{institution_name, meal_slot, capacity_per_slot, capacity_info_status}`. 저장 `PUT /api/inst/manage/{token}/capacity` `{capacity_per_slot: 정수 ≥ 0}`, 제한 없애기 `{capacity_per_slot: null}` |
- 두 화면 모두 401 `INVALID_LINK`면 "링크가 만료됐거나 잘못됐어요. 담당자에게 새 링크를 받아 주세요".

### 5.7 처리 현황
- 요약: 관제 목록에서 센다. 전체 가구, 위험도 긴급(`risk_band == "HIGH"`), SOS, 승인 대기, 식사 확인 필요.
- 가구별 표: `today_risk`(§5.1 표시), `uncovered_meals_7d`, `next_support_date`, 상태 표시, 열기.
- **동네별 미충족 수요:** `GET /api/admin/regional-gaps` → `gaps[]` 칸 `{dong_name, household_count, active_sos_count, total_places, free_meal_count, low_sodium_count, child_card_count, unmet_need_count}` (평균 위험 점수·고위험 가구 수·공백 상태 칸은 **없다**). 서버 정렬 그대로.
- **최근 미충족 수요:** 같은 응답의 `recent_unmet_needs[]` `{unmet_id, dong_name, need_type, time_slot, search_filter, summary, created_at}`. `need_type`: `SEARCH_EMPTY` "식사처 검색 0건", `SOS_EMERGENCY` "긴급 도움 요청". `time_slot`: `DAYTIME` 낮, `NIGHT` 밤, `WEEKEND` 주말.

### 5.8 감사 로그 (v5.3)
- `GET /api/admin/audit-logs` → 최신 50건 `{audit_id, actor_user_id, actor_role, action_type, target_table, target_id, summary, created_at, actor_name, target_label}`.
- 열: 시각 `created_at`, 누가 `actor_name`(null이면 역할 이름), 무엇을 §8.5 문구, 대상 `target_label`(null이면 "-"), 세부 `summary`(코드 그대로).

---

## 6. 사용하는 API 전체 (이것 외에는 부르지 않는다)
| 화면 | 경로 |
|---|---|
| 공통 | `POST /api/auth/login`, `POST /api/app/auth/refresh`, `GET /api/system/clock`, `GET /api/system/health`, `GET /api/sse/admin`, `GET /api/sse/app/{household_id}` |
| 수혜자 | `GET /api/app/home/{household_id}`, `POST /api/app/meal-check`, `GET /api/app/institutions`, `POST /api/app/attendance`, `GET /api/app/places`, `GET /api/app/policies`, `POST /api/app/support-requests`, `GET /api/app/schedule`, `GET /api/app/schedules`(v5.3), `POST /api/app/schedules/{schedule_id}/cancel` |
| 관제 | `GET/POST /api/admin/households`, `GET /api/admin/households/{id}/schedule`, `GET /api/admin/households/{id}/schedules`(v5.3), `GET/PUT /api/admin/households/{id}/meal-needs`, `GET /api/admin/households/{id}/policies`, `GET /api/admin/households/{id}/profile`, `POST /api/admin/households/{id}/reset-password`, `POST /api/admin/households/{id}/force-logout`, `POST /api/admin/households/{id}/sos/{log_id}/follow-up`, `GET/POST /api/admin/support-requests`, `POST /api/admin/supports/approve`, `POST /api/admin/supports/reject`, `POST /api/admin/supports/urgent`, `POST /api/admin/schedules/{schedule_id}/cancel`, `GET /api/admin/meal-checks`, `POST /api/admin/meal-checks/{schedule_id}/result`, `GET /api/admin/institutions`, `POST /api/admin/institutions/{id}/links`, `GET /api/admin/regional-gaps`, `GET /api/admin/audit-logs`, `PUT /api/admin/demo/clock` |
| 기관 | `GET /api/inst/display/{token}`, `GET /api/inst/manage/{token}`, `PUT /api/inst/manage/{token}/capacity` |

---

## 7. 오류 코드 → 화면 문구

### 7.1 공통·입력 (화면별 문구가 §4·§5에 따로 있으면 그것을 쓴다)
| 상태 | code | 문구 |
|---|---|---|
| 401 | `UNAUTHORIZED` / `TOKEN_EXPIRED` / `TOKEN_REVOKED` | §2.2 |
| 401 | `INVALID_LINK` | 링크가 만료됐거나 잘못됐어요 |
| 403 | `FORBIDDEN` | 볼 수 없는 화면이에요 |
| 404 | `NOT_FOUND` | 찾을 수 없어요. 화면을 새로 고쳐 주세요 |
| 409 | `IDEMPOTENCY_KEY_REUSED` | 요청이 꼬였어요. 화면을 새로 고친 뒤 다시 해 주세요 (그리고 그 미확정 키를 버린다) |
| 409 | `INVALID_STATE_TRANSITION` | 이미 처리된 항목이에요 |
| 422 | `VALIDATION_ERROR` | 입력값을 확인해 주세요 |
| 422 | `PAST_DATE` | 지난 날짜는 신청할 수 없어요 |
| 422 | `OUT_OF_RANGE` | 신청할 수 있는 기간(하루 7일, 여러 날 14일)을 벗어났어요 |
| 422 | `NO_MATCHING_DATES` | 고른 기간에 고른 요일이 없어요 |
| 422 | `INVALID_REPEAT_DAYS` | 요일을 다시 골라 주세요 |
| 422 | `INVALID_RANGE` | 조회 기간은 14일까지예요 |
| 422 | `IDEMPOTENCY_KEY_REQUIRED` | (개발 오류. 화면에는 "다시 시도해 주세요") |
| 429 | `TOO_MANY_ATTEMPTS` | 시도 횟수를 넘었어요. 잠시 후 다시 해 주세요 |
| 503 | `DB_UNAVAILABLE` | 서버에 연결할 수 없어요. 잠시 후 다시 해 주세요 |
| 그 밖 / 네트워크 | — | 잠시 후 다시 해 주세요 (키가 있는 요청은 §2.3대로 같은 키로 재시도) |

### 7.2 `failed_dates[].reason` (명세 §10.0 그대로)
| reason | 문구 |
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

### 7.3 `warnings[].code`
| code | 문구 |
|---|---|
| `ELIGIBILITY_UNKNOWN` | 지원 요건 확인이 필요해요. 담당 복지사가 확인할 거예요 |
| `LOW_BALANCE` | 카드 잔액이 1만 원보다 적어요 |
| `AFTER_HOURS_QUEUED` | 근무시간이 끝나 다음 근무 시작 때 순서대로 확인해요 |

---

## 8. 값 → 화면 문구

### 8.1 회차 상태 (`display_status` 우선, 없으면 `status`)
| 값 | 문구 |
|---|---|
| `PENDING` | 승인 대기 |
| `EXPIRED` | 기간 지남 (승인되지 않음) |
| `CONFIRMED` | 확정 |
| `ATTENDED` | 출석 완료 |
| `ATTENDANCE_UNCONFIRMED` | 출석 확인 안 됨 |
| `PLANNED` | 이용 계획 |
| `NO_SHOW` | 미출석 확인됨 |
| `CANCELLED` | 취소됨 |
| `REJECTED` | 승인되지 않음 |
| `SUPERSEDED` | 다른 지원으로 바뀜 |

### 8.2 서비스·끼니
- `service_type`: `LUNCHBOX` 도시락 배달, `FREE_MEAL` 무료급식소, `MEAL_CARD` 아동급식카드(꿈나무카드)
- `meal_slot`: `BREAKFAST` 아침, `LUNCH` 점심, `DINNER` 저녁

### 8.3 정보 상태 (`info`, `deadline_info`, `capacity_info_status`)
| 값 | 배지 |
|---|---|
| `CONFIRMED` | (배지 없음) |
| `DEFAULT` | 기본값 |
| `UNKNOWN` | 이용 정보 없음 |

### 8.4 정책 판정 `eligibility`
`ELIGIBLE` 받을 수 있어요 / 대상, `UNKNOWN` 확인이 필요해요, `INELIGIBLE` 대상 아님(관제에만 나온다).

### 8.5 감사 `action_type`
| 값 | 문구 |
|---|---|
| `PROFILE_VIEW` | 연락처 열람 |
| `EMERGENCY_SOS` | 긴급 도움 요청 |
| `SOS_FOLLOW_UP` | 도움 요청 처리 |
| `SUPPORT_REQUEST_CREATED` | 식사 지원 신청 |
| `SUPPORT_APPROVED` | 신청 승인 |
| `SUPPORT_REJECTED` | 신청 거절 |
| `SCHEDULE_CANCELLED` | 지원 취소 |
| `URGENT_LUNCHBOX_CREATED` | 긴급 도시락 |
| `ATTENDANCE_RECORDED` | 급식소 출석 |
| `MEAL_CHECK_RESOLVED` | 식사 확인 결과 |
| `MEAL_CHECK_ATTEMPT` | 식사 확인 연락 시도 |
| `MEAL_NEED_CHANGED` | 필요 끼니 변경 |
| `INSTITUTION_LINK_ISSUED` | 기관 링크 발급 |
| `CAPACITY_CHANGED` | 정원 변경 |
| `FORCE_LOGOUT` | 모든 기기 로그아웃 |
| `DEMO_CLOCK_CHANGED` | 시연 시각 변경 |
| `HOUSEHOLD_REGISTERED` | 가구 등록 |
| `PASSWORD_RESET` | 비밀번호 재설정 |

---

## 9. 프론트 테스트 (이번 구현에 포함)
- 도구: 저장소에 이미 있는 테스트 도구를 쓴다. 없으면 Vite 프로젝트 기준 **Vitest + Testing Library**, API는 `fetch`를 가짜로 바꿔(mock) 테스트한다. 실제 백엔드 없이 돌아가야 한다.
- 아래 표의 모든 줄을 테스트로 쓰고 통과시킨다. 기대값을 바꿔서 통과시키지 않는다.

| # | 대상 | 확인 |
|---|---|---|
| F01 | API 함수 | 모든 요청에 `Authorization: Bearer`가 붙는다. 기본 주소는 `VITE_API_BASE_URL` |
| F02 | 401 처리 | `TOKEN_REVOKED` 응답 → 토큰이 지워지고 로그인 화면에 "담당자가 로그아웃시켰어요" |
| F03 | 역할 분기 | 로그인 응답 `role: "ADMIN"`이면 관제로, `BENEFICIARY`면 수혜자 홈으로 |
| F04 | 키 규칙 | 같은 신청 버튼: 첫 전송이 네트워크 오류면 두 번째 전송이 **같은** `Idempotency-Key` / 응답을 받은 뒤 누르면 **새** 키. 전송 중 버튼 잠김 |
| F05 | SOS 키 | `GOOD`·`LOW`는 키 헤더 없음, `SOS`는 키 헤더 있음 |
| F06 | 신청 실패 | 409 `SCHEDULE_CONFLICT` + `failed_dates` 2건 → 날짜순으로 §7.2 문구 2줄, "저장되지 않았어요" |
| F07 | 날짜 선택 | 하루 신청에서 어제·오늘+7은 고를 수 없고, 오늘~오늘+6은 고를 수 있다(마감 여부와 무관). "오늘"은 `/api/system/clock` 값 기준 |
| F08 | 식사처 | 화면을 열 때 `/api/app/places`를 **부르지 않고** 홈의 `recommended_places`를 보여 준다. 종류 버튼을 누르면 한 번 부르고, 그 요청의 `lat`·`lng`가 홈 응답의 `lat`·`lng`와 같으며 `dong_name` 파라미터가 없다 |
| F09 | 출석 | 200 `already: true` → "출석 완료" / 409 `SLOT_ALREADY_COVERED` → 거절 화면에 `existing` 값으로 채운 문구와 "도시락을 못 받았어요" 버튼, 누르면 키 있는 SOS 전송 |
| F10 | 오늘 식사 칸 | `slot_state`·`service_type` 조합 6가지가 §4.2 표 문구로 나온다. 식사 체크 결과는 칸에 나오지 않는다 |
| F11 | 바우처 | 잔액 9,999원이면 경고, 10,000원이면 경고 없음. 카드 정책이 없으면 카드 대신 안내 버튼. 카드 이름은 "꿈나무카드" |
| F12 | 내 신청 | N29 응답의 `REJECTED`·`CANCELLED`(담당자/본인) 문구가 다르게 나온다. `can_cancel` false면 취소 버튼 없음 |
| F13 | 관제 위험도 | `risk_band` 4값이 긴급·주의·낮음·정보 부족으로 나오고, 프론트가 숫자로 단계를 다시 계산하지 않는다(`today_risk: 85`, `risk_band: "LOW"`를 주면 "낮음"). `today_risk: null`이면 숫자 없이 "정보 부족" |
| F14 | 관제 표 | `today_slots` 3칸과 `week_days` 7칸이 표에 나온다. `risk_score` 칸을 읽는 코드가 없다(소스 검색으로 확인: `risk_score`, `risk_level`, `predicted_d_day` 0건) |
| F15 | 긴급 도시락 | 창을 연 뒤 SSE로 목록이 바뀌어 `active_sos_log_id`가 달라져도, 보내는 `reviewed_sos_log_id`는 창을 열 때 값 |
| F16 | 거절 사유 | 선택지가 정확히 4개이고 보내는 값이 `INELIGIBLE`·`NOT_AVAILABLE`·`DUPLICATE`·`OTHER`. 직접 입력칸 없음 |
| F17 | 가구 등록 | `login_id`를 보내지 않는다. 장애 정도를 안 고르면 `NONE`. 소득 구간 칸이 있다. 성공하면 아이디·첫 비밀번호가 보이고 저장소(`localStorage`)에 남지 않는다 |
| F18 | 감사 로그 | `actor_name`·`target_label`이 열에 나오고, `action_type`이 §8.5 문구로 바뀐다 |
| F19 | 뺀 기능 | 식사기록 메뉴, 알레르기 설정, 시연 초기화, 현장 방문·오탐 버튼, 한파 시뮬레이션이 화면에 없다 |
| F20 | SSE | 스트림에서 `SCHEDULE_CHANGED`를 받으면 열려 있는 목록을 REST로 다시 조회한다. heartbeat 줄은 무시한다 |
| F21 | 기관 화면 | 출석 번호 화면이 30초마다 다시 조회하고, 401이면 만료 안내 |
| F22 | 간편 로그인 | 연결 모드에서 `demo_auto_login: false`면 묶음이 없고, true면 수혜자 4개·관제 1개 버튼이 나온다. 누르면 `/api/auth/login`에 그 `login_id`와 `Demo1234`가 간다. 아이디·비밀번호 입력란은 늘 있다 |
| F23 | 7일 위험도 | 위험 예측 화면에 `<canvas>`·차트 라이브러리·`<svg>` 꺾은선이 없다. 7개 날짜마다 숫자와 단계 이름이 글자로 있다. `projected_risk: null`인 날은 "정보 부족"과 끼니 수 |
| F24 | 수혜자 위험도 숨김 | 수혜자 화면 어디에도 "위험"이라는 글자와 `risk_band`·`projected_risk` 값이 나오지 않는다(홈 응답에 값이 있어도) |
| F25 | 디자인 토큰 | `06_DESIGN.md` §11의 자동 확인을 모두 통과한다 |

## 10. 완료 기준
- [ ] §9 테스트 F01~F25 모두 통과
- [ ] §3의 뺀 기능이 코드·메뉴에 남아 있지 않다
- [ ] 소스 검색: `risk_score`, `risk_level`, `predicted_d_day` 0건
- [ ] 연결 모드에서 백엔드(시드 상태)로 아래를 직접 해 본다: 수혜자 A 로그인 → 홈 → 도시락 신청 → 관제 로그인 → 승인 → 수혜자 내 신청에 확정 / D SOS → 관제 배너 → 긴급 도시락 → 수혜자 홈 버튼 복귀 / 11:40 기관 화면 번호 → B 출석 / 13:40 식사 확인 필요 → 결과 입력
- [ ] 이 문서에 없는 API 경로·필드를 쓰지 않았다
- [ ] `06_DESIGN.md` §10 확인 목록을 화면마다 확인하고, 수혜자 홈·관제 대시보드·위험 예측·기관 번호 화면의 화면 사진(휴대폰 390px, PC 1440px)을 보고에 붙였다
