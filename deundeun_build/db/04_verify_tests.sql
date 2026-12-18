-- =====================================================================
-- 04_verify_tests.sql
-- 든든한끼 v3 통합 DB 검증 쿼리 (01 -> 02 -> 03 실행 후 확인용)
-- 주의: 7·9번 쓰기 테스트는 ROLLBACK으로 감싸 DB 상태를 오염시키지 않음
-- v4: 키·비밀번호를 맨 위 _verify 한 곳으로(03의 _seed와 같은 값), 9·10번 검증 추가
-- =====================================================================

DROP TABLE IF EXISTS _verify;
CREATE TEMP TABLE _verify AS
SELECT '__SET_DB_ENC_KEY__'::TEXT AS enc_key, '__SET_DEMO_PASSWORD__'::TEXT AS demo_pw, DATE '2026-12-21' AS demo_date;

-- [검증 1] 민감정보 AES 암호화/복호화 + 로그인 비밀번호 검증
SELECT
    h.household_id,
    u.login_id,
    u.token_version,
    h.masked_name,
    extensions.pgp_sym_decrypt(h.full_name_enc, (SELECT enc_key FROM _verify)) AS full_name,
    (u.password_hash = extensions.crypt((SELECT demo_pw FROM _verify), u.password_hash)) AS pw_ok
FROM households h
JOIN users u ON u.user_id = h.user_id
ORDER BY h.household_id;

-- [검증 2] 페르소나 4명(A/B/C/D) 정책 판단 결과 (명세 §14.4 기대값 대조)
-- 기대: A(도시락/급식소 ELIGIBLE), B(도시락 INELIGIBLE, 급식소 ELIGIBLE),
--       C(카드 UNKNOWN ['MEAL_CARD_RISK']), D(도시락 UNKNOWN ['LUNCHBOX_INCOME'], 급식소 UNKNOWN ['FREE_MEAL_INCOME'])
SELECT
    household_id,
    service_type,
    status,
    unknown_requirement_codes
FROM v_household_policy_eligibility
ORDER BY household_id, policy_id;

-- [검증 3] 4대 기준 대상자 유형 분류 뷰 (구 06 통합 확인)
SELECT
    household_id,
    masked_name,
    age,
    recognized_income,
    has_mobility_issue,
    disability_severity,
    classified_type,
    classified_type_label,
    support_priority
FROM v_household_target_classification
ORDER BY household_id;

-- [검증 4] 연호 성인·아동 통합 위험지수 모델 입력 뷰
-- 기대: risk_model_type A/B/D=ADULT, C=CHILD / adult_model_eligible A/B/D=TRUE, C=FALSE
--       C(3번)의 income_band=2, household_size=2, voucher_balance=8000
SELECT *
FROM v_household_risk_inputs
ORDER BY household_id;

-- [검증 5] 반경 1km 식사처 검색 함수 (필동 전체 조회 vs 필동 FREE_MEAL 0건 확인)
SELECT place_id, place_name, category, dong_name, distance_m
FROM fn_nearby_meal_places(37.5598, 126.9958, 1000, NULL);

SELECT place_id, place_name, category, dong_name, distance_m
FROM fn_nearby_meal_places(37.5598, 126.9958, 1000, 'FREE_MEAL')
WHERE dong_name = '필동';

-- [검증 6] 행정동별 수요·공급 불균형 뷰 및 초기 회차 확인
SELECT * FROM v_dong_food_gap;

SELECT schedule_id, household_id, service_type, service_date, meal_slot, status
FROM support_schedules
ORDER BY schedule_id;

-- [검증 7] SOS 트리거 + request_id 멱등성 + 자동 감사/미충족 수요 확인 (ROLLBACK)
BEGIN;
    INSERT INTO meal_logs (household_id, log_type, check_status, request_id)
    VALUES (4, 'CHECK', 'SOS', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa')
    ON CONFLICT (household_id, request_id) DO NOTHING
    RETURNING log_id;

    -- 같은 키 재전송 시 0행 반환(중복 차단) 확인
    INSERT INTO meal_logs (household_id, log_type, check_status, request_id)
    VALUES (4, 'CHECK', 'SOS', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa')
    ON CONFLICT (household_id, request_id) DO NOTHING
    RETURNING log_id;

    SELECT household_id, masked_name, sos_active FROM households WHERE household_id = 4;
    SELECT action_type, target_table, summary FROM audit_logs ORDER BY audit_id DESC LIMIT 2;
    SELECT dong_name, need_type, time_slot, summary FROM unmet_need_logs ORDER BY unmet_id DESC LIMIT 2;
ROLLBACK;

-- [검증 8] 같은 칸(가구 #1 오늘 점심) 중복 CONFIRMED 차단 테스트
-- 주석 해제 후 실행 시 uq_support_schedules_occupied_slot 제약 위반 오류가 나면 정상
/*
INSERT INTO support_schedules (household_id, service_type, institution_id, service_date, meal_slot, status)
VALUES (1, 'FREE_MEAL', 2, (SELECT demo_date FROM _verify), 'LUNCH', 'CONFIRMED');
*/

-- [검증 9] v4 정책 판정: 소득 기준 초과는 INELIGIBLE이 아니라 UNKNOWN (ROLLBACK)
-- 기대: B 급식소 UNKNOWN {FREE_MEAL_INCOME} / C 카드 UNKNOWN {MEAL_CARD_INCOME,MEAL_CARD_RISK} / C 결식우려 FALSE면 INELIGIBLE
BEGIN;
    UPDATE households SET recognized_income = 1400000 WHERE household_id = 2;  -- 1인 중위 50% 초과
    UPDATE households SET recognized_income = 3000000 WHERE household_id = 3;  -- 2인 중위 60% 초과
    SELECT household_id, service_type, status, unknown_requirement_codes
    FROM v_household_policy_eligibility
    WHERE (household_id = 2 AND service_type = 'FREE_MEAL') OR (household_id = 3 AND service_type = 'MEAL_CARD');
    UPDATE households SET has_child_meal_risk = FALSE WHERE household_id = 3;
    SELECT household_id, service_type, status, unknown_requirement_codes
    FROM v_household_policy_eligibility
    WHERE household_id = 3 AND service_type = 'MEAL_CARD';
ROLLBACK;

-- [검증 10] 시드 회차가 시연일(_seed.demo_date) 기준인지
-- 기대: 3행 모두 date_ok = true
SELECT schedule_id, service_date, (service_date = (SELECT demo_date FROM _verify)) AS date_ok
FROM support_schedules
ORDER BY schedule_id;

-- [검증 11] admin_dongs 15개 행정동 기준 좌표 입력 현황 확인
-- 기대: total_dongs = 15 (지오코더 좌표 입력 후 coords_filled = 15가 되면 완료)
SELECT
    COUNT(*) AS total_dongs,
    COUNT(*) FILTER (WHERE center_lat IS NOT NULL AND center_lng IS NOT NULL) AS coords_filled
FROM admin_dongs;

-- [검증 12] (코어 패치) 시연용 가상 식사처 표시
-- 기대: virtual_rows = 5, virtual_with_phone = 0, virtual_name_mismatch = 0
SELECT
    COUNT(*) FILTER (WHERE is_virtual) AS virtual_rows,
    COUNT(*) FILTER (WHERE is_virtual AND phone IS NOT NULL) AS virtual_with_phone,
    COUNT(*) FILTER (WHERE is_virtual <> (place_name LIKE '%시연)')) AS virtual_name_mismatch
FROM meal_places;
