# 든든한끼 위험 지수 모듈 구현 명세 (v5.3)

- 이 문서와 `DeundeunHankki_Risk_Data.json`(같은 폴더)이 AI 위험 지수 모듈의 원문이다. 코어 저장소에서 **STEP 7**로 구현한다(`steps/STEP7_위험지수_모듈.md`).
- 원본: 정연호 님 "든든한끼 위험 예측 모델 구현 명세"(2026-12-19). 계수·산식·가상 사례는 원본 그대로다. 이 판에서는 코어 저장소에 맞게 파일 위치, 시험 명령, 요인 문구를 하나로 정했다.
- 2026-12-19 확인: 이전 v4 모듈과 계수가 같고, 가상 12가구 84개 날짜의 점수가 모두 같다. §5 재학습 지표도 그대로 재현된다.

## 1. 범위와 파일
| 파일 | 내용 |
|---|---|
| `app/ai/__init__.py` | 이 모듈의 **유일한** 코드 파일. 공개 함수 3개와 내부 도우미 |
| `DeundeunHankki_Risk_Data.json` (저장소 루트) | 이 폴더의 같은 파일을 복사한 것(`01_SETUP.md` §4.5). 런타임은 `adult_model`만 읽는다 |
| `tests/test_risk_model.py` | `unittest`로 쓴 단독 시험. DB·FastAPI·pytest를 import하지 않는다 |

- Python 3.11 이상, **표준 라이브러리만** 쓴다(`json`, `math`, `datetime`, `pathlib`, `asyncio`, `logging`, `time`, `copy`).
- 이 모듈은 DB를 열지 않고, 네트워크를 쓰지 않고, 결과를 저장하지 않는다.
- JSON의 `survey`는 §5 재학습에만 쓴다. 런타임 코드는 `survey`를 읽지 않는다.

| JSON 키 | 쓰는 곳 |
|---|---|
| `adult_model.intercept`, `adult_model.features` | 성인 절편과 변수별 범주 계수(범주 키는 문자열 `"1"`~) |
| `fixtures[]` | `case_id`, `risk_input`, `days`, `expected_scores`를 가진 가상 사례 12개(시험) |
| `survey` | 성인 재학습·평가용 2024·2025 자료(§5) |

## 2. 공개 함수
| 함수 | 계약 |
|---|---|
| `initialize_risk_model(model_path=None) -> bool` | 서버 시작 때 워커당 1번 부른다. `model_path`가 None이면 `Path(__file__).resolve().parents[2] / "DeundeunHankki_Risk_Data.json"`(저장소 루트). 파일의 최상위에 `adult_model` 키가 있으면 그 객체를, 없으면 최상위 객체 자체를 계수 객체로 읽는다. 계수 객체는 `intercept`와 `features.age_band["1"~"6"]`, `features.household_size_band["1"~"3"]`, `features.self_rated_health["1"~"5"]`가 모두 있고 모두 유한한 수여야 한다. 맞으면 모듈 전역 캐시에 넣고 `True`. 파일이 없거나, JSON이 깨졌거나, 키가 빠졌거나, 수가 아니거나 유한하지 않으면 캐시를 비우고(`None`) `False`. 부를 때마다 파일을 다시 읽는다. 예외를 밖으로 내지 않는다 |
| `predict_week_risk(risk_input, days) -> dict \| None` | 가구 한 곳의 날짜별 지수를 동기로 계산한다. 예측 중에는 파일을 열지 않는다. `risk_input`이 dict가 아니거나 `days`가 list가 아니면 None. 모델 종류를 모르면 None. 유효한 날짜가 하나도 없으면 None. 입력 dict와 list를 바꾸지 않는다 |
| `async predict_week_for_display(risk_input, days) -> dict` | 화면 응답용. §3.5의 300ms 대체 동작을 한다. 예외를 밖으로 내지 않는다 |

### 2.1 가구 입력 `risk_input`
코어가 `v_household_risk_inputs` 한 행의 11칸을 dict로 넘긴다. SQL NULL은 `None`이다.

| 칸 | 쓰는 곳 | 유효한 값 |
|---|---|---|
| `risk_model_type` | 분기 | `"ADULT"` 또는 `"CHILD"`. 그 밖이면 `predict_week_risk`는 None |
| `age_band` | 성인 | int 1~6 (18~29, 30대, 40대, 50대, 60대, 70세 이상) |
| `household_size_band` | 성인 | int 1~3 (1명, 2명, 3명 이상) |
| `self_rated_health` | 성인 | int 1~5 (매우 나쁨 ~ 매우 좋음) |
| `adult_model_eligible` | 성인 | `True`일 때만 유효 |
| `income_band` | 아동 | int 1~5 (세전 월평균 200만 원 미만, 200만~350만 원 미만, 350만~500만 원 미만, 500만~700만 원 미만, 700만 원 이상) |
| `household_size` | 아동 | int 1 이상(소득 1·2구간일 때만 쓴다) |
| `household_id`, `age`, `household_size_band`(아동), `voucher_balance`, `sos_active` | 쓰지 않는다 | 점수를 바꾸지 않는다 |

