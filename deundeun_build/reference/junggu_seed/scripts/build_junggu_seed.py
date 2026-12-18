"""든든한끼 서울 중구 시드 데이터(CSV) 생성 스크립트.

조사일: 2026-12-18. 값은 모두 출처(09_sources.csv)의 source_id로 연결된다.
certainty: 확인 = 출처에 그대로 있음 / 추정 = 출처를 해석했거나 오래된 자료 / 미확인 = 못 찾음
"""
import csv
import os
import sys

OUT = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/junggu_seed"
CHECKED = "2026-12-18"


def write(name, header, rows):
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
        w.writerow(header)
        for r in rows:
            if len(r) != len(header):
                raise ValueError(f"{name}: 열 개수 불일치 {len(r)} != {len(header)}: {r[:2]}")
            w.writerow(r)
    print(f"wrote {name}: {len(rows)} rows")


# ---------------------------------------------------------------- 01 행정동
dong_header = ["sido_code", "sido_name", "sigungu_code", "sigungu_name",
               "adm_dong_code_8", "adm_dong_name", "source_ids", "certainty"]
dongs = [
    ("11140520", "소공동"), ("11140540", "회현동"), ("11140550", "명동"),
    ("11140570", "필동"), ("11140580", "장충동"), ("11140590", "광희동"),
    ("11140605", "을지로동"), ("11140615", "신당동"), ("11140625", "다산동"),
    ("11140635", "약수동"), ("11140645", "청구동"), ("11140650", "신당5동"),
    ("11140665", "동화동"), ("11140670", "황학동"), ("11140680", "중림동"),
]
dong_rows = [["11", "서울특별시", "11140", "중구", c, n, "S23", "확인"] for c, n in dongs]

# ---------------------------------------------------------------- 02 공휴일
hol_header = ["holiday_date", "weekday", "name", "is_substitute", "source_ids", "certainty", "note"]
hol_rows = [
    ["2026-12-25", "금", "성탄절", "N", "S26", "확인", "법정 공휴일(12월 25일)"],
    ["2027-01-01", "금", "1월 1일", "N", "S24;S26", "확인", "1월 1~3일 3일 연휴(토·일 포함)"],
    ["2027-02-06", "토", "설날 전날", "N", "S24;S25;S26", "확인", "설 연휴 2월 6~9일"],
    ["2027-02-07", "일", "설날", "N", "S24;S25", "확인", "음력 1월 1일"],
    ["2027-02-08", "월", "설날 다음날", "N", "S25;S26", "확인", ""],
    ["2027-02-09", "화", "대체공휴일(설날)", "Y", "S24;S25", "확인", "설 연휴가 일요일과 겹쳐 지정"],
]

# ---------------------------------------------------------------- 03 기관
inst_header = ["institution_key", "name", "operator_type", "address_road", "phone",
               "lat", "lng", "include_in_seed", "source_ids", "certainty", "note"]
inst_rows = [
    ["JG-INST-01", "신당종합사회복지관", "사회복지관", "서울특별시 중구 동호로11길 22",
     "02-2231-1876", "", "", "Y", "S02;S04", "확인",
     "중구청 시설 안내에 '식생활 지원'. 언론에 도시락 배달과 복지관 식사 운영이 나옴. 좌표는 지오코더로 채울 것"],
    ["JG-INST-02", "중림종합사회복지관", "사회복지관", "서울특별시 중구 서소문로6길 16",
     "02-362-3348", "", "", "Y", "S02;S05;S06", "확인",
     "중구청 시설 안내에 '무료급식'. 2026-12 언론에 도시락 배달 확인. 중구청은 5층, 2020 봉사 모집글은 본관 6층 행복나눔식당으로 적음"],
    ["JG-INST-03", "유락종합사회복지관", "사회복지관", "서울특별시 중구 퇴계로 460",
     "02-2235-4000", "", "", "검토", "S02;S09", "확인",
     "중구청 시설 안내에 '저소득 어르신 식생활 지원'만 있음. 경로식당·도시락 여부 미확인. S09는 주소를 퇴계로10길 30으로 적음(상충, S02·고용24는 퇴계로 460)"],
    ["JG-INST-04", "약수노인종합복지관", "노인복지관", "서울특별시 중구 다산로6길 11",
     "02-2234-3515", "", "", "검토", "S02;S08;S07", "확인",
     "식사 사업 여부 미확인. 2024 공모사업으로 재가급식 대기 어르신에게 약수시장 반찬가게 연계 지원(S07). S09는 주소를 다산로8길 28로 적음(상충)"],
    ["JG-INST-05", "명동밥집", "민간(천주교)", "", "", "", "", "검토", "S11;S12", "추정",
     "명동대성당 안 무료급식소. 도로명주소·전화 미확인. 국가예산 급식소가 아니라 표준데이터에 없음"],
    ["JG-INST-06", "참좋은친구들", "민간", "서울특별시 중구 청파로427", "", "", "", "N", "S10", "확인",
     "표준데이터의 유일한 중구 행. 운영종료일자 2024-07-26이라 시드에서 제외"],
]

