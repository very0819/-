-- =====================================================================
-- 03_seed_demo.sql  (v4 + 통합 위험모델 + 근거 없는 값 정리/추정값 NULL 처리 · 좌표 지오코딩 대기)
-- 든든한끼 v3 시연 데이터 초기화
-- (DeundeunHankki_Junggu_Seed.xlsx 중구 실데이터 + 예찬 명세 §14.4 페르소나 4명 반영)
-- 리허설 전 재실행 시 전체 상태 원복
--
-- [실행 전 필수] 아래 _seed 세 값을 채운다. 채운 파일은 저장소에 올리지 않는다(명세 §13).
--   demo_date : 시연일. 서버 DEMO_NOW의 날짜와 같아야 한다(명세 §14.4)
--   enc_key   : 서버 DB_ENC_KEY와 같은 값
--   demo_pw   : 시연 계정 공통 비밀번호
-- 자리표시자(__로 시작)를 그대로 두면 실행이 멈춘다.
-- admin_dongs 테이블은 01_schema.sql로 옮겼다.
-- =====================================================================

-- 0. 시드 설정 (이 세 값만 바꾼다)
DROP TABLE IF EXISTS _seed;
CREATE TEMP TABLE _seed AS
SELECT
    DATE '2026-12-21'        AS demo_date,
    '__SET_DB_ENC_KEY__'::TEXT  AS enc_key,
    '__SET_DEMO_PASSWORD__'::TEXT AS demo_pw;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM _seed WHERE enc_key LIKE '\_\_%' OR demo_pw LIKE '\_\_%') THEN
        RAISE EXCEPTION '_seed의 enc_key, demo_pw 자리표시자를 실제 값으로 바꾼 뒤 실행하세요';
    END IF;
END $$;

-- 0-1. 전체 테이블 초기화
TRUNCATE TABLE
    audit_logs,
    unmet_need_logs,
    meal_logs,
    institution_links,
    support_schedules,
    support_requests,
    household_meal_needs,
    meal_places,
    institutions,
    holidays,
    policy_requirements,
    policies,
    households,
    users,
    policy_income_thresholds,
    meal_slot_configs,
    admin_dongs
RESTART IDENTITY CASCADE;

-- 1. 서울특별시 중구 15개 공식 행정동 코드 (엑셀 01_admin_dongs 반영)
INSERT INTO admin_dongs (adm_dong_code_8, sido_name, sigungu_name, adm_dong_name)
VALUES
    ('11140520', '서울특별시', '중구', '소공동'),
    ('11140540', '서울특별시', '중구', '회현동'),
    ('11140550', '서울특별시', '중구', '명동'),
    ('11140570', '서울특별시', '중구', '필동'),
    ('11140580', '서울특별시', '중구', '장충동'),
    ('11140590', '서울특별시', '중구', '광희동'),
    ('11140605', '서울특별시', '중구', '을지로동'),
    ('11140615', '서울특별시', '중구', '신당동'),
    ('11140625', '서울특별시', '중구', '다산동'),
    ('11140635', '서울특별시', '중구', '약수동'),
    ('11140645', '서울특별시', '중구', '청구동'),
    ('11140650', '서울특별시', '중구', '신당5동'),
    ('11140665', '서울특별시', '중구', '동화동'),
    ('11140670', '서울특별시', '중구', '황학동'),
    ('11140680', '서울특별시', '중구', '중림동');

