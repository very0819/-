# 01. 환경 준비 (코드 작성 전에 한 번)

순서대로 한다. 끝나면 아래 상태가 된다.
- 실제 시연 DB(Supabase)에 DB v5가 들어 있다.
- 로컬 테스트 DB가 따로 있다.
- `.env`가 채워져 있다.
- 새 저장소에 이 묶음과 템플릿(`AGENTS.md`, `CLAUDE.md`, `pytest.ini`, `requirements.txt`, `.gitignore`), AI 데이터(`DeundeunHankki_Risk_Data.json`)가 들어 있다(4.5).

## 1. 준비물
| 항목 | 버전·조건 | 이유 |
|---|---|---|
| Python | **3.11 이상** | AI 모듈이 `asyncio.timeout`(3.11+)을 쓴다 |
| Docker | 아무 최신판 | 로컬 테스트 DB(PostgreSQL 16) |
| psql | PostgreSQL 클라이언트 16 | SQL 파일을 사람이 직접 실행한다 |
| Supabase 프로젝트 | 무료 플랜 가능 | 시연 DB |
| Git | | `.env`와 채운 시드 복사본은 올리지 않는다 |

## 2. 비밀값 만들기 (각각 다른 값)
```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"   # JWT_SECRET_KEY
python -c "import secrets; print(secrets.token_urlsafe(32))"   # ATTENDANCE_CODE_SECRET
python -c "import secrets; print(secrets.token_urlsafe(32))"   # DB_ENC_KEY (= 시드 _seed.enc_key)
```
- 수동 시드 방식(§3)으로 시연할 때만 시연 계정 공통 비밀번호(`_seed.demo_pw`)를 하나 정한다. 자동 준비 방식(§7)은 공개 시연 비밀번호 `Demo1234`를 쓰므로 정하지 않는다.
- 이 값들은 비밀번호 관리자에만 적는다. 채팅, 커밋, 코드에 남기지 않는다.

## 3. 실제 시연 DB (Supabase) — 수동 시드 방식
자동 준비 방식(§7, `run-local.ps1`)만 쓸 거면 1~3만 하고 4~6은 건너뛴다. 자동 준비는 같은 DB 안에 `deundeun_demo_v52` 스키마를 따로 만든다.
1. Supabase 프로젝트를 만든다. 리전은 서울(ap-northeast-2)을 권장한다.
2. 대시보드 → Connect → **Session pooler** 문자열(포트 5432)을 복사한다. Transaction pooler(6543)는 쓰지 않는다.
3. pgcrypto가 `extensions` 스키마에 있는지 확인한다. Supabase는 기본으로 그곳에 있다.
   ```sql
   select extname, extnamespace::regnamespace from pg_extension where extname='pgcrypto';  -- extensions 이어야 함
   ```
4. **시드 복사본을 만든다.** 원본 `db/03_seed_demo.sql`은 고치지 않는다.
   - 저장소 밖 폴더(예: `~/deundeun_private/`)에 복사한다.
   - 맨 위 `_seed`의 `'__SET_DB_ENC_KEY__'`를 2단계의 DB_ENC_KEY로 바꾼다.
   - `'__SET_DEMO_PASSWORD__'`를 시연 비밀번호로 바꾼다.
   - `demo_date`는 **`2026-12-21` 그대로 둔다.**
5. 순서대로 실행한다. 사람이 직접 실행하고, 앱은 실행하지 않는다.
   ```bash
   export PGURL="postgresql://postgres.[REF]:[PW]@[POOLER-HOST]:5432/postgres?sslmode=require"
   psql "$PGURL" -v ON_ERROR_STOP=1 -f db/01_schema.sql
   psql "$PGURL" -v ON_ERROR_STOP=1 -f db/02_logic_and_views.sql
   psql "$PGURL" -v ON_ERROR_STOP=1 -f ~/deundeun_private/03_seed_demo.sql
   ```
   이미 이전 판 DB가 있으면 `05_patch_v4.sql → 02 → 03` 순서로 실행한다.
6. 검증한다(선택). `db/04_verify_tests.sql`도 저장소 밖에 복사하고, 맨 위 `_verify`의 키·비밀번호를 3과 같은 값으로 채워서 실행한다. 기대값은 파일 안 주석에 있다. 핵심 확인 항목은 다음과 같다.
   - 검증 11: `total_dongs=15, coords_filled=15`
   - 검증 12: `virtual_rows=5, virtual_with_phone=0, virtual_name_mismatch=0`
   - 페르소나 판정
     - A: 도시락·급식소 ELIGIBLE
     - B: 도시락 INELIGIBLE, 급식소 ELIGIBLE
     - C: 카드 UNKNOWN
     - D: 도시락 UNKNOWN
   - 위험도 입력 뷰: A·B·D는 `ADULT`, C는 `CHILD`

