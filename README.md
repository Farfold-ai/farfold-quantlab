# FARFOLD Quant Lab

화제가 된 오픈소스 AI 리서치 프로그램을 **내 컴퓨터에서 직접 실행해 보는** 실습 코드입니다.
폴더 하나가 [FARFOLD 가이드](https://farfold.kr/guides) 한 편입니다.

![픽셀 사무실에서 담당들이 책상에 앉아 자료를 찾고, 큰 화면에 NVDA 차트와 들어온 자료가 나오는 화면](tradingagents-office/docs/office.jpg)

<sub>tradingagents-office 실제 실행 기록을 재생한 화면 · 시세 Yahoo Finance · 교육용</sub>

## 무엇을 해 볼까요?

| | Project 1 · AI 헤지펀드<br>[aihf-01-yahoo](aihf-01-yahoo/) | Project 2 · AI 리서치 사무실<br>[tradingagents-office](tradingagents-office/) | Project 3 · 기업 한 곳 뜯어보기<br>[project-3-company-analysis](project-3-company-analysis/) | Project 4 · 내 계좌 위험 카드<br>[portfolio-risk-cards](portfolio-risk-cards/) |
|---|---|---|---|---|
| 하는 일 | 투자 대가 다섯 명의 철학을 본뜬 AI에게 같은 기업을 분석시키고, 백테스트와 모의투자까지 실행합니다 | 다섯 AI 에이전트가 일을 나눠 조사하고 보고하는 과정을 사무실 화면으로 봅니다 | 기업 한 곳의 실적, 기업가치 가정, 주가 위험을 눌러 보는 화면 세 개로 만듭니다 | Claude 금융 스킬 5개로 받은 위험 표를 가이드 그림과 같은 카드 5장으로 그립니다 |
| 원래 프로그램 | [ai-hedge-fund](https://github.com/virattt/ai-hedge-fund) 2.7.2 | [TradingAgents](https://github.com/TauricResearch/TradingAgents) 1.0.2 | [finance-skills](https://github.com/himself65/finance-skills), [financial-services](https://github.com/anthropics/financial-services), [QuantStats](https://github.com/ranaroussi/quantstats) | [finance_skills](https://github.com/JoelLewis/finance_skills) |
| FARFOLD가 더한 것 | 무료 Yahoo 데이터 연결, 한국어 요약, 호출 횟수 미리 보기 | 사무실 화면, 무료 모델 선택, 데이터 키가 필요 없는 한국어 담당 네 명 | 화면 틀, 엑셀·QuantStats와 값이 같은지 확인하는 코드 | 카드 화면을 그리는 코드, Claude Code에 붙여 넣는 프롬프트 |
| 필요한 것 | Git, Python 3.12 | Git, Node 22 이상 | Git, Python 3.11 이상, Node.js, Claude Code | Git, Python 3.11 이상, Claude Code |
| AI 연결 | Gemini 무료 키 | OpenRouter 무료 키 (예시 회의 재생은 키 없이) | Claude Code | Claude Code |
| 무료 한도 | 하루 20회 · 한 종목 분석에 최대 5회 | 하루 50회 · 네 담당 회의에 30회쯤 | 내 Claude 요금제 사용량을 씁니다 | 내 Claude 요금제 사용량을 씁니다 |
| 확인한 환경 | Windows | Windows (macOS · Linux는 미확인) | Windows (macOS는 미확인) | Windows (macOS는 미확인) |
| 설명 글 | [AI 헤지펀드 가이드](https://farfold.kr/guides/ai-hedge-fund-read) | [AI 리서치 사무실 가이드](https://farfold.kr/guides/tradingagents-office) | [폴더 README](project-3-company-analysis/README.md) | [내 계좌 위험 종목 가이드](https://farfold.kr/guides/portfolio-risk-skills) |

처음이라면 `tradingagents-office`의 예시 회의 재생부터 해 보세요. 키를 만들지 않아도 됩니다.

## 빠른 시작

PowerShell에서 저장소를 받습니다.

```powershell
cd $HOME\Documents
git clone https://github.com/Farfold-ai/farfold-quantlab.git
cd farfold-quantlab
```

**사무실 회의 재생하기 (키 없이)**

```powershell
cd tradingagents-office
powershell -ExecutionPolicy Bypass -File install.ps1
node server.mjs
```

브라우저에서 http://127.0.0.1:3340 을 열고 **▶ 재생**을 누릅니다. 내 질문으로 회의를 여는 방법은 [폴더 README](tradingagents-office/README.md#내-질문으로-회의-열기)에 있습니다.

**다섯 AI 분석가에게 묻기**

`farfold-quantlab` 폴더에서 실행합니다. Gemini 키는 https://aistudio.google.com/apikey 에서 만듭니다.

```powershell
cd aihf-01-yahoo
py -3.12 -m pip install aihf==2.7.2 yfinance==1.8.0
py -3.12 aihf_yahoo.py --set-key
py -3.12 aihf_yahoo.py --check
py -3.12 aihf_yahoo.py analyze NVDA
```

백테스트와 모의투자 명령은 [폴더 README](aihf-01-yahoo/README.md)에 있습니다.

이미 받아 둔 저장소는 `git pull`로 최신 내용을 받습니다.

## API 키 다루기

- `tradingagents-office`는 폴더 안 `.env` 파일에, `aihf-01-yahoo`는 `--set-key` 명령으로 키를 저장합니다.
- 키를 채팅창, Claude Code, 깃허브 이슈에 붙이지 않습니다.
- 무료 모델은 제공하는 회사가 입력한 내용을 저장하거나 학습에 쓸 수 있습니다. 개인정보를 넣지 않습니다.
- 무료 한도와 모델 목록은 각 서비스의 정책에 따라 바뀔 수 있습니다.

## 결과를 읽을 때

- AI가 쓴 보고서에는 틀린 내용이 섞일 수 있습니다. 숫자는 기간과 출처를 확인합니다.
- 같은 질문도 실행할 때마다 답이 달라질 수 있습니다.
- 백테스트와 모의투자는 과거 데이터나 가상 계좌로 계산한 결과입니다. 실제 주문 기능은 없습니다.

모든 코드는 교육용 예제이며 투자 자문이나 매매 권유가 아닙니다. AI의 출력은 FARFOLD의 종목 의견이 아닙니다.

## 문의와 라이선스

실행이 막히면 [Issues](https://github.com/Farfold-ai/farfold-quantlab/issues)에 폴더 이름, 운영체제, 오류 원문을 남겨 주세요. 키와 개인정보는 지우고 올립니다.

코드는 [MIT License](LICENSE)입니다. 폴디 캐릭터와 FARFOLD 이름은 포함되지 않습니다. 원래 프로그램의 라이선스는 ai-hedge-fund가 MIT, TradingAgents가 Apache-2.0입니다. project-3-company-analysis에서 내려받는 스킬과 QuantStats는 각 저장소의 라이선스를 따릅니다. FARFOLD는 이 프로젝트들, 스킬 제작자, Google, Anthropic, OpenRouter, Apple, Yahoo와 관계가 없습니다.