-- 1-1. 동 기준 좌표 (명세 §1.2: 가구 좌표 = 거주 행정동 주민센터 좌표)
--   주소 15곳은 중구청 '동주민센터 안내' 페이지(junggu.seoul.kr/content.do?cmsid=14067) 기준으로 확인함(2026-12-19)
--   [코어 패치 2026-12-19] 13곳은 중구청 페이지의 주민센터 지도 링크 좌표, 을지로동·신당동은 링크에 좌표가 없어 Google 지도 plus code로 구함(약 ±7m).
--   9번 가구 INSERT의 COALESCE가 이 좌표를 우선 사용한다.
UPDATE admin_dongs SET center_lat = 37.562389, center_lng = 126.977021, coord_source = '중구청 동주민센터 안내 지도 링크(junggu.seoul.kr cmsid=14067) / 소공동 주민센터: 서울특별시 중구 남대문로1길 31-5' WHERE adm_dong_name = '소공동';
UPDATE admin_dongs SET center_lat = 37.557267, center_lng = 126.979364, coord_source = '중구청 동주민센터 안내 지도 링크(junggu.seoul.kr cmsid=14067) / 회현동 주민센터: 서울특별시 중구 퇴계로8길 46' WHERE adm_dong_name = '회현동';
UPDATE admin_dongs SET center_lat = 37.560010, center_lng = 126.985807, coord_source = '중구청 동주민센터 안내 지도 링크(junggu.seoul.kr cmsid=14067) / 명동 주민센터: 서울특별시 중구 퇴계로20길 3' WHERE adm_dong_name = '명동';
UPDATE admin_dongs SET center_lat = 37.560121, center_lng = 126.995573, coord_source = '중구청 동주민센터 안내 지도 링크(junggu.seoul.kr cmsid=14067) / 필동 주민센터: 서울특별시 중구 퇴계로36길 42' WHERE adm_dong_name = '필동';
UPDATE admin_dongs SET center_lat = 37.561874, center_lng = 127.007853, coord_source = '중구청 동주민센터 안내 지도 링크(junggu.seoul.kr cmsid=14067) / 장충동 주민센터: 서울특별시 중구 장충단로8길 22' WHERE adm_dong_name = '장충동';
UPDATE admin_dongs SET center_lat = 37.564422, center_lng = 127.005019, coord_source = '중구청 동주민센터 안내 지도 링크(junggu.seoul.kr cmsid=14067) / 광희동 주민센터: 서울특별시 중구 퇴계로 303-9' WHERE adm_dong_name = '광희동';
UPDATE admin_dongs SET center_lat = 37.567062, center_lng = 126.991438, coord_source = 'Google 지도 plus code HX8R+RH / 을지로동 주민센터: 서울특별시 중구 충무로9길 20' WHERE adm_dong_name = '을지로동';
UPDATE admin_dongs SET center_lat = 37.562062, center_lng = 127.014437, coord_source = 'Google 지도 plus code H267+RQ / 신당동 주민센터: 서울특별시 중구 다산로33길 3' WHERE adm_dong_name = '신당동';
UPDATE admin_dongs SET center_lat = 37.554285, center_lng = 127.008248, coord_source = '중구청 동주민센터 안내 지도 링크(junggu.seoul.kr cmsid=14067) / 다산동 주민센터: 서울특별시 중구 동호로15길 50' WHERE adm_dong_name = '다산동';
UPDATE admin_dongs SET center_lat = 37.552419, center_lng = 127.008968, coord_source = '중구청 동주민센터 안내 지도 링크(junggu.seoul.kr cmsid=14067) / 약수동 주민센터: 서울특별시 중구 다산로 92' WHERE adm_dong_name = '약수동';
UPDATE admin_dongs SET center_lat = 37.557050, center_lng = 127.014668, coord_source = '중구청 동주민센터 안내 지도 링크(junggu.seoul.kr cmsid=14067) / 청구동 주민센터: 서울특별시 중구 청구로3길 55' WHERE adm_dong_name = '청구동';
UPDATE admin_dongs SET center_lat = 37.565102, center_lng = 127.021853, coord_source = '중구청 동주민센터 안내 지도 링크(junggu.seoul.kr cmsid=14067) / 신당5동 주민센터: 서울특별시 중구 다산로44길 85' WHERE adm_dong_name = '신당5동';
UPDATE admin_dongs SET center_lat = 37.559960, center_lng = 127.019434, coord_source = '중구청 동주민센터 안내 지도 링크(junggu.seoul.kr cmsid=14067) / 동화동 주민센터: 서울특별시 중구 다산로36길 100' WHERE adm_dong_name = '동화동';
UPDATE admin_dongs SET center_lat = 37.567322, center_lng = 127.021272, coord_source = '중구청 동주민센터 안내 지도 링크(junggu.seoul.kr cmsid=14067) / 황학동 주민센터: 서울특별시 중구 난계로11길 52' WHERE adm_dong_name = '황학동';
UPDATE admin_dongs SET center_lat = 37.554769, center_lng = 126.964308, coord_source = '중구청 동주민센터 안내 지도 링크(junggu.seoul.kr cmsid=14067) / 중림동 주민센터: 서울특별시 중구 만리재로 175' WHERE adm_dong_name = '중림동';

