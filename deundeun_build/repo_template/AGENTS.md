# 든든한끼 코어 백엔드 — 작업 규칙 (AGENTS.md: Codex 등 AI 코딩 도구가 세션마다 읽는다)

> 같은 내용이 `CLAUDE.md`에도 있다(Claude Code용). 한쪽을 고치면 다른 쪽도 같이 고친다.

## 무엇을 하나
`deundeun_build/` 안의 명세대로 FastAPI 백엔드를 **한 단계씩** 만든다. 사용자가 "STEP N"이라고 하면 `deundeun_build/steps/STEPN_*.md` 하나만 한다(STEP 1~10).
- **테스트는 구현의 일부다.** 단계 문서의 테스트 표를 모두 `tests/`에 코드로 쓰고 **실제 PostgreSQL에서** 통과시켜야 그 단계가 끝난다. 테스트를 돌리지 않았으면 끝난 것이 아니다.
- 명세 = `deundeun_build/spec/DeundeunHankki_Core_Spec_v5.md` + `deundeun_build/spec/v5.3_변경.md`. 둘이 다르면 **v5.3_변경.md가 이긴다**. 단계 문서는 처음부터 v5.3의 최종 동작을 만든다.

## 단계를 시작할 때 읽는 순서 (이것만 읽는다)
1. `deundeun_build/03_CONVENTIONS.md` (구조·코드 작성 규칙·상수·패턴·해석 I-01~I-48)
2. `deundeun_build/04_TESTING.md` (시드 값, conftest, 테스트 쓰는 법)
3. 이번 단계 문서 `deundeun_build/steps/STEPN_*.md`
4. 단계 문서가 가리키는 `deundeun_build/spec/v5.3_변경.md`의 절
5. 단계 문서의 "읽을 명세 줄"만 명세에서 줄 범위로 읽는다. **명세 전체를 읽지 않는다.**
6. 이름 확인이 필요할 때만 `deundeun_build/db/01_schema.sql`, `02_logic_and_views.sql`에서 그 이름을 검색한다.

`deundeun_build/reference/`, `02_HANDOFF.md`, `05_FRONTEND.md`는 읽지 않는다. `ai/DeundeunHankki_Risk_Data.json`은 열어서 출력하지 않는다(코드에서 읽는다).

## 절대 규칙
1. 명세·v5.3에 없는 기능·테이블·컬럼·상태값·오류 코드·경로·SSE 이벤트·응답 필드·환경변수·파일을 만들지 않는다. 철자는 명세·v5.3·SQL 그대로.
2. 앱 코드는 DDL·SQL 파일을 실행하지 않는다. `create_all()` 금지. 시드는 `tests/conftest.py`만 테스트 DB에 넣는다. 예외는 `app/demo_bootstrap.py`(STEP 10, 시연 모드 한정) 하나.
3. 테스트는 `TEST_DATABASE_URL`(로컬 Docker)에서만. `DATABASE_URL`(Supabase)에 쓰지 않는다.
4. 비밀값(키, 비밀번호, 토큰 원문)을 코드·로그·응답·커밋에 남기지 않는다. 예외: N27·N28 응답의 비밀번호, 로그인·N15 응답의 토큰, 공개 시연 비밀번호 상수 `DEMO_PASSWORD`(STEP 10).
5. 모르는 값은 지어내지 않는다. `null`과 정보 상태를 준다.
6. 업무 시각은 `business_now()`/`business_today()`만. `datetime.now()` 금지(`app/core/clock.py` 안만 예외).
7. 복호화는 프로필 API에서만. 요청 처리 중 LLM 호출 금지.
8. 제외 범위(명세 §1.4: 재고·푸드팩·사진 분석·방학·SMS·회원가입 등)는 만들지 않는다.
9. Uvicorn 워커 1개.

## 일하는 방식
- 시작 전에 테스트 DB 연결을 확인한다(`03_CONVENTIONS.md` §1.2). 안 되면 코드를 쓰지 않고 "테스트 실행 불가"로 보고하고 멈춘다.
- 파일·모듈·함수 이름은 `03_CONVENTIONS.md` §1과 단계 문서 그대로. 옮기거나 나누지 않는다.
- 코드 작성 규칙(`03_CONVENTIONS.md` §1.1): 한 줄 한 문장, `;` 금지, 업무 숫자는 `settings.py` 상수, SQL 문자열 치환 금지.
- 앞 단계 코드는 고치지 않고 재사용한다. 단계 문서가 "STEP N에서 채움"이라고 적은 칸만 채운다. 그 밖에 꼭 고쳐야 하면 이유를 보고에 적는다.
- 테스트가 실패하면 **그 테스트 하나만** 돌리며 고친다(`pytest -q -k T17`). 전체는 단계 끝에 한 번.
- 같은 테스트를 3번 고쳐도 실패하면 멈추고, 실패 내용과 추정 원인을 보고한다. 테스트 기대값을 바꿔서 통과시키지 않는다.
- 명세와 SQL이 다르면 SQL 이름을 따른다. 필요한 칸이 SQL에 없으면 그 기능만 "DB 대기"로 보고한다.
- 해석이 필요한데 `03_CONVENTIONS.md` §9에 없으면 추측하지 말고 "질문"으로 보고한다.
- 전체 코드를 다시 출력하지 않는다. 추가 문서·예제 앱·ORM 모델을 만들지 않는다.

## 단계 보고 형식 (이 다섯 칸만)
- 실행한 명령
- 통과한 테스트(`pytest -q` 마지막 줄 그대로) / 검증하지 못한 항목
- 측정 결과(있으면), 완료 기준 grep 결과
- 명세·SQL·프론트와의 차이, 질문
- "DB 대기" 항목