## 4. 로컬 테스트 DB (Docker)
```bash
docker run -d --name dd-test -e POSTGRES_PASSWORD=test -p 55432:5432 postgres:16
docker exec -i dd-test psql -U postgres -c "create database dd_test"
docker exec -i dd-test psql -U postgres -d dd_test -c "create schema extensions; create extension pgcrypto schema extensions;"
psql "postgresql://postgres:test@localhost:55432/dd_test" -v ON_ERROR_STOP=1 -f db/01_schema.sql
psql "postgresql://postgres:test@localhost:55432/dd_test" -v ON_ERROR_STOP=1 -f db/02_logic_and_views.sql
```
- 테스트용 시드 복사본 `tests/sql/03_seed_test.sql`은 **사람이 만들지 않는다.** pytest가 시작할 때 `tests/conftest.py`가 `db/03_seed_demo.sql`을 복사하고, 키·비밀번호 자리에 실행마다 새로 만든 테스트 전용 값을 넣어 만든다(`04_TESTING.md` §4). 이 파일은 `.gitignore`에 들어 있다.
- 그 복사본을 **테스트 DB에만**, 테스트마다 다시 실행해서 초기화한다(명세 §16 "테스트 DB 준비").
- 로컬 DB는 SSL이 없다. 테스트 엔진만 `sslmode=disable`이다. 운영 엔진은 `require`다.
- Docker를 다시 켤 때: `docker start dd-test`. 스키마를 처음부터 다시 넣고 싶으면 `docker rm -f dd-test` 후 이 절을 다시 한다.

## 4.5 새 저장소 만들기
```bash
mkdir deundeun-core && cd deundeun-core && git init
cp -r /경로/deundeun_build ./deundeun_build            # 이 묶음 전체(읽기 전용으로 쓴다)
cp deundeun_build/repo_template/AGENTS.md .            # Codex 등
cp deundeun_build/repo_template/CLAUDE.md .            # Claude Code
cp deundeun_build/repo_template/pytest.ini .
cp deundeun_build/repo_template/requirements.txt .
cp deundeun_build/repo_template/gitignore.txt .gitignore
cp deundeun_build/.env.example .env.example
cp deundeun_build/ai/DeundeunHankki_Risk_Data.json .   # AI 계수(저장소 루트, STEP 7). 고치지 않는다
git add -A && git commit -m "init: 구현 묶음과 템플릿"
```
- Windows에서는 `cp` 대신 탐색기로 복사해도 된다. 파일 이름만 위와 같게 한다(`.gitignore`는 점으로 시작).
- `AGENTS.md`(Codex 등)와 `CLAUDE.md`(Claude Code)는 도구가 이 폴더에서 열릴 때마다 자동으로 읽는다. 내용이 같다. 고치지 않는다.

## 5. `.env`
`.env.example`을 `.env`로 복사해서 채운다.
- `DATABASE_URL`: 3-2의 Session pooler 문자열. 앞부분만 `postgresql+psycopg2://`로 바꾼다. 비밀번호의 특수문자는 URL 인코딩한다.
- `TEST_DATABASE_URL=postgresql+psycopg2://postgres:test@localhost:55432/dd_test`
- `JWT_SECRET_KEY`, `ATTENDANCE_CODE_SECRET`, `DB_ENC_KEY`: 2단계 값. `DB_ENC_KEY`는 시드의 `enc_key`와 같아야 한다.
- `DEMO_MODE=true`, `DEMO_NOW=2026-12-21T09:30:00+09:00`
- `DEMO_AUTO_SEED=false`로 둔다. 자동 준비는 `run-local.ps1`이 실행할 때만 켠다(§7).
- `DATABASE_REQUIRE_SSL=true`(Supabase). SSL이 없는 로컬 PostgreSQL로 시연할 때만 `false`.
- `URGENT_LUNCHBOX_CUTOFF`는 비워 둔다. 확정 10번에 따라 막지 않고 "이용 정보 없음"으로 둔다.
- 테스트는 `.env`의 `JWT_SECRET_KEY`·`DB_ENC_KEY`·`ATTENDANCE_CODE_SECRET`을 쓰지 않는다. 실행마다 테스트 전용 값을 새로 만든다(`04_TESTING.md` §3). 그래서 `.env`에는 `TEST_DATABASE_URL`만 맞게 있으면 된다.