# ---------------------------------------------------------------- 04 기관별 서비스
svc_header = ["service_key", "institution_key", "service_type", "meal_slot",
              "operating_days", "days_certainty", "serve_start", "serve_end", "time_certainty",
              "delivery_depart_from", "delivery_depart_to", "delivery_area", "holiday_open",
              "capacity", "target_text_raw", "scale_note", "info_status", "source_ids", "note"]
svc_rows = [
    ["JG-SVC-01", "JG-INST-01", "LUNCHBOX", "LUNCH",
     "MON,TUE,WED,THU,FRI,SAT,SUN", "추정", "", "", "미확인",
     "09:20", "09:30", "", "", "",
     "만 60세 이상 기초생활수급자, 거동이 불편한 저소득 홀몸 어르신 등",
     "도시락 배달 약 250명(2025-02 기사)", "DEFAULT", "S04;S01",
     "언론에 '매일 오전' 배달하고 전날 도시락 가방을 수거한다고 나옴. 주말 배달 방식은 미확인. 요일은 서울시 기준 주 7회"],
    ["JG-SVC-02", "JG-INST-01", "FREE_MEAL", "LUNCH",
     "MON,TUE,WED,THU,FRI,SAT", "추정", "", "", "미확인",
     "", "", "", "", "",
     "만 60세 이상 기초생활수급자, 거동이 불편한 저소득 홀몸 어르신 등",
     "복지관 식사 약 70명(2025-02 기사)", "DEFAULT", "S04;S01;S33",
     "서울시 경로식당 기준 주 6회. 쉬는 요일(일요일)은 다른 구 사례 기준 추정"],
    ["JG-SVC-03", "JG-INST-02", "LUNCHBOX", "LUNCH",
     "MON,TUE,WED,THU,FRI,SAT,SUN", "추정", "", "", "미확인",
     "", "", "중림동;회현동;명동", "", "",
     "", "2026-11-30~12-01 봉사로 62가구 배달(기사)", "DEFAULT", "S05;S06;S01",
     "배달 지역은 2020 봉사 모집글 기준. 요일은 서울시 기준 주 7회"],
    ["JG-SVC-04", "JG-INST-02", "FREE_MEAL", "LUNCH",
     "MON,TUE,WED,THU,FRI,SAT", "추정", "", "", "미확인",
     "", "", "", "", "",
     "", "", "DEFAULT", "S02;S06;S01",
     "중구청 안내의 '무료급식'이 현장 식사(경로식당)인지 미확인. 행복나눔식당(6층) 있음"],
    ["JG-SVC-05", "JG-INST-05", "FREE_MEAL", "LUNCH",
     "WED,FRI,SUN", "추정", "", "", "미확인",
     "", "", "", "", "",
     "노숙인 등 누구나", "", "UNKNOWN", "S11;S12",
     "요일은 2021 기사(수·금·일) 기준. 2026-01-21(수) 점심 배식은 기사로 확인"],
]

# ---------------------------------------------------------------- 05 정책
pol_header = ["policy_key", "name", "linked_service_type", "program_owner", "region_scope",
              "target_summary", "benefit_summary", "apply_where", "required_documents",
              "contact", "include_in_seed", "source_ids", "certainty", "note"]
