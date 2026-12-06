# aihf-01-yahoo: AI 헤지펀드를 무료 Yahoo 데이터와 Gemini 키로 실행하기

오픈소스 AI 헤지펀드 [virattt/ai-hedge-fund](https://github.com/virattt/ai-hedge-fund)(PyPI 이름 aihf 2.7.2)를
무료 데이터로 실행하는 FARFOLD 실행 파일입니다. 따라 하는 방법은 FARFOLD 가이드 "AI 헤지펀드 1편"에 있습니다.

aihf는 기본으로 Financial Datasets에서 데이터를 받고, 키 없이 실행하면 HTTP 402 오류로 멈춥니다.
`aihf_yahoo.py`는 그 데이터 연결만 Yahoo Finance(yfinance)로 바꿉니다. aihf 코드는 고치지 않습니다.

> 교육용 예제입니다. 투자 권유가 아니며, 결과는 과거 데이터로 만든 모의 결과입니다.

## 원본과 달라진 점

- 가격과 재무 자료를 Yahoo Finance 무료 데이터로 받습니다.
- `--set-key`로 Gemini 키를 저장합니다. 키는 화면에 보이지 않습니다.
- `--check`로 설치와 Yahoo 연결을 점검하고 기본 설정 파일을 만듭니다.
- 모델 이름과 키 이름을 실행 전에 확인하고, 문제가 있으면 한국어로 알려 줍니다.
- 한국어 Windows에서 생기는 `cp949` 오류를 피합니다.
- 실행이 끝나면 기간·수익률·SPY 비교·최대 낙폭·주문 수·분석가 의견을 한국어로 요약합니다.
- 분석가 다섯 명(버핏·멍거·그레이엄·린치·드러켄밀러)을 모두 쓰는 설정 `five-analysts.yaml`을 넣었습니다.
- `analyze` 명령으로 한 종목을 다섯 분석가에게 한 번씩 묻습니다.
- 분석가의 판단 근거를 한국어로 받습니다.
- Gemini를 부르기 전에 새 요청 수를 미리 알려 주고, 하루 한도 20회를 넘으면 계속할지 묻습니다.
- 결과 옆에 한국어 요약 JSON을 저장합니다.

## 설치 (Windows PowerShell 기준)

Python 3.12와 git이 필요합니다. 아래 명령은 Claude Code에 그대로 붙여 넣어도 됩니다.

```powershell
cd $HOME\Documents
git clone https://github.com/Farfold-ai/farfold-quantlab.git
cd farfold-quantlab\aihf-01-yahoo
py -3.12 -m pip install aihf==2.7.2 yfinance==1.8.0
py -3.12 aihf_yahoo.py --set-key
py -3.12 aihf_yahoo.py --check
```

- Gemini 키는 https://aistudio.google.com/apikey 에서 "Create API key"로 만듭니다.
- `--set-key`는 키를 물어봅니다. 키를 붙여 넣고 Enter를 누릅니다. 이 줄은 터미널에서 직접 실행합니다.
- `--check`의 마지막 줄에 `ok`가 나오면 준비가 끝난 것입니다.

## 한 종목 분석

```powershell
py -3.12 aihf_yahoo.py analyze NVDA
```

- 장이 끝난 가장 최근 거래일 기준으로, 분석가 다섯 명에게 한 번씩 묻습니다. Gemini 요청은 최대 5회입니다.
- 분석가마다 방향(긍정·중립·부정), 확신도, 한국어 판단 근거를 출력합니다.
- 다른 날짜는 `--date 2026-11-30`처럼 지정합니다.
- 결과는 `$HOME\.hedge-fund\research\analyze-NVDA-<날짜>.json`에 저장됩니다.
- 같은 명령을 다시 실행하면 저장해 둔 답을 읽으므로 Gemini 요청은 0회입니다. 실패한 분석가만 다시 묻습니다.

## 백테스트

```powershell
py -3.12 aihf_yahoo.py --model gemini-3.8-flash backtest five-analysts.yaml --universe NVDA --start 2026-09-01 --end 2026-12-04
```

`five-analysts.yaml`은 버핏·멍거·그레이엄·린치를 한 전략(매수만), 드러켄밀러를 다른 전략(매수·공매도)에 둡니다.
드러켄밀러가 부정 의견을 내면 그 전략 몫(전체의 1/5) 안에서 공매도 비중이 됩니다. 자세한 설명은 파일 첫머리 주석에 있습니다.
aihf 기본 설정(`$HOME\.hedge-fund\mandates\example.yaml`)은 분석가 세 명과 pead 모델을 씁니다.

LLM 없이 실적 발표 뒤 흐름(pead) 모델만 쓰려면 `earnings-drift.yaml`을 씁니다.

```powershell
py -3.12 aihf_yahoo.py backtest earnings-drift.yaml --universe AAPL,MSFT,NVDA --start 2026-06-01 --end 2026-11-30
```

## 모의투자

```powershell
py -3.12 aihf_yahoo.py --model gemini-3.8-flash paper create nv --mandate five-analysts.yaml --universe NVDA
py -3.12 aihf_yahoo.py --model gemini-3.8-flash paper tick nv
py -3.12 aihf_yahoo.py paper status nv
```

- `paper tick`은 하루에 한 번 실행합니다. 결정은 다음 거래일 종가에 체결됩니다.
- aihf가 안내하는 `aihf paper tick`, `aihf paper run` 명령은 Yahoo 연결을 거치지 않으니 쓰지 않습니다.

## 무료 키 한도

- 무료 등급의 `gemini-3.8-flash`는 하루 20회까지 부를 수 있습니다.
- 실행 전에 `[호출 미리 보기]` 줄이 새 요청 수를 알려 줍니다. 20회를 넘으면 계속할지 묻고, `--yes`를 붙이면 묻지 않습니다.
- 재무 자료가 바뀌지 않은 날은 저장해 둔 답을 다시 쓰므로, 종목 1개·3개월 백테스트는 새 호출이 몇 번뿐입니다.
- 한도를 넘으면 그 의견은 기권으로 처리됩니다. 다음 날 같은 명령을 다시 실행하면 기권한 의견만 다시 요청합니다.
- 무료 등급 입력은 Google이 제품 개선에 쓸 수 있으므로 개인정보는 넣지 않습니다.

## 한계

- **시점 근사:** Yahoo 재무제표에는 공시일이 없어, 분기 자료는 기간 말 45일 뒤, 연간 자료는 60일 뒤에 공개된 것으로 봅니다. Yahoo는 정정된 숫자를 보여 주므로 과거에 몰랐던 값이 섞일 수 있습니다.
- **짧은 재무 이력:** Yahoo 분기 재무제표는 약 5분기라 오래된 기간은 연간 자료로 채웁니다. 공개된 기간이 4개보다 적은 날짜에서는 분석가가 기권합니다.
- **가격:** 분할·배당을 반영한 수정주가입니다. 나중에 다시 받으면 과거 값이 조금 바뀔 수 있습니다.
- **지원하지 않는 기능:** 뉴스, 내부자 거래, 종목 자동 선정(`universe:` 규칙), 분 단위 펀드, 실시간 시세.
- **데이터 이용 조건:** Yahoo Finance 데이터와 yfinance는 Yahoo 이용약관상 개인·비상업 용도입니다.
- **LLM 판단:** 분석가 의견은 언어 모델이 재무 표를 읽고 쓴 문장이며, 투자 판단 근거로 쓰지 않습니다.

## 라이선스

- 이 폴더의 코드: MIT License.
- aihf: MIT License, Copyright (c) 2024 Virat Singh. 원본 https://github.com/virattt/ai-hedge-fund
- 이 폴더에는 aihf 코드가 들어 있지 않습니다. `pip install aihf==2.7.2`로 설치한 패키지를 불러 씁니다.