- "int"는 `type(v) is int`다. `bool`, 문자열(`"3"`), 실수, 범위 밖 값, `None`은 모두 "확인되지 않은 값"이다.
- 성인 소득(`income_band`)이 None이어도 성인 모델은 막히지 않는다.

### 2.2 일정 입력 `days`
- 날짜당 한 행. 코어는 오늘~오늘+6의 7행을 보낸다. 행 칸: `date`, `covered`, `shortage`, `planned`, `pending`, `slots`. 계산에는 `date`와 `slots`만 쓴다.
- `date`는 `datetime.date`(정확히 `type(v) is date`) 또는 `date.fromisoformat(v).isoformat() == v`인 `YYYY-MM-DD` 문자열. 그 밖의 날짜(`"2026-12-2"`, `datetime`, None 등)는 그 행을 건너뛴다. 행이 dict가 아니어도 건너뛴다.
- 같은 날짜가 두 번 오면 뒤의 행으로 계산한 값이 남는다(코어는 보내지 않는다).
- `slots[]`의 `meal_slot`과 `slot_state`만 쓴다. `need`, `service_type`, `status`는 쓰지 않는다. dict가 아닌 칸은 건너뛴다.

### 2.3 반환
```python
{"2026-12-22": {"baseline_risk": 6, "projected_risk": 37, "factors": ["연령대·가구원 수·주관적 건강 상태 반영", "점심 식사 미확보"]}, ...}
```
- 키는 `YYYY-MM-DD` 문자열, 유효한 입력 날짜마다 하나. 값은 정확히 세 칸.
- `baseline_risk`, `projected_risk`: 0~100 정수 또는 None. 0은 유효한 값이다.
- `factors`: 한국어 문자열 list 또는 None(빈 list는 None으로 준다).

## 3. 계산 규칙

### 3.1 성인 기본 지수 B
1. 확인 순서(앞에서 걸리면 B=None, 요인은 그 한 줄):
   1. `age_band`, `household_size_band`, `self_rated_health` 중 유효하지 않은 칸이 있으면 → `"{이름들} 확인 필요"`. 이름은 이 순서로 `연령대`, `가구원 수 구간`, `주관적 건강 상태`이고 `", "`로 잇는다(예: `"주관적 건강 상태 확인 필요"`, `"연령대, 주관적 건강 상태 확인 필요"`).
   2. `adult_model_eligible is not True` → `"성인 모델 적용 여부 확인 필요"`.
   3. 계수 캐시가 비어 있음(초기화 안 됨·실패) → `"성인 위험도 계산 준비 중"`.
2. `z = intercept + coef.age_band[str(age_band)] + coef.household_size_band[str(band)] + coef.self_rated_health[str(health)]`.
3. `B = 100 × sigmoid(z)`. 큰 절댓값에서도 넘치지 않게: `z >= 0`이면 `100 / (1 + exp(-z))`, 아니면 `e = exp(z)`, `100 * e / (1 + e)`.
4. 요인: `"연령대·가구원 수·주관적 건강 상태 반영"`.

### 3.2 아동 기본 지수 B (성인 계수 로드와 무관)
1. `income_band`가 유효하지 않으면 B=None, 요인 `"가구 소득 구간 확인 필요"`.
2. 기본 배점: 1구간 40, 2구간 30, 3구간 20, 4구간 10, 5구간 0. 요인 `"가구 소득 구간 반영"`.
3. 1·2구간이면 `household_size`를 본다. 유효하지 않으면 B=None, 요인은 `"가구원 수 확인 필요"` 한 줄(앞의 "반영" 요인은 버린다). 유효하면 1~2인 +0, 3인 +10, 4인 이상 +20을 더하고 요인 `"가구원 수 보정 반영"`을 덧붙인다.
4. 3~5구간이면 인원 보정 0, 가구원 수를 보지 않는다.

