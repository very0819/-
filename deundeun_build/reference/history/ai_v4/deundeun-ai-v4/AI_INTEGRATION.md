# 코어 백엔드에 연결하는 방법

`app/ai/`에는 가구 한 행과 7일 일정만 받아 날짜별 결과를 계산하는 코드가 있습니다. 계산 기본안은 이번 전달 내용을 바탕으로 작성했습니다. 명세 v4 §8.19 원문을 받으면 특히 날짜별 산식과 카드 계획 식별 조건을 대조해 주세요.

## 1. 서버 시작 시 모델 로드

기존 FastAPI lifespan에서 `initialize_risk_model()`을 워커당 한 번 호출합니다. 반환값이 `False`이면 성인 기본 점수는 미산출로 표시됩니다. 기존 서버의 오류 로그에는 모델 초기화 실패만 남깁니다. 아동 산식은 성인 계수 파일 없이 동작합니다.

```python
from app.ai import initialize_risk_model

initialize_risk_model()
```

## 2. 홈·일정 응답에 날짜별 결과 병합

기존 권한 검사와 가구 조회가 끝난 뒤 `v_household_risk_inputs`의 행 전체를 `dict`로 넘깁니다. 기존 공용 일정 집계에서 얻은 7일치 `days`에는 날짜와 `slots`가 있어야 합니다. 조회 결과의 `None`은 Python `None`으로 유지합니다.

```python
from app.ai import predict_week_for_display

fields_by_date = await predict_week_for_display(risk_input, days)
for day in days:
    day.update(fields_by_date.get(str(day["date"]), {}))
```

홈에서 날짜별 응답 일부만 노출한다면 동일하게 계산한 뒤 기존 홈 응답이 요구하는 날짜 행에 결과를 병합합니다. 이 호출을 관제 목록, 승인, SOS 경로에 등록하지 않습니다. 스레드에서 실행하는 예측은 화면 응답을 최대 300ms 동안 기다립니다. 이미 시작된 순수 계산은 초과 후에도 짧게 실행될 수 있으며, 늦게 도착한 결과는 그 응답에 반영되지 않습니다.

## 3. DB와 실제 API에서 확인할 항목

- `db/check_v4_risk_inputs.sql`로 11개 컬럼을 점검합니다. 실제 뷰에서 성인 소득 미확인이 플래그를 막는지, 카드 잔액과 가구원 수의 미확인 값을 보존하는지도 확인합니다.
- 홈과 일정 두 경로로 호출해 승인·취소 전후 날짜별 위험도와 타임아웃 시 응답을 확인합니다. 관제 미호출과 위험도 DB 열 미기록도 테스트 DB에서 확인합니다.
- `python -m unittest discover -s tests -v`는 모델과 화면 대체 응답을 DB 없이 검사합니다. 통합 FastAPI 소스와 운영 DB의 동작은 각 프로젝트 환경에서 별도로 검증해야 합니다.
