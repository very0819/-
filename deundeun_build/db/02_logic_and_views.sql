-- =====================================================================
-- 02_logic_and_views.sql  (v4 + 통합 위험모델 뷰 반영: 정책 판정 최신화 + 성인 3변수/아동 입력 뷰)
-- 인덱스, 부분 유니크 제약, 거리/반경 함수, SOS 트리거 2종, 통합 뷰 4종
-- (신규 신청/회차/링크 테이블에는 감사 트리거를 두지 않아 앱과 중복 기록 방지)
-- =====================================================================

-- 1. 조회 성능 인덱스 및 핵심 부분 유니크 인덱스
CREATE INDEX IF NOT EXISTS idx_meal_places_lat_lng
    ON meal_places (lat, lng);

CREATE INDEX IF NOT EXISTS idx_meal_places_category_active
    ON meal_places (category, is_active);

CREATE INDEX IF NOT EXISTS idx_institutions_service_active
    ON institutions (service_type, is_active);

CREATE INDEX IF NOT EXISTS idx_households_risk_sos
    ON households (sos_active DESC, risk_score DESC, household_id ASC);

CREATE INDEX IF NOT EXISTS idx_support_schedules_hh_date
    ON support_schedules (household_id, service_date, meal_slot, status);

CREATE INDEX IF NOT EXISTS idx_support_schedules_inst_date
    ON support_schedules (institution_id, service_date, meal_slot, status);

CREATE INDEX IF NOT EXISTS idx_support_schedules_request
    ON support_schedules (support_request_id);