-- 2. 2026년 기준중위소득 월 소득인정액 기준표
INSERT INTO policy_income_thresholds (apply_year, household_size, median_50, median_60)
VALUES
    (2026, 1, 1282119, 1538543),
    (2026, 2, 2099646, 2519575),
    (2026, 3, 2679518, 3215422),
    (2026, 4, 3247369, 3896843),
    (2026, 5, 3778360, 4534031),
    (2026, 6, 4277976, 5133571);

-- 3. 연호 위험 모델용 끼니 기준 시각 (Asia/Seoul)
INSERT INTO meal_slot_configs (meal_slot, cutoff_time, display_name)
VALUES
    ('LUNCH',  '12:00:00', '점심'),
    ('DINNER', '18:00:00', '저녁');

-- 4. 공휴일 및 대체공휴일 (엑셀 02_holidays 2026-12 ~ 2027-02 전체 6건 반영)
INSERT INTO holidays (holiday_date, name, is_virtual)
VALUES
    ('2026-12-25', '성탄절', FALSE),
    ('2027-01-01', '1월 1일', FALSE),
    ('2027-02-06', '설날 전날', FALSE),
    ('2027-02-07', '설날', FALSE),
    ('2027-02-08', '설날 다음날', FALSE),
    ('2027-02-09', '대체공휴일(설날)', FALSE);

-- 5. 정책 마스터 및 미확인 요건 안내 문구 (엑셀 05_policies / 06_policy_requirements 반영)
INSERT INTO policies (policy_id, service_type, name, source_note)
VALUES
    (1, 'LUNCHBOX',  '도시락 배달(저소득 어르신 급식지원)', '출처: 서울시 저소득 어르신 급식지원사업 (문의: 중구청 어르신복지팀 02-3396-5365)'),
    (2, 'FREE_MEAL', '경로식당 무료급식(저소득 어르신 급식지원)', '출처: 서울시 저소득 어르신 급식지원사업 (문의: 중구청 어르신복지팀 02-3396-5365)'),
    (3, 'MEAL_CARD', '결식아동 급식 지원(꿈나무카드)', '출처: 서울시·중구 결식아동 급식 지원 안내 (문의: 중구청 아동지원팀 02-3396-5422)');

SELECT setval(pg_get_serial_sequence('policies', 'policy_id'), 3, TRUE);

INSERT INTO policy_requirements (requirement_code, policy_id, label, how_to_confirm)
VALUES
    ('LUNCHBOX_INCOME',   1, '소득인정액 기준중위소득 50% 이하 확인', '급식지원 수행기관 또는 중구청 어르신복지팀(02-3396-5365)·동주민센터에서 대상 순위(1~4순위) 및 소득을 확인합니다.'),
    ('LUNCHBOX_MOBILITY', 1, '거동 불편 및 결식 우려 확인', '급식지원 수행기관 또는 담당 복지사 상담을 통해 거동 불편 및 결식 우려 여부를 확인합니다.'),
    ('FREE_MEAL_INCOME',  2, '소득인정액 기준중위소득 50% 이하 확인', '급식지원 수행기관 또는 중구청 어르신복지팀(02-3396-5365)·동주민센터에서 대상 순위(1~4순위)를 확인합니다.'),
    ('MEAL_CARD_INCOME',  3, '가구 소득인정액 기준중위소득 60% 이하 확인', '소득 기준을 넘어도 한부모 가족, 교사·공무원 추천 등으로 대상이 될 수 있습니다. 주민등록 주소지 동주민센터 방문 상담 (준비물: 신분증, 신청서, 건강보험료 납입 영수증 명세서 또는 건강보험 자격확인서, 필요 시 소득·재산 서류)'),
    ('MEAL_CARD_RISK',    3, '보호자 부재·근로·질병 등 결식 우려 확인', '주민등록 주소지 동주민센터 아동 담당 공무원 상담 및 결식 우려 증빙 제출 (문의: 중구청 아동지원팀 02-3396-5422)');

