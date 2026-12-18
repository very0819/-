-- =====================================================================
-- 05_patch_v4.sql
-- 이미 v3 이하 01_schema.sql로 만든 DB를 v4 구조로 맞춘다. 여러 번 실행해도 무해하다.
--   1) 감사 action 2개 추가(HOUSEHOLD_REGISTERED, PASSWORD_RESET)
--   2) admin_dongs 테이블 보장 + 동 기준 좌표 칸 3개 추가
--   3) households 실측 확인 플래그 2개 추가(household_size_verified, voucher_balance_verified)
-- 새로 만드는 DB는 v4 01_schema.sql에 이미 들어 있으므로 실행하지 않아도 된다(실행해도 무해).
-- TRUNCATE·데이터 변경 없음.
-- =====================================================================
ALTER TABLE audit_logs DROP CONSTRAINT IF EXISTS audit_logs_action_type_check;
ALTER TABLE audit_logs ADD CONSTRAINT audit_logs_action_type_check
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
        'HOUSEHOLD_REGISTERED',
        'PASSWORD_RESET'
    ));

CREATE TABLE IF NOT EXISTS admin_dongs (
    adm_dong_code_8  VARCHAR(8) PRIMARY KEY,
    sido_name        VARCHAR(20) NOT NULL,
    sigungu_name     VARCHAR(20) NOT NULL,
    adm_dong_name    VARCHAR(30) NOT NULL UNIQUE
);
ALTER TABLE admin_dongs ADD COLUMN IF NOT EXISTS center_lat   DOUBLE PRECISION;
ALTER TABLE admin_dongs ADD COLUMN IF NOT EXISTS center_lng   DOUBLE PRECISION;
ALTER TABLE admin_dongs ADD COLUMN IF NOT EXISTS coord_source VARCHAR(100);

-- 3) 통합 위험지수 모델 실측 확인 플래그 보장 (기본값 FALSE: 기존 행의 미확인 기본값 보호)
ALTER TABLE households
    ADD COLUMN IF NOT EXISTS household_size_verified  BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS voucher_balance_verified BOOLEAN NOT NULL DEFAULT FALSE;

-- [코어 패치] 시연용 가상 식사처 표시 (명세 §18의 19번)
ALTER TABLE meal_places ADD COLUMN IF NOT EXISTS is_virtual BOOLEAN NOT NULL DEFAULT FALSE;
