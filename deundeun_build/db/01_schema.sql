-- =====================================================================
-- 01_schema.sql  (v4 + 통합 위험모델 확인 플래그 반영: admin_dongs 이동 + *_verified 2열)
-- 든든한끼 v3 통합 DB 스키마 (예찬 코어 명세 + 구 06/07 통합)
-- 대상: PostgreSQL / Supabase
-- =====================================================================

-- 0. 민감정보 암호화 및 비밀번호 해싱용 확장
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. 사용자 계정 및 권한 테이블 (RBAC + 강제 로그아웃용 token_version)
CREATE TABLE IF NOT EXISTS users (
    user_id        BIGSERIAL PRIMARY KEY,
    login_id       VARCHAR(50) NOT NULL UNIQUE,
    password_hash  TEXT NOT NULL,
    role           VARCHAR(20) NOT NULL CHECK (role IN ('ADMIN', 'BENEFICIARY')),
    display_name   VARCHAR(50) NOT NULL,
    department     VARCHAR(100),
    token_version  INTEGER NOT NULL DEFAULT 1 CHECK (token_version >= 1),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2. 2026년 기준중위소득 월 소득인정액 기준표 (구 06 통합, 단위: 원/월)
CREATE TABLE IF NOT EXISTS policy_income_thresholds (
    apply_year      INTEGER NOT NULL,
    household_size  INTEGER NOT NULL CHECK (household_size >= 1),
    median_50       INTEGER NOT NULL, -- 기준중위소득 50% (어르신 급식·도시락)
    median_60       INTEGER NOT NULL, -- 기준중위소득 60% (서울시 아동급식)
    PRIMARY KEY (apply_year, household_size)
);

-- 3. 취약계층 가구 프로필 테이블 (8판 + 구 06 정책판단 + 구 07 연호 위험모델 입력)
CREATE TABLE IF NOT EXISTS households (
    household_id          BIGSERIAL PRIMARY KEY,
    user_id               BIGINT UNIQUE REFERENCES users(user_id) ON DELETE SET NULL,
    masked_name           VARCHAR(30) NOT NULL,
    full_name_enc         BYTEA NOT NULL,
    phone_enc             BYTEA NOT NULL,
    detail_address_enc    BYTEA NOT NULL,
    medical_note_enc      BYTEA,
    dong_name             VARCHAR(50) NOT NULL,
    lat                   DOUBLE PRECISION NOT NULL,
    lng                   DOUBLE PRECISION NOT NULL,
    household_type        VARCHAR(30) NOT NULL CHECK (household_type IN ('ELDERLY_ALONE', 'CHILD_RISK', 'OTHER')),
    age                   INTEGER NOT NULL CHECK (age >= 0),
    household_size           INTEGER NOT NULL DEFAULT 1 CHECK (household_size >= 1),
    household_size_verified  BOOLEAN NOT NULL DEFAULT FALSE,                   -- 연호 모델: 가구원 수 실측 확인 여부 (FALSE면 기본값으로 간주)
    recognized_income        INTEGER CHECK (recognized_income >= 0),           -- 행복e음 월 소득인정액 (NULL=미확인)
    has_mobility_issue    BOOLEAN,                                          -- 거동 불편 여부 (NULL=미확인)
    disability_severity   VARCHAR(20) NOT NULL DEFAULT 'NONE'
        CHECK (disability_severity IN ('NONE', 'MILD', 'SEVERE')),          -- 장애 정도 (NONE/MILD/SEVERE)
    has_child_meal_risk   BOOLEAN,                                          -- 아동 결식 우려 확인 여부 (NULL=미확인)
    has_contact_person    BOOLEAN NOT NULL DEFAULT FALSE,                   -- 비상 연락인 유무 (식사 확인 우선순위)
    income_band           SMALLINT CHECK (income_band BETWEEN 1 AND 5),     -- 연호 모델: 세전 월평균 가구소득 구간 1~5
    self_rated_health     SMALLINT CHECK (self_rated_health BETWEEN 1 AND 5), -- 연호 모델: 주관적 건강 1~5
    voucher_balance          INTEGER NOT NULL DEFAULT 0 CHECK (voucher_balance >= 0),
    voucher_balance_verified BOOLEAN NOT NULL DEFAULT FALSE,                   -- 연호 모델: 카드 잔액 실측 확인 여부 (FALSE면 기본값으로 간주)
    monthly_voucher_limit    INTEGER NOT NULL DEFAULT 150000 CHECK (monthly_voucher_limit >= 0),
    deficient_nutrients   JSONB NOT NULL DEFAULT '[]'::jsonb,               -- 연호 사진 분석 부족 영양소
    risk_score            INTEGER NOT NULL DEFAULT 0 CHECK (risk_score BETWEEN 0 AND 100),
    risk_level            VARCHAR(20) NOT NULL DEFAULT 'SAFE'
        CHECK (risk_level IN ('SAFE', 'CAUTION', 'WARNING', 'CRITICAL')),
    predicted_d_day       INTEGER,
    sos_active            BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 기존 DB에 01_schema.sql을 재실행할 때도 확인 플래그 2열 자동 보장
ALTER TABLE households
    ADD COLUMN IF NOT EXISTS household_size_verified  BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS voucher_balance_verified BOOLEAN NOT NULL DEFAULT FALSE;

-- 4. 서비스 제공 기관 테이블 (LUNCHBOX, FREE_MEAL 전용 · 서울특별시)
CREATE TABLE IF NOT EXISTS institutions (
    institution_id           BIGSERIAL PRIMARY KEY,
    service_type             VARCHAR(20) NOT NULL CHECK (service_type IN ('LUNCHBOX', 'FREE_MEAL')),
    name                     VARCHAR(120) NOT NULL,
    address                  VARCHAR(250) NOT NULL,
    dong_name                VARCHAR(50) NOT NULL,
    lat                      DOUBLE PRECISION NOT NULL,
    lng                      DOUBLE PRECISION NOT NULL,
    phone                    VARCHAR(30),
    target_text              TEXT,                                          -- 공공데이터 급식대상 원문
    operating_days           SMALLINT[],                                    -- ISO 요일 배열 (월=1..일=7, NULL=DEFAULT 월~금)
    meal_slot                VARCHAR(20) NOT NULL DEFAULT 'LUNCH'
        CHECK (meal_slot IN ('BREAKFAST', 'LUNCH', 'DINNER')),
    meal_start               TIME,                                          -- 배식 시작 (NULL=DEFAULT)
    meal_end                 TIME,                                          -- 배식 종료 (NULL=DEFAULT)
    capacity_per_slot        INTEGER CHECK (capacity_per_slot >= 0),        -- 하루 정원 (NULL=제한없음/UNKNOWN)
    apply_deadline_override  TIME,                                          -- 논의 9 자리 (기본 NULL)
    cancel_deadline_override TIME,                                          -- 논의 9 자리 (기본 NULL)
    urgent_cutoff_override   TIME,                                          -- 논의 10 자리 (기본 NULL)
    data_source              VARCHAR(30) NOT NULL DEFAULT 'PUBLIC_FREE_MEAL'
        CHECK (data_source IN ('PUBLIC_FREE_MEAL', 'SEOUL_RULE', 'VIRTUAL')),
    data_ref_date            DATE,
    is_virtual               BOOLEAN NOT NULL DEFAULT FALSE,
    is_active                BOOLEAN NOT NULL DEFAULT TRUE,
    created_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 5. 지도 반경 검색용 식사처 테이블 (무료급식소, 아동급식카드 가맹점, 동행식당/나눔가게)
CREATE TABLE IF NOT EXISTS meal_places (
    place_id         BIGSERIAL PRIMARY KEY,
    institution_id   BIGINT REFERENCES institutions(institution_id) ON DELETE SET NULL,
    place_name       VARCHAR(120) NOT NULL,
    category         VARCHAR(30) NOT NULL CHECK (category IN ('FREE_MEAL', 'MEAL_CARD', 'SHARING_SHOP')),
    address          VARCHAR(250) NOT NULL,
    dong_name        VARCHAR(50) NOT NULL,
    lat              DOUBLE PRECISION NOT NULL,
    lng              DOUBLE PRECISION NOT NULL,
    phone            VARCHAR(30),
    operating_hours  VARCHAR(120),
    today_menu       VARCHAR(200),
    is_low_sodium    BOOLEAN NOT NULL DEFAULT FALSE,
    is_child_card_ok BOOLEAN NOT NULL DEFAULT FALSE,
    tags             JSONB NOT NULL DEFAULT '[]'::jsonb,
    is_active        BOOLEAN NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- [코어 패치] 시연용 가상 식사처 표시 (명세 §18의 19번). TRUE면 화면에 "시연용" 배지, 전화번호는 NULL
ALTER TABLE meal_places ADD COLUMN IF NOT EXISTS is_virtual BOOLEAN NOT NULL DEFAULT FALSE;

-- 6. 공휴일 및 시연용 가상 휴무일 테이블
CREATE TABLE IF NOT EXISTS holidays (
    holiday_date  DATE PRIMARY KEY,
    name          VARCHAR(100) NOT NULL,
    is_virtual    BOOLEAN NOT NULL DEFAULT FALSE
);

-- 7. 정책 마스터 및 미확인 요건 안내 테이블 (N11, N12)
CREATE TABLE IF NOT EXISTS policies (
    policy_id     BIGSERIAL PRIMARY KEY,
    service_type  VARCHAR(20) NOT NULL UNIQUE CHECK (service_type IN ('LUNCHBOX', 'FREE_MEAL', 'MEAL_CARD')),
    name          VARCHAR(120) NOT NULL,
    source_note   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS policy_requirements (
    requirement_code  VARCHAR(50) PRIMARY KEY,
    policy_id         BIGINT NOT NULL REFERENCES policies(policy_id) ON DELETE CASCADE,
    label             VARCHAR(120) NOT NULL,
    how_to_confirm    TEXT NOT NULL
);

-- 8. 가구별 필요 끼니 주간표 테이블 (N22, N23 · 행 없으면 BREAKFAST=SELF, LUNCH/DINNER=NEED)
CREATE TABLE IF NOT EXISTS household_meal_needs (
    household_id  BIGINT NOT NULL REFERENCES households(household_id) ON DELETE CASCADE,
    weekday       SMALLINT NOT NULL CHECK (weekday BETWEEN 1 AND 7),
    meal_slot     VARCHAR(20) NOT NULL CHECK (meal_slot IN ('BREAKFAST', 'LUNCH', 'DINNER')),
    need          VARCHAR(10) NOT NULL CHECK (need IN ('NEED', 'SELF')),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (household_id, weekday, meal_slot)
);

-- 9. 식사지원 신청 원본 테이블 (단건·정기 공통, Idempotency-Key 포함)
CREATE TABLE IF NOT EXISTS support_requests (
    support_request_id    BIGSERIAL PRIMARY KEY,
    household_id          BIGINT NOT NULL REFERENCES households(household_id) ON DELETE CASCADE,
    requested_by          BIGINT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    requester_role        VARCHAR(20) NOT NULL CHECK (requester_role IN ('ADMIN', 'BENEFICIARY')),
    service_type          VARCHAR(20) NOT NULL CHECK (service_type IN ('LUNCHBOX', 'FREE_MEAL', 'MEAL_CARD')),
    request_type          VARCHAR(20) NOT NULL CHECK (request_type IN ('ONCE', 'RECURRING')),
    institution_id        BIGINT REFERENCES institutions(institution_id) ON DELETE SET NULL,
    place_id              BIGINT REFERENCES meal_places(place_id) ON DELETE SET NULL,
    start_date            DATE NOT NULL,
    end_date              DATE NOT NULL,
    repeat_days           SMALLINT[] NOT NULL DEFAULT '{}'::SMALLINT[],
    meal_slot             VARCHAR(20) NOT NULL CHECK (meal_slot IN ('BREAKFAST', 'LUNCH', 'DINNER')),
    is_urgent             BOOLEAN NOT NULL DEFAULT FALSE,
    eligibility_exception BOOLEAN NOT NULL DEFAULT FALSE,
    reason_code           VARCHAR(30),
    client_request_id     UUID NOT NULL,
    request_hash          VARCHAR(64) NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_support_requests_date_range CHECK (start_date <= end_date),
    CONSTRAINT uq_support_requests_idempotency UNIQUE (requested_by, client_request_id)
);

-- 10. 날짜·끼니별 지원 회차 원장 (코어 일정 + 연호 7일 공백 계산 단일 원장)
--     참고: 현장 방문(is_walkin=TRUE)은 신청 원본 없이 생성되므로 support_request_id NULL 허용
CREATE TABLE IF NOT EXISTS support_schedules (
    schedule_id         BIGSERIAL PRIMARY KEY,
    support_request_id  BIGINT REFERENCES support_requests(support_request_id) ON DELETE CASCADE,
    household_id        BIGINT NOT NULL REFERENCES households(household_id) ON DELETE CASCADE,
    service_type        VARCHAR(20) NOT NULL CHECK (service_type IN ('LUNCHBOX', 'FREE_MEAL', 'MEAL_CARD')),
    institution_id      BIGINT REFERENCES institutions(institution_id) ON DELETE SET NULL,
    place_id            BIGINT REFERENCES meal_places(place_id) ON DELETE SET NULL,
    service_date        DATE NOT NULL,
    meal_slot           VARCHAR(20) NOT NULL CHECK (meal_slot IN ('BREAKFAST', 'LUNCH', 'DINNER')),
    status              VARCHAR(20) NOT NULL
        CHECK (status IN ('PENDING', 'CONFIRMED', 'ATTENDED', 'PLANNED', 'NO_SHOW', 'CANCELLED', 'REJECTED', 'SUPERSEDED')),
    is_urgent           BOOLEAN NOT NULL DEFAULT FALSE,
    is_walkin           BOOLEAN NOT NULL DEFAULT FALSE,
    confirmed_by        BIGINT REFERENCES users(user_id) ON DELETE SET NULL,
    confirmed_at        TIMESTAMPTZ,
    cancelled_by        BIGINT REFERENCES users(user_id) ON DELETE SET NULL,
    cancelled_at        TIMESTAMPTZ,
    cancel_reason_code  VARCHAR(30),
    attended_at         TIMESTAMPTZ,
    check_outcome       VARCHAR(20) CHECK (check_outcome IN ('ATE', 'NOT_EATEN', 'NO_CONTACT')),
    check_attempts      INTEGER NOT NULL DEFAULT 0 CHECK (check_attempts >= 0),
    check_resolved_at   TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 11. 기관 링크 토큰 테이블 (DISPLAY / MANAGE, SHA-256 해시만 저장)
CREATE TABLE IF NOT EXISTS institution_links (
    link_id         BIGSERIAL PRIMARY KEY,
    institution_id  BIGINT NOT NULL REFERENCES institutions(institution_id) ON DELETE CASCADE,
    kind            VARCHAR(20) NOT NULL CHECK (kind IN ('DISPLAY', 'MANAGE')),
    token_hash      VARCHAR(64) NOT NULL UNIQUE,
    created_by      BIGINT REFERENCES users(user_id) ON DELETE SET NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    revoked_at      TIMESTAMPTZ
);

-- 12. 수혜자 식사 체크 / 긴급 SOS / 식사 사진 분석 기록 (SOS 멱등 키 request_id 포함)
CREATE TABLE IF NOT EXISTS meal_logs (
    log_id              BIGSERIAL PRIMARY KEY,
    household_id        BIGINT NOT NULL REFERENCES households(household_id) ON DELETE CASCADE,
    log_type            VARCHAR(20) NOT NULL CHECK (log_type IN ('CHECK', 'PHOTO')),
    check_status        VARCHAR(20) CHECK (check_status IN ('GOOD', 'LOW', 'SOS')),
    request_id          UUID,
    image_url           TEXT,
    detected_menu       VARCHAR(200),
    estimated_kcal      INTEGER,
    nutrition_analysis  JSONB NOT NULL DEFAULT '{}'::jsonb,
    deficient_tags      JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_meal_logs_household_request UNIQUE (household_id, request_id)
);

-- 13. 보안 감사 로그 테이블 (명세 §12 action 전체 + 기관 링크 행위자 허용)
CREATE TABLE IF NOT EXISTS audit_logs (
    audit_id       BIGSERIAL PRIMARY KEY,
    actor_user_id  BIGINT REFERENCES users(user_id) ON DELETE SET NULL,
    actor_role     VARCHAR(30) NOT NULL
        CHECK (actor_role IN ('ADMIN', 'BENEFICIARY', 'INSTITUTION_LINK', 'SYSTEM')),
    action_type    VARCHAR(50) NOT NULL
        CHECK (action_type IN (
            'PROFILE_VIEW',
            'EMERGENCY_SOS',
            'SOS_FOLLOW_UP',
            'SUPPORT_REQUEST_CREATED',
            'SUPPORT_APPROVED',
            'SUPPORT_REJECTED',
            'SCHEDULE_CANCELLED',
            'URGENT_LUNCHBOX_CREATED',
            'ATTENDANCE_RECORDED',
            'MEAL_CHECK_RESOLVED',
            'MEAL_CHECK_ATTEMPT',
            'MEAL_NEED_CHANGED',
            'INSTITUTION_LINK_ISSUED',
            'CAPACITY_CHANGED',
            'FORCE_LOGOUT',
            'DEMO_CLOCK_CHANGED',
            'HOUSEHOLD_REGISTERED',   -- v4: 담당자 가구 등록(N27)
            'PASSWORD_RESET'          -- v4: 비밀번호 재설정(N28)
        )),
    target_table   VARCHAR(50),
    target_id      BIGINT,
    summary        TEXT NOT NULL DEFAULT '',
    client_ip      VARCHAR(45) DEFAULT '127.0.0.1',
    created_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 14. 비식별 행정동 단위 미충족 수요 테이블 (검색 0건 + SOS 트리거 집계)
CREATE TABLE IF NOT EXISTS unmet_need_logs (
    unmet_id       BIGSERIAL PRIMARY KEY,
    dong_name      VARCHAR(50) NOT NULL,
    need_type      VARCHAR(30) NOT NULL CHECK (need_type IN ('SEARCH_EMPTY', 'SOS_EMERGENCY')),
    time_slot      VARCHAR(20) NOT NULL DEFAULT 'DAYTIME' CHECK (time_slot IN ('DAYTIME', 'NIGHT', 'WEEKEND')),
    search_filter  JSONB NOT NULL DEFAULT '{}'::jsonb,
    summary        TEXT NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 15. 연호 위험 모델용 끼니 기준 시각 설정 테이블 (구 07 통합 · 점심 12시 / 저녁 18시)
CREATE TABLE IF NOT EXISTS meal_slot_configs (
    meal_slot     VARCHAR(20) PRIMARY KEY CHECK (meal_slot IN ('LUNCH', 'DINNER')),
    cutoff_time   TIME NOT NULL,
    display_name  VARCHAR(30) NOT NULL,
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 16. 서울 중구 공식 행정동 검증 테이블 (v4: 03_seed_demo.sql에서 옮김 · 명세 §1.2, §10.1의 10번)
CREATE TABLE IF NOT EXISTS admin_dongs (
    adm_dong_code_8  VARCHAR(8) PRIMARY KEY,
    sido_name        VARCHAR(20) NOT NULL,
    sigungu_name     VARCHAR(20) NOT NULL,
    adm_dong_name    VARCHAR(30) NOT NULL UNIQUE,
    center_lat       DOUBLE PRECISION,      -- v4: 동 기준 좌표(주민센터). 가구 좌표로 쓴다(명세 §1.2)
    center_lng       DOUBLE PRECISION,
    coord_source     VARCHAR(100)           -- 좌표 출처(예: 국토교통부 지오코더, 소공동주민센터 주소)
);