-- 6. 사용자 계정 (ADMIN 1명 + 시연 페르소나 4명 A/B/C/D, 비밀번호는 _seed.demo_pw)
INSERT INTO users (user_id, login_id, password_hash, role, display_name, department, token_version)
VALUES
    (1, 'admin_junggu', extensions.crypt((SELECT demo_pw FROM _seed), extensions.gen_salt('bf')), 'ADMIN',       '중구청 복지담당자', '서울 중구청 어르신장애인복지과', 1),
    (2, 'user_a',       extensions.crypt((SELECT demo_pw FROM _seed), extensions.gen_salt('bf')), 'BENEFICIARY', '김*철 (A)',         NULL, 1),
    (3, 'user_b',       extensions.crypt((SELECT demo_pw FROM _seed), extensions.gen_salt('bf')), 'BENEFICIARY', '박*순 (B)',         NULL, 1),
    (4, 'user_c',       extensions.crypt((SELECT demo_pw FROM _seed), extensions.gen_salt('bf')), 'BENEFICIARY', '이*준 (C)',         NULL, 1),
    (5, 'user_d',       extensions.crypt((SELECT demo_pw FROM _seed), extensions.gen_salt('bf')), 'BENEFICIARY', '최*호 (D)',         NULL, 1);

SELECT setval(pg_get_serial_sequence('users', 'user_id'), 5, TRUE);

-- 7. 서비스 제공 기관 (엑셀 03_institutions + 04_institution_services 확정 항목 include_in_seed='Y' 2기관 x 2서비스)
--    * operating_days, meal_start, meal_end, capacity_per_slot은 미확인/추정값이므로 NULL(코어에서 월~금 DEFAULT / UNKNOWN 처리)
--    * 중림(3·4번) target_text는 급식대상 원문이 없으므로 NULL, 신당 도시락(1번)은 출발 시각 문구 제거 후 대상 원문만 유지
--    * 좌표: 신당·중림은 Google 지도 plus code로 구함(코어 패치 2026-12-19)
INSERT INTO institutions (
    institution_id, service_type, name, address, dong_name, lat, lng, phone,
    target_text, operating_days, meal_slot, meal_start, meal_end, capacity_per_slot,
    data_source, data_ref_date, is_virtual
)
VALUES
    (
        1, 'LUNCHBOX', '신당종합사회복지관 (도시락 배달)', '서울특별시 중구 동호로11길 22', '신당동',
        37.554437, 127.009562, '02-2231-1876', -- Google 지도 plus code H235+QR (동호로11길 22)
        '만 60세 이상 기초생활수급자, 거동이 불편한 저소득 홀몸 어르신 등',
        NULL, 'LUNCH', NULL, NULL, NULL,
        'SEOUL_RULE', '2026-12-18', FALSE
    ),
    (
        2, 'FREE_MEAL', '신당종합사회복지관 (경로식당)', '서울특별시 중구 동호로11길 22', '신당동',
        37.554437, 127.009562, '02-2231-1876', -- Google 지도 plus code H235+QR (동호로11길 22)
        '만 60세 이상 기초생활수급자, 거동이 불편한 저소득 홀몸 어르신 등',
        NULL, 'LUNCH', NULL, NULL, NULL,
        'SEOUL_RULE', '2026-12-18', FALSE
    ),
    (
        3, 'LUNCHBOX', '중림종합사회복지관 (도시락 배달)', '서울특별시 중구 서소문로6길 16', '중림동',
        37.559437, 126.966188, '02-362-3348', -- Google 지도 plus code HX58+QF (서소문로6길 16)
        NULL,
        NULL, 'LUNCH', NULL, NULL, NULL,
        'SEOUL_RULE', '2026-12-18', FALSE
    ),
    (
        4, 'FREE_MEAL', '중림종합사회복지관 (무료급식)', '서울특별시 중구 서소문로6길 16', '중림동',
        37.559437, 126.966188, '02-362-3348', -- Google 지도 plus code HX58+QF (서소문로6길 16)
        NULL,
        NULL, 'LUNCH', NULL, NULL, NULL,
        'SEOUL_RULE', '2026-12-18', FALSE
    );

