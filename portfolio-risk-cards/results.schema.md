# results.json 형식

`render.py`가 읽는 파일입니다. 퍼센트 값은 모두 **% 단위 숫자**로 적습니다(37.3%는 `37.3`). 날짜는 `YYYY-MM-DD`입니다.
종목 수는 정해져 있지 않습니다. 카드 1은 2개 이상, 나머지는 1개 이상이면 그려집니다. 전체 예시는 `example-results.json`에 있습니다.

## 최상위

| 키 | 필수 | 뜻 |
|---|---|---|
| `note` | 아니요 | 카드 아래 한 줄. 없으면 "과거 가격으로 계산한 결과 · 투자 권유 아님 · 예측 아님" |
| `account_krw` | 아니요 | 계좌 금액(원). 있으면 카드 2에 원화 손실 열(만 원 단위)이 생깁니다 |
| `names` | 아니요 | 종목 코드 → 이름. 카드 5 상단 알약에 씁니다. 예: `{"TSLA": "테슬라"}` |
| `diversification` | 예 | 카드 1 |
| `forward_risk` | 예 | 카드 2 |
| `historical_risk` | 예 | 카드 3 |
| `volatility` | 예 | 카드 4 |
| `rebalancing` | 예 | 카드 5 |

각 카드 항목에 `note`를 넣으면 그 카드만 아래 한 줄이 바뀝니다.

`period`는 `{"start": "2024-04-03", "end": "2025-04-02", "days": 251}` 모양이고 `days`는 빼도 됩니다.

## 카드 1 `diversification` (종목별 위험 기여도)

| 키 | 뜻 |
|---|---|
| `period` | 하루 등락을 잰 기간 |
| `rows[].ticker` | 종목 코드 |
| `rows[].weight` | 투자 비중(%) |
| `rows[].risk_share` | 위험 기여도(%), 합이 100 |

위험 기여도 상위 2개의 비중 합과 기여도 합은 `render.py`가 더해서 보여 줍니다.

## 카드 2 `forward_risk` (하루 VaR)

| 키 | 뜻 |
|---|---|
| `period` | 기간 |
| `confidence` | 신뢰 수준, 기본 95 |
| `var_normal` | 정규분포 방식 VaR(계좌 대비 %, 음수) |
| `var_historical` | 과거 등락 방식 VaR(계좌 대비 %, 음수) |
| `big_day` | 선택. `{"date", "change", "label"}` 크게 빠진 하루와 설명 한 줄(영어 권장). 있으면 "기준선의 N배"를 보여 줍니다 |

## 카드 3 `historical_risk` (종목별 최대 낙폭)

| 키 | 뜻 |
|---|---|
| `period` | 가격 파일 기간 |
| `rows[].ticker` | 종목 코드 |
| `rows[].peak` / `rows[].trough` | 고점 날짜 / 저점 날짜 |
| `rows[].max_drawdown` | 최대 낙폭(%, 음수) |
| `rows[].recovered` | 고점 회복 날짜. 기간 안에 회복하지 못했으면 `null` |

낙폭이 가장 큰 종목으로 본전까지 필요한 상승률과 회복 일수를 계산해 위쪽에 보여 줍니다.

## 카드 4 `volatility` (평소 대 최근 변동성)

| 키 | 뜻 |
|---|---|
| `base` | 평소 구간. `{"start", "end", "days", "std"}`, `std`는 하루 등락 표준편차(%) |
| `recent` | 최근 구간. 같은 모양 |
| `notes` | 선택. 오른쪽 아래 설명 최대 2줄 |

## 카드 5 `rebalancing` (처음 비중 대 지금 비중)

| 키 | 뜻 |
|---|---|
| `start` / `asof` | 처음 날짜 / 비중을 본 날짜 |
| `rows[].ticker` | 종목 코드 |
| `rows[].start_weight` | 처음 비중(%) |
| `rows[].weight` | 지금 비중(%), 합이 100 |