### 3.3 일별 끼니 공백 G
1. 그날 `slots`에서 `meal_slot`이 `LUNCH`·`DINNER`인 칸만 모은다. 아침은 보지 않는다.
2. 점심·저녁 각각:
   - 칸이 정확히 하나이고 `slot_state`가 `COVERED_SELF`·`COVERED_SERVICE` → 확보.
   - 칸이 정확히 하나이고 `slot_state`가 `PENDING`·`PLANNED`·`GAP` → 미확보, 요인 `"점심 식사 미확보"`/`"저녁 식사 미확보"`.
   - 칸이 없거나, 둘 이상이거나, `slot_state`가 위 다섯 값이 아님 → 모름, 요인 `"점심 일정 확인 필요"`/`"저녁 일정 확인 필요"`.
3. 둘 중 하나라도 모름이면 그날 G=None. 아니면 `G = 100 × 미확보 수 ÷ 2`.
4. 요인은 점심 → 저녁 순서.

### 3.4 최종 지수 P와 반올림
- 성인 `P = 0.30 × B + 0.70 × G`, 아동 `P = 0.20 × B + 0.80 × G`.
- B나 G가 None이면 P=None. G만 None이면 B는 그대로 준다.
- 안에서는 실수로 계산하고, 반환 직전에 B와 P를 **각각** Python `round()`로 정수로 만든다. P는 반올림하지 않은 B로 계산한다.
- 날짜별 `factors` = 기본 지수 요인 + 그날 끼니 요인. 비면 None.

### 3.5 화면용 대체 응답 `predict_week_for_display`
1. 입력 `days`의 유효한 날짜마다 `{"baseline_risk": None, "projected_risk": None, "factors": None}`를 먼저 만든다(§2.2 규칙). 유효한 날짜가 없으면 빈 dict를 바로 돌려준다.
2. `async with asyncio.timeout(0.300):` 안에서 `await asyncio.to_thread(predict_week_risk, risk_input, days)`. 이벤트 루프를 막지 않는다.
3. 예외(시간 초과 포함)가 나면 1의 dict를 그대로 돌려주고, 로그(`logging.getLogger("app.ai")`, WARNING)에 `"meal risk unavailable: error_type=%s elapsed_ms=%.1f"`만 남긴다. 입력 값·가구 번호는 로그에 남기지 않는다.
4. 결과가 dict면 1의 각 날짜에 결과의 같은 날짜 값(세 칸)을 옮긴다. 결과에 없는 날짜는 None 그대로 둔다. 결과가 None이면 전부 None 그대로.
- 300ms를 넘겨도 이미 시작한 스레드 계산은 잠시 더 돌 수 있다. 늦게 끝난 결과는 그 응답에 반영하지 않는다.
- 300ms는 모듈 상수 `_DEADLINE_SECONDS = 0.300`이다. 코어의 `AI_TIMEOUT_MS = 300`과 같은 값이다. 바꾸려면 두 곳을 같이 바꾼다.

## 4. 시험 (`tests/test_risk_model.py`)
- `unittest.TestCase`로 쓴다. pytest·DB·`tests.helpers`를 import하지 않는다(`pytest -q` 전체 실행에서도 함께 돈다).
- 단독 실행: 저장소 루트에서 `python -S -m unittest -v tests.test_risk_model`. 모두 통과해야 한다.
- 각 시험 클래스의 `setUp`에서 `initialize_risk_model()`(기본 경로)을 부르고, 초기화를 실패시키는 시험은 `tearDown`에서 기본 경로로 다시 초기화한다. 그래야 같은 프로세스의 다른 시험(코어 pytest)에 영향을 주지 않는다.
- JSON은 `Path(__file__).resolve().parents[1] / "DeundeunHankki_Risk_Data.json"`에서 읽는다. 시험 코드에 기대값을 다시 적지 않고 `fixtures`를 순회한다.