## 6. 패키지와 실행
`requirements.txt`는 `repo_template/requirements.txt`를 복사한 것이다(4.5). 내용:
```
fastapi
uvicorn[standard]
sqlalchemy>=2.0
psycopg2-binary
pydantic>=2
python-dotenv
pyjwt>=2.8
httpx
tzdata
pytest
```
- `tzdata`: Windows에는 시간대 자료가 없어서 `ZoneInfo("Asia/Seoul")`이 실패한다. 이 패키지가 채운다.
- 동시성 테스트의 `@pytest.mark.anyio`는 FastAPI와 함께 설치되는 `anyio`의 pytest 플러그인을 쓴다. 따로 설치하지 않는다.
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
pytest -q                                              # TEST_DATABASE_URL 검사 후 실행
```
- AI 모듈 단독 테스트(STEP 7 뒤): 저장소 루트에서 `python -S -m unittest -v tests.test_risk_model`. DB 없이 돈다.
- 배포는 계속 켜져 있는 서버(Render, Railway, Fly.io 등)에 한다. 서버리스에는 올리지 않는다. 시연을 노트북 로컬에서 해도 된다.
- Nginx를 쓰면 SSE 경로에 `proxy_buffering off`를 걸고, 읽기 타임아웃을 15초보다 길게 둔다.

## 7. 시연 준비·재시연 (명세 §14.5, v5.3 V11)
**초기화 버튼·초기화 API는 없다**(결정 6). 방식은 두 가지다. 발표·실습은 A를 쓴다.

### A. 자동 준비 + 간편 로그인 (권장, `run-local.ps1`)
1. `.env`에 `DATABASE_URL`(Supabase 또는 로컬 PostgreSQL), 비밀값 3개, `DEMO_NOW=2026-12-21T09:30:00+09:00`이 있는지 확인한다. pgcrypto가 `extensions` 스키마에 있어야 한다(§3-3. 확장이 아예 없으면 서버가 `extensions`에 만든다).
2. 실행
   - Windows: `powershell -ExecutionPolicy Bypass -File .\run-local.ps1`
   - macOS·Linux: `DEMO_MODE=true DEMO_AUTO_SEED=true python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log --no-proxy-headers`
3. 처음 실행하면 로그에 `시연 DB deundeun_demo_v52: 생성`, 다음부터는 `재사용`이 나온다. 준비가 실패하면 서버가 뜨지 않고 이유가 로그에 나온다(기존 데이터는 바뀌지 않는다). DB 사용자에게 `CREATE SCHEMA` 권한이 있어야 한다.
4. 확인: 다른 창에서 `python scripts/verify_demo_login.py` → 5개 계정 모두 "통과".
5. 계정: `admin_junggu`, `user_a`~`user_d`, 비밀번호 `Demo1234`. 로그인 화면의 간편 로그인 버튼도 같은 계정이다. 이 서버는 이 PC(127.0.0.1)에서만 열린다.
6. 장면 사이의 시각은 `PUT /api/admin/demo/clock`(N26)으로 옮긴다: 09:30 → 11:40 → 13:40 → 19:00. 서버를 다시 켜면 09:30으로 돌아가지만 데이터는 그대로다.
7. **처음 상태로 돌리기:** 서버를 끄고, Supabase SQL 편집기나 psql에서 `DROP SCHEMA deundeun_demo_v52 CASCADE;`를 실행한 뒤 2부터 다시 한다. 기본 스키마(`public`)는 건드리지 않는다.

### B. 수동 시드 (이전 방식)
1. 시드 복사본(§3-4)을 다시 실행해서 초기화한다. 시드는 같은 `user_id`로 계정을 다시 만들어서, 열린 화면은 다시 로그인하지 않아도 된다.
2. 서버를 `DEMO_MODE=true`, `DEMO_AUTO_SEED=false`, `DEMO_NOW=2026-12-21T09:30:00+09:00`로 다시 시작한다. 간편 로그인 버튼은 나오지 않는다.
3. 장면 사이의 시각은 N26으로 옮긴다.
4. 리허설이 끝나면 1~2를 다시 한다.