CREATE INDEX IF NOT EXISTS idx_meal_logs_household_created
    ON meal_logs (household_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_audit_logs_created
    ON audit_logs (created_at DESC);

CREATE INDEX IF NOT EXISTS idx_unmet_need_logs_dong_created
    ON unmet_need_logs (dong_name, created_at DESC);

-- [핵심] 같은 가구·날짜·끼니에 점유 상태(CONFIRMED, ATTENDED)는 최대 1건만 허용
CREATE UNIQUE INDEX IF NOT EXISTS uq_support_schedules_occupied_slot
    ON support_schedules (household_id, service_date, meal_slot)
    WHERE status IN ('CONFIRMED', 'ATTENDED');

-- [핵심] 같은 기관·종류(DISPLAY/MANAGE)의 활성 링크는 최대 1개만 허용
CREATE UNIQUE INDEX IF NOT EXISTS uq_institution_links_active
    ON institution_links (institution_id, kind)
    WHERE revoked_at IS NULL;

-- 2. 위치 기반 거리 계산 및 반경 검색 함수 (m 단위, 8판 12열 시그니처 유지)
CREATE OR REPLACE FUNCTION fn_distance_meters(
    lat1 DOUBLE PRECISION,
    lng1 DOUBLE PRECISION,
    lat2 DOUBLE PRECISION,
    lng2 DOUBLE PRECISION
)
RETURNS INTEGER
LANGUAGE sql
IMMUTABLE
AS '
    SELECT ROUND(
        (
            6371000.0::DOUBLE PRECISION * 2.0::DOUBLE PRECISION * ASIN(
                LEAST(
                    1.0::DOUBLE PRECISION,
                    SQRT(
                        POWER(SIN(RADIANS(lat2 - lat1) / 2.0::DOUBLE PRECISION), 2.0::DOUBLE PRECISION) +
                        COS(RADIANS(lat1)) * COS(RADIANS(lat2)) *
                        POWER(SIN(RADIANS(lng2 - lng1) / 2.0::DOUBLE PRECISION), 2.0::DOUBLE PRECISION)
                    )
                )
            )
        )::NUMERIC
    )::INTEGER;
';

CREATE OR REPLACE FUNCTION fn_nearby_meal_places(
    user_lat DOUBLE PRECISION,
    user_lng DOUBLE PRECISION,
    radius_m INTEGER DEFAULT 1000,
    filter_category VARCHAR DEFAULT NULL
)
RETURNS TABLE (
    place_id BIGINT,
    place_name VARCHAR,
    category VARCHAR,
    address VARCHAR,
    dong_name VARCHAR,
    lat DOUBLE PRECISION,
    lng DOUBLE PRECISION,
    operating_hours VARCHAR,
    today_menu VARCHAR,
    is_low_sodium BOOLEAN,
    is_child_card_ok BOOLEAN,
    distance_m INTEGER
)
LANGUAGE sql
STABLE
AS '
    SELECT
        mp.place_id,
        mp.place_name,
        mp.category,
        mp.address,
        mp.dong_name,
        mp.lat,
        mp.lng,
        mp.operating_hours,
        mp.today_menu,
        mp.is_low_sodium,
        mp.is_child_card_ok,
        fn_distance_meters(user_lat, user_lng, mp.lat, mp.lng) AS distance_m
    FROM meal_places mp
    WHERE mp.is_active = TRUE
      AND (filter_category IS NULL OR mp.category = filter_category)
      AND mp.lat BETWEEN user_lat - (radius_m::DOUBLE PRECISION / 111000.0::DOUBLE PRECISION)
                     AND user_lat + (radius_m::DOUBLE PRECISION / 111000.0::DOUBLE PRECISION)
      AND mp.lng BETWEEN user_lng - (radius_m::DOUBLE PRECISION / (111000.0::DOUBLE PRECISION * GREATEST(COS(RADIANS(user_lat)), 0.01::DOUBLE PRECISION)))
                     AND user_lng + (radius_m::DOUBLE PRECISION / (111000.0::DOUBLE PRECISION * GREATEST(COS(RADIANS(user_lat)), 0.01::DOUBLE PRECISION)))
      AND fn_distance_meters(user_lat, user_lng, mp.lat, mp.lng) <= radius_m
    ORDER BY distance_m ASC;
';

-- 3. SOS 접수 시 households.sos_active 활성화 + 보안 감사 로그 기록 트리거
CREATE OR REPLACE FUNCTION fn_handle_meal_sos_audit()
RETURNS TRIGGER
LANGUAGE plpgsql
AS '
DECLARE
    v_user_id BIGINT;
BEGIN
    IF NEW.log_type = ''CHECK'' AND NEW.check_status = ''SOS'' THEN
        UPDATE households
        SET sos_active = TRUE,
            updated_at = CURRENT_TIMESTAMP
        WHERE household_id = NEW.household_id
        RETURNING user_id INTO v_user_id;

        INSERT INTO audit_logs (
            actor_user_id, actor_role, action_type, target_table, target_id, summary
        ) VALUES (
            v_user_id,
            ''BENEFICIARY'',
            ''EMERGENCY_SOS'',
            ''meal_logs'',
            NEW.log_id,
            ''SOS''
        );
    END IF;
    RETURN NEW;
END;
';

DROP TRIGGER IF EXISTS trg_audit_meal_sos ON meal_logs;
CREATE TRIGGER trg_audit_meal_sos
    AFTER INSERT ON meal_logs
    FOR EACH ROW
    EXECUTE FUNCTION fn_handle_meal_sos_audit();

-- 4. SOS 접수 시 비식별 행정동 미충족 수요 자동 집계 트리거
--    앱이 넣은 NEW.created_at(업무 시각) 기준으로 KST 시간대 판정
CREATE OR REPLACE FUNCTION fn_log_unmet_need_on_sos()
RETURNS TRIGGER
LANGUAGE plpgsql
AS '
DECLARE
    v_dong_name VARCHAR(50);
    v_kst_ts    TIMESTAMP;
BEGIN
    IF NEW.log_type = ''CHECK'' AND NEW.check_status = ''SOS'' THEN
        SELECT dong_name INTO v_dong_name
        FROM households
        WHERE household_id = NEW.household_id;

        v_kst_ts := COALESCE(NEW.created_at, CURRENT_TIMESTAMP) AT TIME ZONE ''Asia/Seoul'';

        INSERT INTO unmet_need_logs (
            dong_name, need_type, time_slot, search_filter, summary
        ) VALUES (
            COALESCE(v_dong_name, ''중구''),
            ''SOS_EMERGENCY'',
            CASE
                WHEN EXTRACT(ISODOW FROM v_kst_ts) IN (6, 7) THEN ''WEEKEND''
                WHEN EXTRACT(HOUR FROM v_kst_ts) >= 18 OR EXTRACT(HOUR FROM v_kst_ts) < 8 THEN ''NIGHT''
                ELSE ''DAYTIME''
            END,
            ''{"source": "SOS_BUTTON"}''::jsonb,
            COALESCE(v_dong_name, ''중구'') || '' 지역 긴급 식사 공백(SOS) 접수''
        );
    END IF;
    RETURN NEW;
END;
';

DROP TRIGGER IF EXISTS trg_unmet_need_on_sos ON meal_logs;
CREATE TRIGGER trg_unmet_need_on_sos
    AFTER INSERT ON meal_logs
    FOR EACH ROW
    EXECUTE FUNCTION fn_log_unmet_need_on_sos();

-- 5. [뷰 1] 행정동별 수요·공급 불균형 요약 뷰 (GET /api/admin/regional-gaps)
CREATE OR REPLACE VIEW v_dong_food_gap AS
WITH all_dongs AS (
    SELECT dong_name FROM households
    UNION
    SELECT dong_name FROM meal_places WHERE is_active = TRUE
    UNION
    SELECT dong_name FROM unmet_need_logs
),
hh_stats AS (
    SELECT
        dong_name,
        COUNT(*) AS household_count,
        COUNT(*) FILTER (WHERE risk_level IN ('WARNING', 'CRITICAL') OR sos_active = TRUE) AS high_risk_count,
        COALESCE(ROUND(AVG(risk_score), 1), 0) AS avg_risk_score,
        COUNT(*) FILTER (WHERE sos_active = TRUE) AS active_sos_count
    FROM households
    GROUP BY dong_name
),
place_stats AS (
    SELECT
        dong_name,
        COUNT(*) AS total_places,
        COUNT(*) FILTER (WHERE category = 'FREE_MEAL') AS free_meal_count,
        COUNT(*) FILTER (WHERE is_low_sodium = TRUE) AS low_sodium_count,
        COUNT(*) FILTER (WHERE is_child_card_ok = TRUE) AS child_card_count
    FROM meal_places
    WHERE is_active = TRUE
    GROUP BY dong_name
),
unmet_stats AS (
    SELECT
        dong_name,
        COUNT(*) AS unmet_need_count
    FROM unmet_need_logs
    GROUP BY dong_name
)
SELECT
    d.dong_name,
    COALESCE(h.household_count, 0) AS household_count,
    COALESCE(h.high_risk_count, 0) AS high_risk_count,
    COALESCE(h.avg_risk_score, 0) AS avg_risk_score,
    COALESCE(h.active_sos_count, 0) AS active_sos_count,
    COALESCE(p.total_places, 0) AS total_places,
    COALESCE(p.free_meal_count, 0) AS free_meal_count,
    COALESCE(p.low_sodium_count, 0) AS low_sodium_count,
    COALESCE(p.child_card_count, 0) AS child_card_count,
    COALESCE(u.unmet_need_count, 0) AS unmet_need_count,
    CASE
        WHEN COALESCE(h.high_risk_count, 0) > 0 AND COALESCE(p.free_meal_count, 0) = 0 THEN 'SUPPLY_GAP_CRITICAL'
        WHEN COALESCE(u.unmet_need_count, 0) >= 2 THEN 'UNMET_DEMAND_HIGH'
        ELSE 'BALANCED'
    END AS gap_status
FROM all_dongs d
LEFT JOIN hh_stats h ON h.dong_name = d.dong_name
LEFT JOIN place_stats p ON p.dong_name = d.dong_name
LEFT JOIN unmet_stats u ON u.dong_name = d.dong_name
ORDER BY COALESCE(h.avg_risk_score, 0) DESC, COALESCE(u.unmet_need_count, 0) DESC;

-- 6. [뷰 2] 연령·소득·거동·장애 기반 대상자 유형 분류 뷰 (구 06 통합 · 취약청년 제외)
CREATE OR REPLACE VIEW v_household_target_classification AS
WITH base AS (
    SELECT
        h.household_id,
        h.masked_name,
        h.dong_name,
        h.age,
        h.household_size,
        h.recognized_income,
        h.has_mobility_issue,
        h.disability_severity,
        t.median_50,
        t.median_60,
        CASE
            WHEN h.age >= 65
             AND (
                 h.household_size = 1
                 OR COALESCE(h.has_mobility_issue, FALSE) = TRUE
                 OR h.disability_severity = 'SEVERE'
             )
             AND (h.recognized_income IS NULL OR h.recognized_income <= t.median_50)
            THEN 'ELDERLY_ALONE'
            WHEN h.age < 18
             AND (h.recognized_income IS NULL OR h.recognized_income <= t.median_60)
            THEN 'CHILD_RISK'
            ELSE 'OTHER'
        END AS classified_type
    FROM households h
    LEFT JOIN policy_income_thresholds t
        ON t.apply_year = (SELECT MAX(apply_year) FROM policy_income_thresholds)
       AND t.household_size = LEAST(h.household_size, 6)
)
SELECT
    household_id,
    masked_name,
    dong_name,
    age,
    household_size,
    recognized_income,
    has_mobility_issue,
    disability_severity,
    classified_type,
    CASE classified_type
        WHEN 'ELDERLY_ALONE' THEN '독거노인'
        WHEN 'CHILD_RISK'    THEN '결식우려아동'
        ELSE '기타(일반/저소득어르신)'
    END AS classified_type_label,
    CASE
        WHEN COALESCE(has_mobility_issue, FALSE) = TRUE OR disability_severity = 'SEVERE' THEN 'PRIORITY_1_HIGH'
        WHEN disability_severity = 'MILD' THEN 'PRIORITY_2_MID'
        ELSE 'PRIORITY_3_STANDARD'
    END AS support_priority
FROM base;

-- 7. [뷰 3] 코어 백엔드 N11/N12 전용 대상자 정책 판단 뷰 (ELIGIBLE / INELIGIBLE / UNKNOWN)
--    v4 판정 규칙 (명세 §8.8)
--    - INELIGIBLE: 확실히 대상이 아닐 때만 (나이 미달, 도시락 거동 가능 확인, 카드 결식우려 없음 확인)
--    - UNKNOWN   : 소득 미확인 또는 소득 기준 초과 (어르신 4순위·아동 한부모/추천 경로가 있으므로)
--    - 소득 기준표는 가장 최근 apply_year 사용
DROP VIEW IF EXISTS v_household_policy_eligibility;
CREATE VIEW v_household_policy_eligibility AS
WITH hh AS (
    SELECT
        h.household_id,
        h.age,
        h.has_mobility_issue,
        h.disability_severity,
        h.has_child_meal_risk,
        (h.recognized_income IS NOT NULL AND t.median_50 IS NOT NULL
             AND h.recognized_income <= t.median_50) AS income_ok_50,
        (h.recognized_income IS NOT NULL AND t.median_60 IS NOT NULL
             AND h.recognized_income <= t.median_60) AS income_ok_60,
        (COALESCE(h.has_mobility_issue, FALSE) = TRUE OR h.disability_severity = 'SEVERE') AS mobility_ok,
        (h.has_mobility_issue IS NULL AND h.disability_severity <> 'SEVERE') AS mobility_unknown,
        (h.has_mobility_issue = FALSE AND h.disability_severity <> 'SEVERE') AS mobility_no
    FROM households h
    LEFT JOIN policy_income_thresholds t
        ON t.apply_year = (SELECT MAX(apply_year) FROM policy_income_thresholds)
       AND t.household_size = LEAST(h.household_size, 6)
)
SELECT
    hh.household_id,
    p.policy_id,
    p.service_type,
    p.name AS policy_name,
    p.source_note,
    CASE
        -- [1] 도시락 배달: 만 65세 이상 + 거동 불편(또는 중증 장애) + 소득 기준(1~4순위)
        WHEN p.service_type = 'LUNCHBOX' THEN
            CASE
                WHEN hh.age < 65 THEN 'INELIGIBLE'
                WHEN hh.mobility_no THEN 'INELIGIBLE'
                WHEN NOT hh.income_ok_50 OR hh.mobility_unknown THEN 'UNKNOWN'
                ELSE 'ELIGIBLE'
            END
        -- [2] 무료급식소(경로식당): 만 60세 이상 + 소득 기준(1~4순위)
        WHEN p.service_type = 'FREE_MEAL' THEN
            CASE
                WHEN hh.age < 60 THEN 'INELIGIBLE'
                WHEN NOT hh.income_ok_50 THEN 'UNKNOWN'
                ELSE 'ELIGIBLE'
            END
        -- [3] 아동급식카드(꿈나무카드): 만 18세 미만 + 결식 우려 + (소득 60% 이하 또는 한부모·추천 등)
        WHEN p.service_type = 'MEAL_CARD' THEN
            CASE
                WHEN hh.age >= 18 THEN 'INELIGIBLE'
                WHEN hh.has_child_meal_risk = FALSE THEN 'INELIGIBLE'
                WHEN NOT hh.income_ok_60 OR hh.has_child_meal_risk IS NULL THEN 'UNKNOWN'
                ELSE 'ELIGIBLE'
            END
        ELSE 'UNKNOWN'
    END AS status,
    CASE
        WHEN p.service_type = 'LUNCHBOX' AND hh.age >= 65 AND NOT hh.mobility_no THEN
            ARRAY_REMOVE(ARRAY[
                CASE WHEN NOT hh.income_ok_50 THEN 'LUNCHBOX_INCOME' END,
                CASE WHEN hh.mobility_unknown THEN 'LUNCHBOX_MOBILITY' END
            ], NULL)::VARCHAR[]
        WHEN p.service_type = 'FREE_MEAL' AND hh.age >= 60 AND NOT hh.income_ok_50 THEN
            ARRAY['FREE_MEAL_INCOME']::VARCHAR[]
        WHEN p.service_type = 'MEAL_CARD' AND hh.age < 18 AND hh.has_child_meal_risk IS DISTINCT FROM FALSE THEN
            ARRAY_REMOVE(ARRAY[
                CASE WHEN NOT hh.income_ok_60 THEN 'MEAL_CARD_INCOME' END,
                CASE WHEN hh.has_child_meal_risk IS NULL THEN 'MEAL_CARD_RISK' END
            ], NULL)::VARCHAR[]
        ELSE '{}'::VARCHAR[]
    END AS unknown_requirement_codes
FROM hh
CROSS JOIN policies p;

-- 8. [뷰 4] 연호 성인·아동 통합 위험지수 모델 입력 뷰
--    * 성인(18세 이상): age_band, household_size_band, self_rated_health 3변수 사용 (소득 제외)
--    * 아동(0~17세): income_band, household_size, voucher_balance 사용
--    * 미확인 기본값(verified=FALSE)은 NULL로 반환
DROP VIEW IF EXISTS v_household_risk_inputs;
CREATE VIEW v_household_risk_inputs AS
SELECT
    h.household_id,
    h.masked_name,
    h.dong_name,
    h.household_type,
    CASE WHEN h.age < 18 THEN 'CHILD' ELSE 'ADULT' END AS risk_model_type,
    h.age,
    CASE
        WHEN h.age < 18 THEN NULL
        WHEN h.age BETWEEN 18 AND 29 THEN 1
        WHEN h.age BETWEEN 30 AND 39 THEN 2
        WHEN h.age BETWEEN 40 AND 49 THEN 3
        WHEN h.age BETWEEN 50 AND 59 THEN 4
        WHEN h.age BETWEEN 60 AND 69 THEN 5
        ELSE 6
    END AS age_band,
    CASE WHEN h.household_size_verified THEN h.household_size ELSE NULL END AS household_size,
    CASE WHEN h.household_size_verified THEN LEAST(h.household_size, 3) ELSE NULL END AS household_size_band,
    h.income_band,
    h.self_rated_health,
    CASE WHEN h.voucher_balance_verified THEN h.voucher_balance ELSE NULL END AS voucher_balance,
    (
        h.age >= 18
        AND h.household_size_verified = TRUE
        AND h.household_size >= 1
        AND h.self_rated_health IS NOT NULL
    ) AS adult_model_eligible,
    h.sos_active
FROM households h;