pol_rows = [
    ["SEOUL_SENIOR_DINING", "경로식당 무료급식(저소득 어르신 급식지원)", "FREE_MEAL",
     "서울시·자치구", "서울시 공통(중구 수행)",
     "만 60세 이상 결식 우려 저소득 어르신(선정 1~4순위)",
     "1식 4,500원, 주 6회, 특식 연 7회",
     "급식지원 수행기관 또는 구청 담당부서", "중구 공개 자료 없음",
     "중구청 어르신장애인복지과 어르신복지팀 02-3396-5365", "Y", "S01;S03", "확인",
     "특식: 설, 추석, 어버이날, 석가탄신일, 복날, 노인의 날, 성탄절"],
    ["SEOUL_SENIOR_LUNCHBOX", "도시락 배달(저소득 어르신 급식지원)", "LUNCHBOX",
     "서울시·자치구", "서울시 공통(중구 수행)",
     "만 65세 이상 거동불편 저소득 어르신(선정 1~4순위)",
     "1식 4,500원(서울시 기준), 주 7회, 특식 연 7회",
     "급식지원 수행기관 또는 구청 담당부서", "중구 공개 자료 없음",
     "중구청 어르신장애인복지과 어르신복지팀 02-3396-5365", "Y", "S01;S03;S32", "확인",
     "중구 단가는 미확인. 동대문구는 6,500원으로 공개(S32)"],
    ["SEOUL_SENIOR_SIDEDISH", "밑반찬 배달(저소득 어르신 급식지원)", "OUT_OF_SCOPE",
     "서울시·자치구", "서울시 공통(중구 수행)",
     "만 65세 이상 거동불편 저소득 어르신 중 가정에서 조리 가능한 분",
     "1식 5,000원, 주 2회", "급식지원 수행기관 또는 구청 담당부서", "중구 공개 자료 없음",
     "중구청 어르신장애인복지과 어르신복지팀 02-3396-5365", "N", "S01;S03", "확인",
     "우리 서비스 3종 밖. 참고용. 중구청 공지에 '2027년 밑반찬 제작 납품업체' 공고(2026-11-03) 있음"],
    ["JUNGGU_CHILD_MEAL", "결식아동 급식 지원(꿈나무카드)", "MEAL_CARD",
     "서울시·중구", "중구 주민등록 아동",
     "만 18세 미만 결식 우려 아동(소득·가구 기준 중 하나)",
     "연중 저녁, 방학 중 점심·저녁. 1식 10,000원(서울시 2026). 꿈나무카드, 지역아동센터 급식, 도시락·밑반찬 배달 중 하나",
     "주민등록 주소지 동주민센터(아동 담당 공무원 상담)",
     "신분증; 신청서(동주민센터 비치); 건강보험료 납입 영수증 명세서 또는 건강보험 자격확인서; 소득·재산 서류(필요 시); 결식 우려 증빙(해당 시)",
     "중구청 가족정책과 아동지원팀 02-3396-5422", "Y", "S13;S14;S16;S15", "확인",
     "소득 기준 60%는 2026-10-01부터 적용(이전 52%, S15는 중구 공지 재구성 글로 원문 미확인). 꿈나무카드 사용처: 서울 소재 신한카드 가맹점(주점·포차·카페 등 부적합 업소 제외, S17). 2026-11-16부터 배달앱 '땡겨요' 결제 가능(만 14세 이상 쿠폰, S19)"],
    ["JUNGGU_SENIOR_NUTRITION", "어르신 영양더하기(중구 자체)", "CANDIDATE",
     "중구", "중구 주민등록 어르신",
     "만 65세 이상 기초생활수급자, 차상위, 기초연금 수급자",
     "월 10만 원 포인트(바우처카드). 중구 내 슈퍼마켓·음식점·농축수산품 판매점 사용, 백화점·대형마트·유흥업소 제한",
     "거주지 동주민센터(카드는 관내 우리은행 영업점)", "중구 공개 자료 없음",
     "중구청 어르신장애인복지과 02-3396-5365", "검토", "S20;S03", "확인",
     "정책 목록 포함 여부는 팀 결정. 가맹점 목록은 중구청 공지(2026-07-09)에 파일로 있음"],
    ["SEOUL_CARE_SOS", "돌봄SOS 식사배달", "CANDIDATE",
     "서울시", "서울시 공통(25개 구)",
     "긴급·일시적으로 돌봄이 필요한 시민",
     "기준중위소득 100% 이하 가구는 비용 전액 지원. 1인 연간 이용 한도 180만 원",
     "자치구·동주민센터(추정)", "미확인", "중구 돌봄SOS 연락처 미확인", "검토", "S21;S22", "확인",
     "신청처는 추정. 100% 초과 가구의 본인부담 기준은 미확인"],
]