| # | 하는 일 | 확인 |
|---|---|---|
| R01 | `initialize_risk_model()` / 계수 객체만 담은 임시 JSON 경로 / 없는 경로 / `self_rated_health`에서 `"5"`를 뺀 JSON / 절편이 `"NaN"`인 JSON(`json.dumps(float("nan"))`) | `True` / `True` / `False` / `False` / `False` |
| R02 | `fixtures` 12개를 차례로 `predict_week_risk(risk_input, days)` | 반환 키 집합 == `expected_scores` 키 집합. 84개 날짜 모두 `(baseline_risk, projected_risk)`가 기대값과 같음. 각 날짜 값의 키가 정확히 세 칸. `factors`는 None이거나 비어 있지 않은 str list |
| R03 | 이름으로 찾은 사례 | `adult_income_unknown_pending`·`_approved`·`_cancelled_gap`의 2026-12-22: B 6, P `37 → 2 → 37`, 다른 날짜 P 2. `adult_partial_schedule` 2026-12-23: P None, B 6. `adult_health_unknown`: 모든 날짜 B·P None, 첫 요인 `"주관적 건강 상태 확인 필요"`. `child_verified_zero_voucher`와 `child_unknown_voucher` 첫날 둘 다 `30/46`. `child_zero_is_score`: `0/0`(0을 None으로 바꾸지 않음) |
| R04 | 입력 처리 | 호출 전후 `copy.deepcopy`로 비교한 `risk_input`·`days`가 같음. `risk_model_type="OTHER"` → None. 날짜가 모두 `"2026-12-2"`·None → None. 한 행만 잘못된 날짜면 그 날짜만 빠짐. `age_band=True`·`"3"` → 그 사례 B None. `date(2026, 12, 22)` 객체 날짜도 `"2026-12-22"` 키 |
| R05 | 화면 어댑터(`asyncio.run`) | 정상: `predict_week_risk`와 같은 값. 일부 날짜만 결과에 있음: 빠진 날짜만 세 칸 None. `predict_week_risk`를 None을 돌려주게 / 예외를 내게 바꿈: 모든 날짜 세 칸 None. 0.6초 걸리게 바꿈: 0.45초 안에 돌아오고 모든 날짜 None(바꿔 끼우기는 `unittest.mock.patch("app.ai.predict_week_risk", …)`) |
| R06 | R05의 예외·시간 초과 때 `assertLogs("app.ai", "WARNING")` | 로그 한 줄에 `error_type=`과 `elapsed_ms=`가 있고, `household_id` 값이나 입력 칸 이름이 없음 |
| R07 | 존재하지 않는 경로로 초기화한 뒤 성인 사례와 아동 사례 계산 | 성인 B None, 요인 `"성인 위험도 계산 준비 중"`. 아동은 정상 값(`child_verified_zero_voucher` 첫날 `30/46`). `tearDown`에서 다시 초기화 |

## 5. 요청받았을 때만: 성인 계수 재학습
- 서비스 코드에 넣지 않는다. 구현 요청이 있을 때만 저장소 루트에 `train_adult.py`를 만들고 `python train_adult.py --output adult_model_rebuilt.json`으로 실행한다. 이 작업만 NumPy·SciPy·scikit-learn이 필요하다(검증 판: NumPy 2.3.5, SciPy 1.17.0, scikit-learn 1.8.0, threadpoolctl 3.6.0, joblib 1.5.3). 서버의 `requirements.txt`에는 넣지 않는다.
- `survey.2024.rows`, `survey.2025.rows`의 열 순서는 `household_group`, `age_band`, `household_size_band`, `self_rated_health`, `outcome`, `survey_weight`. 2024년은 3,435명·2,000가구·양성 382명, 2025년은 3,024명·2,000가구·양성 392명. 양성은 최근 1년간 식사량이 가끔 또는 자주 부족했다는 응답이다. 두 연도의 행 순서를 유지한다.
- 학습은 2024만. 입력은 `age_band`, `household_size_band`, `self_rated_health` 순서. `OneHotEncoder(drop=None, handle_unknown="ignore", sparse_output=False)`와 L2 `LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000)`.
- `StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=2026)`로 가구가 학습·검증에 겹치지 않게 나눈다. 폴드마다 인코더와 모델을 새로 적합하고, 검증 행 결과를 원래 순서에 모아 OOF AP·ROC-AUC를 계산한다. 최종 모형은 2024 전체로 적합한다.
- 2025는 평가 전용. 조사 가중치는 가중 AP에서만 쓴다. 상위 303명은 `numpy.random.default_rng(2026).permutation(n)` 순서에서 점수 내림차순 안정 정렬로 구한다.
- 기대값: 2024 OOF AP 0.1620·ROC-AUC 0.5879, 2025 AP 0.2110·ROC-AUC 0.6171·가중 AP 0.1617, 상위 303명 중 양성 79명.
- 출력 JSON은 `adult_model`과 같은 구조. 90개 입력 조합에서 학습기 확률과 새 JSON으로 계산한 확률의 차이 ≤ `1e-12`, 배포 계수와 재학습 계수의 차이 ≤ `1e-6`.

## 6. 출처
성인 자료는 서울특별시 「서울시민먹거리조사」 2024·2025 마이크로데이터 발췌(공공누리 제1유형, 출처표시). [서울 열린데이터광장](https://data.seoul.go.kr/dataList/OA-22263/F/1/datasetView.do). 성인 지수의 근거는 과거 식사량 부족 응답이고, 아동 사례와 일정은 가상 검증 자료다. 실제 수혜자 정보는 없다.
