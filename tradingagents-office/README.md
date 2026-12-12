# AI 리서치 사무실

오픈소스 AI 리서치 엔진 [TradingAgents](https://github.com/TauricResearch/TradingAgents)를 OpenRouter 모델로 실행하고, 조사 과정을 픽셀 사무실로 보여 주는 비공식 로컬 앱입니다.
팀장이 일을 나누고, 네 담당이 자료를 찾아 보고하고, 팀장이 정리합니다.

- AI는 [OpenRouter](https://openrouter.ai)로 연결합니다. 화면에서 무료 모델을 골라 회의를 엽니다.
- 시세는 Yahoo Finance, 예측시장 확률은 Polymarket에서 받습니다. 시세 데이터 키는 필요 없습니다.
- 들어 있는 회의 기록은 키 없이 재생할 수 있습니다.

> 교육용 프로그램입니다. 투자 권유가 아니며 주문 기능이 없습니다. 등장인물은 AI 에이전트입니다.
> 회의 보고서는 AI 모델의 출력이며 틀릴 수 있고, FARFOLD의 종목 의견이 아닙니다. 예시 기록의 수치는 2026-12-12 실행 시점 값입니다.

![담당들이 책상에서 자료를 찾고 큰 화면에 차트가 나오는 사무실](docs/office.jpg)

## 설치

Git과 Node 22 이상이 필요합니다.

Windows (PowerShell)

```powershell
git clone https://github.com/Farfold-ai/farfold-quantlab.git
cd farfold-quantlab\tradingagents-office
powershell -ExecutionPolicy Bypass -File install.ps1
```

macOS · Linux

```bash
git clone https://github.com/Farfold-ai/farfold-quantlab.git
cd farfold-quantlab/tradingagents-office
bash install.sh
```

`farfold-quantlab`을 이미 받아 두었다면 `git clone` 대신 그 폴더에서 `git pull`을 실행합니다.

설치 스크립트는 TradingAgents v1.0.2를 이 폴더 안에 받고 필요한 패키지를 설치합니다. 키는 묻지 않습니다.
Windows 11에서 설치와 실행을 확인했습니다. `install.sh`는 아직 실제 macOS · Linux에서 확인하지 못했습니다.

## 회의 재생하기 (키 없이)

```bash
node server.mjs
```

브라우저에서 http://127.0.0.1:3340 을 열고 오른쪽 위의 **▶ 재생**을 누릅니다.
2026-12-12에 무료 모델 Nemotron 3 Ultra로 실제 실행한 NVDA 회의가 나옵니다. 보고서는 AI가 쓴 그대로이며 틀린 부분도 고치지 않았습니다.
파일 크기를 줄이려고 화면에 쓰지 않는 이벤트(모델의 생각 과정, 담당별 글자 조각)만 뺐습니다.

## 내 질문으로 회의 열기

1. https://openrouter.ai/keys 에서 키를 만듭니다.
2. 이 폴더의 `.env` 파일을 열어 `OPENROUTER_API_KEY=` 뒤에 붙여 넣습니다. 채팅창이나 깃허브에는 붙이지 않습니다.
3. `Ctrl+C`로 서버를 끄고 `node server.mjs`로 다시 켭니다.
4. 화면 아래에서 모델을 고르고 질문을 적은 뒤 **회의 시작**을 누릅니다.

```text
NVDA 연구 회의를 열어 줘. 기업, 퀀트, 거시, 위험 담당에게 한 번씩 맡기고, 시세로 확인되는 사실만 한국어로 짧게 정리해 줘.
```

이 질문은 모델을 30번 호출했고 3분 33초가 걸렸습니다. 끝난 회의는 내 컴퓨터의 `replays/`에 저장되어 다시 볼 수 있습니다.

### 무료로 쓸 수 있는 만큼

OpenRouter 무료 모델은 1분에 20번, 하루 50번까지 부를 수 있습니다. 위와 같은 회의라면 하루 한 번 정도입니다. 크레딧을 10달러 이상 산 계정은 하루 1,000번입니다.
무료 모델 목록과 한도는 바뀔 수 있습니다. 모델 이름 끝에 `:free`가 없으면 요금이 나갑니다. 이 화면의 목록에는 무료 모델만 나옵니다.
무료 모델 제공사는 입력한 내용을 저장하거나 학습에 쓸 수 있으니 개인정보는 넣지 않습니다.

## 누가 무엇을 하나

| 화면 | TradingAgents 에이전트 | 하는 일 |
|---|---|---|
| 팀장 폴디 | main | 일을 나누고 보고를 모아 정리 |
| 기업 폴디 | equity | 회사와 비교 기업의 시세 · 시가총액 |
| 퀀트 폴디 | quant | 수익률 · 변동성 · 최대 낙폭 · 이동평균 · 베타 |
| 거시 폴디 | macro | 지수 · 채권 · 달러 ETF 흐름, 예측시장 확률 |
| 위험 폴디 | risk | 큰 하락과 회복 기간, 반대 근거 |

원래 TradingAgents의 전문 에이전트는 Tauric 데이터 키가 있어야 나옵니다. 여기서는 같은 이름의 에이전트 네 명을 Yahoo 시세와 Polymarket만 쓰도록 다시 썼습니다(`ta-home/agents/`). 그래서 재무제표와 뉴스는 보지 않습니다.

## 보고서를 읽을 때 확인할 것

- **근거 번호**: `[e13]` 같은 번호는 그 회의에서 도구가 돌려준 자료입니다. 내가 연 회의의 자료 원문은 `ta-home/sessions/<회의 번호>.local/e13.json`처럼 저장됩니다. 번호가 없는 문장은 직접 확인합니다.
- **기간**: 표 제목과 실제 날짜가 맞는지 봅니다. 예시 회의에서 퀀트 담당은 2년치 자료에 "1년"이라고 적었습니다.
- **조사하지 않은 내용**: 예시 회의의 거시 담당은 조회하지 않은 업종 흐름을 근거 번호 없이 적었습니다.

## 시세 자료

시세는 Yahoo Finance에서 실행할 때마다 받습니다. Yahoo와 제휴하지 않았습니다. 받은 시세는 개인 학습용으로만 쓰고 다시 배포하지 않습니다. 이용 조건은 Yahoo 약관을 확인합니다.

## 바꿔 쓰기

| 바꿀 것 | 파일 |
|---|---|
| 처음 선택되는 모델, 시간 제한 | `ta-home/config.json` |
| 담당별 지시문 | `ta-home/agents/*.md` |
| 사무실 화면 | `web/` |
| 포트 | 환경 변수 `PORT` (기본 3340) |

서버는 내 컴퓨터(127.0.0.1)에서만 열리고, 다른 웹사이트가 회의를 시작하지 못하게 막습니다. 질문과 회의 내용은 고른 모델로 보내려고 OpenRouter에, 종목 코드와 검색어는 Yahoo Finance와 Polymarket에 전송됩니다.

## 잘 안 될 때

| 화면 | 할 일 |
|---|---|
| `.env 파일에 OPENROUTER_API_KEY를 넣고…` | 키를 넣고 서버를 다시 켭니다 |
| `TradingAgents를 찾지 못했어요` | 설치 스크립트를 다시 실행합니다 |
| `모델 사용 한도` | 무료 한도이거나 모델이 붐비는 때입니다. 다른 모델을 고르거나 다음 날 다시 엽니다 |
| `키 확인 필요` | 키를 빠짐없이 붙여 넣었는지 확인하고 서버를 다시 켭니다 |
| `모델 서버 오류` | https://openrouter.ai/settings/privacy 의 무료 모델 설정에 따라 일부 제공사가 빠질 수 있습니다. 설정을 확인하거나 다른 모델을 고릅니다 |
| 차트가 비어 있음 | 인터넷 연결을 확인합니다. 차트 시세는 Yahoo에서 받습니다 |

## 라이선스

이 저장소의 코드는 MIT입니다. TradingAgents는 Tauric Research의 Apache-2.0 프로젝트이며, 설치할 때 원래 저장소에서 따로 받습니다. `ta-home/agents/`의 지시문은 TradingAgents의 전문 에이전트 구성을 바탕으로 수정한 것이며, 원래 라이선스는 `LICENSES/TradingAgents-Apache-2.0.txt`에 있습니다. FARFOLD는 Tauric Research · OpenRouter · NVIDIA · Yahoo · Polymarket과 관계가 없습니다. 폴디 캐릭터와 FARFOLD 이름은 MIT 라이선스에 포함되지 않습니다.