# ---------------------------------------------------------------- 06 정책 요건
req_header = ["policy_key", "group_id", "group_logic", "priority_rank", "req_code",
              "operator", "value", "unit", "text", "source_ids", "certainty"]
req_rows = []


def senior_priority(pk, src="S01"):
    return [
        [pk, "G1", "ANY", "1", "LIVELIHOOD_REJECTED_ALONE_NO_SUPPORTER", "eq", "true", "",
         "생계급여 기준 부적합으로 탈락한 생활이 어려운 독거 어르신, 실제 부양가족 없음", src, "확인"],
        [pk, "G1", "ANY", "2", "BASIC_RECIPIENT_NO_SUPPORTER", "eq", "true", "",
         "기준중위소득 48% 이하(기초생활수급), 실제 부양가족 없음", src, "확인"],
        [pk, "G1", "ANY", "3", "NEAR_POOR_NO_SUPPORTER", "eq", "true", "",
         "기준중위소득 50% 이하(차상위), 실제 부양가족 없음", src, "확인"],
        [pk, "G1", "ANY", "4", "DISTRICT_HEAD_APPROVED", "eq", "true", "",
         "구청장이 인정하는 결식 우려 어르신", src, "확인"],
    ]


req_rows += [
    ["SEOUL_SENIOR_DINING", "G0", "ALL", "", "AGE", "gte", "60", "years", "만 60세 이상", "S01", "확인"],
    ["SEOUL_SENIOR_DINING", "G0", "ALL", "", "MEAL_SKIP_RISK", "eq", "true", "", "결식 우려", "S01", "확인"],
    ["SEOUL_SENIOR_DINING", "G0", "ALL", "", "RESIDENCE_SIGUNGU", "eq", "11140", "", "중구 거주(구별 수행)", "S01", "추정"],
] + senior_priority("SEOUL_SENIOR_DINING")

req_rows += [
    ["SEOUL_SENIOR_LUNCHBOX", "G0", "ALL", "", "AGE", "gte", "65", "years", "만 65세 이상", "S01", "확인"],
    ["SEOUL_SENIOR_LUNCHBOX", "G0", "ALL", "", "MOBILITY_IMPAIRED", "eq", "true", "", "거동불편", "S01", "확인"],
    ["SEOUL_SENIOR_LUNCHBOX", "G0", "ALL", "", "MEAL_SKIP_RISK", "eq", "true", "", "결식 우려", "S01", "확인"],
    ["SEOUL_SENIOR_LUNCHBOX", "G0", "ALL", "", "RESIDENCE_SIGUNGU", "eq", "11140", "", "중구 거주(구별 수행)", "S01", "추정"],
] + senior_priority("SEOUL_SENIOR_LUNCHBOX")

req_rows += [
    ["SEOUL_SENIOR_SIDEDISH", "G0", "ALL", "", "AGE", "gte", "65", "years", "만 65세 이상", "S01", "확인"],
    ["SEOUL_SENIOR_SIDEDISH", "G0", "ALL", "", "MOBILITY_IMPAIRED", "eq", "true", "", "거동불편", "S01", "확인"],
    ["SEOUL_SENIOR_SIDEDISH", "G0", "ALL", "", "CAN_COOK_AT_HOME", "eq", "true", "", "가정에서 조리 가능", "S01", "확인"],
] + senior_priority("SEOUL_SENIOR_SIDEDISH")

req_rows += [
    ["JUNGGU_CHILD_MEAL", "G0", "ALL", "", "AGE", "lt", "18", "years", "만 18세 미만", "S13", "확인"],
    ["JUNGGU_CHILD_MEAL", "G0", "ALL", "", "MEAL_SKIP_RISK", "eq", "true", "", "식사 해결이 곤란(결식 우려)", "S13", "확인"],
    ["JUNGGU_CHILD_MEAL", "G0", "ALL", "", "RESIDENCE_SIGUNGU", "eq", "11140", "", "주민등록 주소지 중구", "S13", "확인"],
    ["JUNGGU_CHILD_MEAL", "G1", "ANY", "", "BASIC_RECIPIENT_HOUSEHOLD", "eq", "true", "", "국민기초생활수급자 가구", "S13", "확인"],
    ["JUNGGU_CHILD_MEAL", "G1", "ANY", "", "NEAR_POOR_HOUSEHOLD", "eq", "true", "", "차상위계층", "S13", "확인"],
    ["JUNGGU_CHILD_MEAL", "G1", "ANY", "", "SINGLE_PARENT_SUPPORT", "eq", "true", "", "한부모가족지원법상 지원 대상", "S13", "확인"],
    ["JUNGGU_CHILD_MEAL", "G1", "ANY", "", "INCOME_RATIO", "lte", "60", "percent_of_median", "기준중위소득 60% 이하 가구", "S13;S14", "확인"],
    ["JUNGGU_CHILD_MEAL", "G1", "ANY", "", "GUARDIAN_WEAK", "eq", "true", "", "보호자 양육 능력이 미약해 결식이 우려되는 가구", "S13", "확인"],
    ["JUNGGU_CHILD_MEAL", "G1", "ANY", "", "RECOMMENDED", "eq", "true", "", "담임교사·관계 공무원 등이 추천(아동급식위원회 결정)", "S13;S14", "확인"],
]