SELECT setval(pg_get_serial_sequence('institutions', 'institution_id'), 4, TRUE);

-- 8. 지도 반경 검색용 식사처 (서울 중구 공식 행정동 기준 · 필동 FREE_MEAL 0곳으로 SEARCH_EMPTY 시연 유지)
--    * 1·2번(신당·중림): is_low_sodium FALSE, today_menu NULL, operating_hours 추정 요일 제거
--    * 3·4·5번(MEAL_CARD): 출처 미확보로 (시연) 표시 및 phone NULL (4번은 실제 브랜드명 오인 방지를 위해 일반명으로 변경)
--    * 1·2번 lat/lng는 institutions 1~4와 같은 좌표(코어 패치 2026-12-19)
INSERT INTO meal_places (
    place_id, institution_id, place_name, category, address, dong_name, lat, lng,
    phone, operating_hours, today_menu, is_low_sodium, is_child_card_ok, tags
)
VALUES
    (1, 2,    '신당종합사회복지관 경로식당',              'FREE_MEAL',    '서울특별시 중구 동호로11길 22',    '신당동',   37.554437, 127.009562, '02-2231-1876', '운영 요일·시간 기관 확인', NULL,                                 FALSE, FALSE, '["무료급식소","경로식당","중구수행기관"]'::jsonb),
    (2, 4,    '중림종합사회복지관 무료급식소',            'FREE_MEAL',    '서울특별시 중구 서소문로6길 16',   '중림동',   37.559437, 126.966188, '02-362-3348',  '운영 요일·시간 기관 확인', NULL,                                 FALSE, FALSE, '["무료급식소","경로식당","중구수행기관"]'::jsonb),
    (3, NULL, '충무로 바른김밥 (꿈나무카드 가맹점, 시연)', 'MEAL_CARD',    '서울특별시 중구 퇴계로 198',       '필동',     37.5614, 126.9942, NULL,           '매일 08:00~21:00',        '계란김밥, 참치김밥, 순두부찌개',     FALSE, TRUE,  '["꿈나무카드","주말운영","야간운영","시연가맹점"]'::jsonb),
    (4, NULL, '장충동 도시락 가맹점 (꿈나무카드, 시연)',   'MEAL_CARD',    '서울특별시 중구 장충단로 202',     '장충동',   37.5625, 127.0074, NULL,           '매일 09:00~20:30',        '치킨마요, 불고기 영양도시락',        FALSE, TRUE,  '["꿈나무카드","포장가능","시연가맹점"]'::jsonb),
    (5, NULL, '신당동 든든한끼 백반 (꿈나무카드, 시연)',   'MEAL_CARD',    '서울특별시 중구 다산로 248',       '신당동',   37.5651, 127.0149, NULL,           '매일 11:00~21:00',        '제육볶음 정식, 된장찌개, 계란찜',    FALSE, TRUE,  '["꿈나무카드","시연가맹점"]'::jsonb),
    (6, NULL, '필동 어르신 동행식당 (시연)',              'SHARING_SHOP', '서울특별시 중구 필동로 24',        '필동',     37.5606, 126.9969, '02-2269-0201', '매일 10:30~20:00',        '저염 청국장 정식, 생선구이 백반',    TRUE,  TRUE,  '["동행식당","나눔가게","저염식"]'::jsonb),
    (7, NULL, '장충동 나눔반찬가게 (시연)',               'SHARING_SHOP', '서울특별시 중구 동호로24길 18',    '장충동',   37.5608, 127.0059, '02-2277-0202', '월~토 10:00~19:30',       '당일 조리 저염 밑반찬 4종 세트',     TRUE,  TRUE,  '["나눔가게","밑반찬"]'::jsonb);

SELECT setval(pg_get_serial_sequence('meal_places', 'place_id'), 7, TRUE);

-- [코어 패치] 이름이 '시연)'으로 끝나는 행은 시연용 가상 식사처: is_virtual TRUE, 지어낸 전화번호는 NULL (명세 §18의 19번)
UPDATE meal_places SET is_virtual = TRUE, phone = NULL WHERE place_name LIKE '%시연)';

-- 9. 시연 페르소나 4가구 (명세 §14.4 A/B/C/D · 모든 dong_name을 중구 공식 행정동 15종에 일치)
--    [A #1] 72세, 혼자, 거동 불편, 연락인 있음 (필동)     -> 도시락 ELIGIBLE, 무료급식소 ELIGIBLE
--    [B #2] 63세, 혼자, 거동 가능, 연락인 있음 (을지로동) -> 도시락 INELIGIBLE, 무료급식소 ELIGIBLE
--    [C #3] 11세 아동, 2인(보호자 공용), 소득 2구간, 잔액 8,000원 (장충동) -> 카드 UNKNOWN (['MEAL_CARD_RISK']), 아동 위험모델
--    [D #4] 75세, 혼자, 고위험, 연락인 없음, 소득 미확인 (신당동) -> 도시락 UNKNOWN (['LUNCHBOX_INCOME'])
--    * lat/lng는 1-1번 admin_dongs 동 기준 좌표가 채워지면 자동 우선 적용, NULL이면 기존 시연 좌표 폴백
INSERT INTO households (
    household_id, user_id, masked_name,
    full_name_enc, phone_enc, detail_address_enc, medical_note_enc,
    dong_name, lat, lng, household_type,
    age, household_size, household_size_verified, recognized_income, has_mobility_issue, disability_severity,
    has_child_meal_risk, has_contact_person, income_band, self_rated_health,
    voucher_balance, voucher_balance_verified, monthly_voucher_limit, deficient_nutrients,
    risk_score, risk_level, predicted_d_day, sos_active
)
VALUES
    (
        1, 2, '김*철',
        extensions.pgp_sym_encrypt('김영철', (SELECT enc_key FROM _seed)),
        extensions.pgp_sym_encrypt('010-2345-6789', (SELECT enc_key FROM _seed)),
        extensions.pgp_sym_encrypt('서울특별시 중구 필동2가 14-3 201호', (SELECT enc_key FROM _seed)),
        extensions.pgp_sym_encrypt('제2형 당뇨, 저작기능 약화, 비상연락인(자녀) 등록', (SELECT enc_key FROM _seed)),
        '필동',
        COALESCE((SELECT center_lat FROM admin_dongs WHERE adm_dong_name = '필동'), 37.5598),
        COALESCE((SELECT center_lng FROM admin_dongs WHERE adm_dong_name = '필동'), 126.9958),
        'ELDERLY_ALONE',
        72, 1, TRUE, 480000, TRUE, 'MILD',
        NULL, TRUE, 1, 2,
        14000, TRUE, 150000, '["단백질","채소"]'::jsonb,
        82, 'CRITICAL', 2, FALSE
    ),
    (
        2, 3, '박*순',
        extensions.pgp_sym_encrypt('박정순', (SELECT enc_key FROM _seed)),
        extensions.pgp_sym_encrypt('010-3456-7890', (SELECT enc_key FROM _seed)),
        extensions.pgp_sym_encrypt('서울특별시 중구 을지로3가 92-4 102호', (SELECT enc_key FROM _seed)),
        extensions.pgp_sym_encrypt('고혈압 약 복용, 도보 이동 가능, 비상연락인 등록', (SELECT enc_key FROM _seed)),
        '을지로동',
        COALESCE((SELECT center_lat FROM admin_dongs WHERE adm_dong_name = '을지로동'), 37.5660),
        COALESCE((SELECT center_lng FROM admin_dongs WHERE adm_dong_name = '을지로동'), 126.9918),
        'OTHER',
        63, 1, TRUE, 950000, FALSE, 'NONE',
        NULL, TRUE, 1, 3,
        42000, TRUE, 150000, '["비타민"]'::jsonb,
        58, 'CAUTION', 5, FALSE
    ),
    (
        3, 4, '이*준',
        extensions.pgp_sym_encrypt('이민준', (SELECT enc_key FROM _seed)),
        extensions.pgp_sym_encrypt('010-4567-8901', (SELECT enc_key FROM _seed)),
        extensions.pgp_sym_encrypt('서울특별시 중구 장충동2가 182-5 302호', (SELECT enc_key FROM _seed)),
        extensions.pgp_sym_encrypt('보호자 야간근무, 꿈나무카드 이용 중(결식우려 서류 확인 필요)', (SELECT enc_key FROM _seed)),
        '장충동',
        COALESCE((SELECT center_lat FROM admin_dongs WHERE adm_dong_name = '장충동'), 37.5612),
        COALESCE((SELECT center_lng FROM admin_dongs WHERE adm_dong_name = '장충동'), 127.0068),
        'CHILD_RISK',
        11, 2, TRUE, 2100000, FALSE, 'NONE',
        NULL, TRUE, 2, NULL,
        8000, TRUE, 200000, '["칼슘","단백질"]'::jsonb,
        72, 'WARNING', 4, FALSE
    ),
    (
        4, 5, '최*호',
        extensions.pgp_sym_encrypt('최영호', (SELECT enc_key FROM _seed)),
        extensions.pgp_sym_encrypt('010-5678-9012', (SELECT enc_key FROM _seed)),
        extensions.pgp_sym_encrypt('서울특별시 중구 신당동 251-12 405호', (SELECT enc_key FROM _seed)),
        extensions.pgp_sym_encrypt('비상연락인 없음, 최근 거동 악화, 소득인정액 조회 대기', (SELECT enc_key FROM _seed)),
        '신당동',
        COALESCE((SELECT center_lat FROM admin_dongs WHERE adm_dong_name = '신당동'), 37.5645),
        COALESCE((SELECT center_lng FROM admin_dongs WHERE adm_dong_name = '신당동'), 127.0145),
        'ELDERLY_ALONE',
        75, 1, TRUE, NULL, TRUE, 'SEVERE',
        NULL, FALSE, 1, 1,
        5000, TRUE, 150000, '["단백질","식이섬유"]'::jsonb,
        88, 'CRITICAL', 1, FALSE
    );

SELECT setval(pg_get_serial_sequence('households', 'household_id'), 4, TRUE);

-- 10. 시연용 상대 날짜 초기 신청/회차 (_seed.demo_date 기준. 생성 시각: A 전날 10:00, B 전날 20:00, C 당일 07:30 KST)
--     - 가구 A(#1): 오늘(D+0) 점심 신당종합사회복지관 도시락 CONFIRMED (출석 거절 + "도시락 못 받았어요" 시연용)
--     - 가구 B(#2): 오늘(D+0) 점심 신당종합사회복지관 경로식당 CONFIRMED (인증번호 출석 / 식사확인 시연용)
--     - 가구 C(#3): 오늘(D+0) 저녁 장충동 도시락 가맹점(시연) 꿈나무카드 PLANNED (잔액 8,000원 경고 시연용)
INSERT INTO support_requests (
    support_request_id, household_id, requested_by, requester_role,
    service_type, request_type, institution_id, place_id,
    start_date, end_date, repeat_days, meal_slot,
    is_urgent, eligibility_exception, reason_code,
    client_request_id, request_hash, created_at
)
VALUES
    (
        1, 1, 1, 'ADMIN',
        'LUNCHBOX', 'ONCE', 1, NULL,
        (SELECT demo_date FROM _seed),
        (SELECT demo_date FROM _seed),
        '{}'::SMALLINT[], 'LUNCH',
        FALSE, FALSE, NULL,
        '11111111-1111-4111-8111-111111111111',
        '0000000000000000000000000000000000000000000000000000000000000001',
        (((SELECT demo_date FROM _seed) - 1) + TIME '10:00') AT TIME ZONE 'Asia/Seoul'
    ),
    (
        2, 2, 3, 'BENEFICIARY',
        'FREE_MEAL', 'ONCE', 2, 1,
        (SELECT demo_date FROM _seed),
        (SELECT demo_date FROM _seed),
        '{}'::SMALLINT[], 'LUNCH',
        FALSE, FALSE, NULL,
        '22222222-2222-4222-8222-222222222222',
        '0000000000000000000000000000000000000000000000000000000000000002',
        (((SELECT demo_date FROM _seed) - 1) + TIME '20:00') AT TIME ZONE 'Asia/Seoul'
    ),
    (
        3, 3, 4, 'BENEFICIARY',
        'MEAL_CARD', 'ONCE', NULL, 4,
        (SELECT demo_date FROM _seed),
        (SELECT demo_date FROM _seed),
        '{}'::SMALLINT[], 'DINNER',
        FALSE, FALSE, NULL,
        '33333333-3333-4333-8333-333333333333',
        '0000000000000000000000000000000000000000000000000000000000000003',
        ((SELECT demo_date FROM _seed) + TIME '07:30') AT TIME ZONE 'Asia/Seoul'
    );

SELECT setval(pg_get_serial_sequence('support_requests', 'support_request_id'), 3, TRUE);

INSERT INTO support_schedules (
    schedule_id, support_request_id, household_id, service_type,
    institution_id, place_id, service_date, meal_slot, status,
    is_urgent, is_walkin, confirmed_by, confirmed_at
)
VALUES
    (
        1, 1, 1, 'LUNCHBOX', 1, NULL,
        (SELECT demo_date FROM _seed), 'LUNCH', 'CONFIRMED',
        FALSE, FALSE, 1, (((SELECT demo_date FROM _seed) - 1) + TIME '10:00') AT TIME ZONE 'Asia/Seoul'
    ),
    (
        2, 2, 2, 'FREE_MEAL', 2, 1,
        (SELECT demo_date FROM _seed), 'LUNCH', 'CONFIRMED',
        FALSE, FALSE, NULL, (((SELECT demo_date FROM _seed) - 1) + TIME '20:00') AT TIME ZONE 'Asia/Seoul'
    ),
    (
        3, 3, 3, 'MEAL_CARD', NULL, 4,
        (SELECT demo_date FROM _seed), 'DINNER', 'PLANNED',
        FALSE, FALSE, NULL, NULL
    );

SELECT setval(pg_get_serial_sequence('support_schedules', 'schedule_id'), 3, TRUE);

-- 11. 초기 미충족 수요 1건 (SEARCH_EMPTY) 및 초기 감사 로그 1건
INSERT INTO unmet_need_logs (dong_name, need_type, time_slot, search_filter, summary)
VALUES
    ('필동', 'SEARCH_EMPTY', 'DAYTIME', '{"category": "FREE_MEAL", "radius": 1000}'::jsonb, '필동 반경 1000m 무료급식소 검색 결과 0건');

INSERT INTO audit_logs (actor_user_id, actor_role, action_type, target_table, target_id, summary)
VALUES
    (1, 'ADMIN', 'PROFILE_VIEW', 'households', 1, '');