req_rows += [
    ["JUNGGU_SENIOR_NUTRITION", "G0", "ALL", "", "AGE", "gte", "65", "years", "만 65세 이상", "S20", "확인"],
    ["JUNGGU_SENIOR_NUTRITION", "G0", "ALL", "", "RESIDENCE_SIGUNGU", "eq", "11140", "", "중구 거주", "S20", "확인"],
    ["JUNGGU_SENIOR_NUTRITION", "G1", "ANY", "", "BASIC_RECIPIENT_HOUSEHOLD", "eq", "true", "", "기초생활수급자", "S20", "확인"],
    ["JUNGGU_SENIOR_NUTRITION", "G1", "ANY", "", "NEAR_POOR_HOUSEHOLD", "eq", "true", "", "차상위", "S20", "확인"],
    ["JUNGGU_SENIOR_NUTRITION", "G1", "ANY", "", "BASIC_PENSION_RECIPIENT", "eq", "true", "", "기초연금 수급자", "S20", "확인"],
]

req_rows += [
    ["SEOUL_CARE_SOS", "G0", "ALL", "", "URGENT_CARE_NEED", "eq", "true", "", "긴급·일시적 돌봄 필요", "S21;S22", "확인"],
    ["SEOUL_CARE_SOS", "G0", "ALL", "", "RESIDENCE_SIDO", "eq", "11", "", "서울 거주", "S21", "추정"],
    ["SEOUL_CARE_SOS", "B1", "BENEFIT", "", "INCOME_RATIO", "lte", "100", "percent_of_median", "이 조건이면 비용 전액 지원(자격 조건 아님)", "S22", "확인"],
]

# ---------------------------------------------------------------- 07 식사 자원(지도·안내용)
res_header = ["resource_key", "name", "area", "count_note", "target", "how_to_use",
              "list_status", "source_ids", "note"]
res_rows = [
    ["JG-RES-01", "동행식당(쪽방 주민)", "남대문로5가 쪽방촌 주변(중구) 포함 5개 쪽방촌",
     "서울 전체 51개소(2026-04 기사). 2025 설 연휴 운영 기준 남대문권 4곳", "쪽방 주민",
     "쪽방 주민에게 식권 지급, 지정 식당에서 1일 1식", "개별 식당 목록 미확보",
     "S27;S28", "목록은 서울 열린데이터광장 '서울시 쪽방주민 동행식당 현황'(OA-23003)에서 내려받아야 함"],
    ["JG-RES-02", "동네나눔밥집", "중림동, 회현동, 명동",
     "21곳(중림동 10, 회현동 9, 명동 2, 2021-07 기사)", "지역 취약계층",
     "중림종합사회복지관이 중구 내 5인 이하 음식점을 선정", "개별 목록 미확보, 현재 운영 여부 미확인",
     "S29", "2020-04 시작. 1호점은 성요셉아파트 상가의 김밥집"],
    ["JG-RES-03", "꿈나무카드 가맹점", "서울 전역",
     "서울 소재 신한카드 가맹점(부적합 업소 제외)", "꿈나무카드 아동",
     "가맹점 조회 웹페이지 또는 '서울시꿈나무카드' 앱", "외부 조회로 대체(목록 적재 불필요)",
     "S17;S18;S19", "가맹점 조회: http://dreamtree.shinhancard.com/waf/opendatam"],
    ["JG-RES-04", "영양더하기 가맹점", "중구",
     "중구청 공지 파일", "영양더하기 카드 어르신", "가맹점에서 카드 결제 시 포인트 우선 차감",
     "중구청 공지(2026-07-09) 첨부 파일로 있음, 미적재", "S03;S20", "정책 포함이 결정되면 파일을 받아 적재"],
]

# ---------------------------------------------------------------- 08 표준데이터 중구 행
std_header = ["시설명", "소재지도로명주소", "소재지지번주소", "운영기관명", "전화번호", "급식장소",
              "급식대상", "급식시간", "급식요일", "운영시작일자", "운영종료일자", "위도", "경도",
              "데이터기준일자", "seed_decision"]
std_rows = [
    ["참좋은친구들", "서울특별시 중구 청파로427", "서울특별시 중구 중림동 128-109", "참좋은친구들", "",
     "1층식당", "노숙인", "중식(11:00~12:00)+석식(18:00~19:00)", "화+수+목+금+일", "2014-11-01",
     "2024-07-26", "", "", "2026-11-03", "제외(운영 종료)"],
]

# ---------------------------------------------------------------- 09 출처
src_header = ["source_id", "title", "publisher", "source_type", "url", "published_or_modified", "checked_on"]
S = [
    ("S01", "저소득 어르신 급식지원사업", "서울특별시 복지분야 누리집", "공식", "https://news.seoul.go.kr/welfare/archives/18172", "2026-03-23 수정"),
    ("S02", "주민맞춤형 복지시설", "서울 중구청", "공식", "https://junggu.seoul.kr/content.do?cmsid=16144", "표기 없음"),
    ("S03", "어르신장애인복지과 부서안내(담당업무·공지)", "서울 중구청", "공식", "https://www.junggu.seoul.kr/content.do?cmsid=14461", "공지 최신 2026-11-03"),
    ("S04", "도시락 배달로 이어가는 봉사자의 삶(신당종합사회복지관)", "브라보마이라이프", "언론", "https://bravo.etoday.co.kr/view/atc_view/16034", "2025-02-03"),
    ("S05", "중구시설관리공단, 취약계층 어르신 대상 도시락 배달 봉사", "시정일보", "언론", "https://www.sijung.co.kr/news/articleView.html?idxno=442883", "2026-12 초"),
    ("S06", "[중림종합사회복지관] 도시락 배달 봉사자 모집", "사회복지자원봉사인증관리(VMS)", "기관", "https://vms.or.kr/partspace/recruitView.do?seq=351980", "2020-02-19"),
    ("S07", "중구, 지역복지 성과공유회 개최", "시정일보", "언론", "https://www.sijung.co.kr/news/articleView.html?idxno=410975", "2025-04경"),
    ("S08", "노인종합복지관 현황", "서울특별시 복지분야 누리집", "공식", "https://news.seoul.go.kr/welfare/archives/48510", "표기 확인 못 함"),
    ("S09", "노인일자리 및 어르신 사회활동 지원사업", "서울 중구청", "공식", "https://junggu.seoul.kr/content.do?cmsid=16685", "표기 없음"),
    ("S10", "전국무료급식소표준데이터(그리드 조회: 소재지도로명주소 '서울특별시 중구')", "공공데이터포털", "공식", "https://www.data.go.kr/data/15013107/standard.do", "2026-06-22 수정"),
    ("S11", "최강 한파 녹인 따뜻한 한 끼 나눔(명동밥집)", "뉴시스", "언론", "https://www.newsis.com/view/NISX20260121_0003485256", "2026-01-21"),
    ("S12", "하루 650명~750명이 먹고 갔다...노숙자 '명동밥집'", "뉴시스", "언론", "https://www.newsis.com/view/NISX20210923_0001591509", "2021-09-25"),
    ("S13", "결식아동 급식비 지원", "서울 중구청", "공식", "https://www.junggu.seoul.kr/content.do?cid=1482972676&cmsid=17031&mode=view", "표기 없음"),
    ("S14", "아동급식지원", "서울특별시 복지분야 누리집", "공식", "https://news.seoul.go.kr/welfare/?p=101447", "2026-03-09 수정"),
    ("S15", "서울 중구 아동급식 지원기준 확대(중구 공지 2026-10-13 재구성)", "육아크루", "기타", "https://www.yugacrew.com/crewletter/seoul-jung-gu-child-meal-support-expansion-2026", "2026-10"),
    ("S16", "아동급식카드 온라인 전용관 보도자료(2026 단가 10,000원)", "서울특별시", "공식", "https://www.seoul.go.kr/news/news_report.do?nttNo=458235", "2026-05-19 등록"),
    ("S17", "아동급식카드 사용처 13만여 모든 식당으로 확대", "서울특별시 복지분야 누리집", "공식", "https://news.seoul.go.kr/welfare/?p=531629", "2021-04-28 수정"),
    ("S18", "서울시 '꿈나무카드' 가맹점 조회", "서울특별시 복지분야 누리집", "공식", "https://news.seoul.go.kr/welfare/?p=512365", "2026-03-09 수정"),
    ("S19", "서울시 아동급식카드, 배달앱에서도 쓴다", "서울특별시", "공식", "https://www.seoul.go.kr/news/news_report.do?nttNo=468570", "2026-10-21 등록"),
    ("S20", "어르신 영양더하기 사업", "서울 중구청", "공식", "https://www.junggu.seoul.kr/content.do?cmsid=14386&sf_text4=G", "표기 없음"),
    ("S21", "서울시, 올해 돌봄SOS에 예산 361억 투입한다", "서울특별시", "공식", "https://www.seoul.go.kr/news/news_report.do?nttNo=452455", "2026-02-19 등록"),
    ("S22", "'돌봄SOS'로 급할 때도 안심! 통합돌봄 서비스 강화", "내 손안에 서울", "공식", "https://mediahub.seoul.go.kr/archives/2017185", "2026-02-19"),
    ("S23", "행정동 코드표", "서울시 상권분석서비스(골목상권)", "공식", "https://golmok.seoul.go.kr/images/adstrd_code.pdf", "표기 없음"),
    ("S24", "2027년도 월력요항 발표", "정책브리핑(우주항공청)", "공식", "https://m.korea.kr/briefing/pressReleaseView.do?newsId=156768474", "2026-06-29"),
    ("S25", "2027년 월력요항 보도(설 연휴 2월 6~9일)", "디지털타임스", "언론", "https://www.dt.co.kr/article/12070046", "2026-06-29"),
    ("S26", "관공서의 공휴일에 관한 규정", "국가법령정보센터", "공식", "https://www.law.go.kr/법령/관공서의공휴일에관한규정", "법령"),
    ("S27", "동행식당·동행목욕탕 2025년 운영", "서울특별시 복지분야 누리집", "공식", "https://news.seoul.go.kr/welfare/archives/567435", "2025-01"),
    ("S28", "따뜻한 한 끼 짓는 '동행식당' 부부 이야기", "내 손안에 서울", "공식", "https://mediahub.seoul.go.kr/archives/2017683", "2026-04-03"),
    ("S29", "끼니 걱정 덜어주는 '동네나눔밥집'을 찾아라", "내 손안에 서울(시민기자)", "공식", "https://mediahub.seoul.go.kr/archives/2002372", "2021-07-30"),
    ("S30", "국토교통부_지오코더 API", "공공데이터포털", "공식", "https://www.data.go.kr/data/15101106/openapi.do", "표기 없음"),
    ("S31", "카카오맵 API 이해하기", "카카오디벨로퍼스", "기타", "https://developers.kakao.com/docs/ko/kakaomap/common", "표기 없음"),
    ("S32", "저소득 어르신 급식지원사업(동대문구)", "동대문구청", "공식", "https://www.ddm.go.kr/www/contents.do?key=4025", "표기 없음"),
    ("S33", "저소득 어르신 급식지원사업(강서구, 경로식당 일요일 제외)", "강서구청", "공식", "https://www.gangseo.seoul.kr/welfare/wel030405", "표기 없음"),
    ("S34", "'서울밥상' 본격 시작", "서울특별시 복지분야 누리집", "공식", "https://news.seoul.go.kr/welfare/archives/569527", "2025-04-15 수정"),
]
src_rows = [[a, b, c, d, e, f, CHECKED] for a, b, c, d, e, f in S]

os.makedirs(OUT, exist_ok=True)
write("01_admin_dongs.csv", dong_header, dong_rows)
write("02_holidays.csv", hol_header, hol_rows)
write("03_institutions.csv", inst_header, inst_rows)
write("04_institution_services.csv", svc_header, svc_rows)
write("05_policies.csv", pol_header, pol_rows)
write("06_policy_requirements.csv", req_header, req_rows)
write("07_meal_resources.csv", res_header, res_rows)
write("08_standard_data_junggu_rows.csv", std_header, std_rows)
write("09_sources.csv", src_header, src_rows)
