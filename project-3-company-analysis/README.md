# FARFOLD Project 3 · Claude로 기업 한 곳 뜯어보기

Claude Code와 무료 오픈소스로 **기업 한 곳을 세 가지 화면으로 살펴보는** FARFOLD Quant Lab의 세 번째 프로젝트입니다.
Claude가 자료를 모아 계산하고, 준비된 화면 틀에 숫자를 채웁니다.

![애플이 100달러어치를 팔아 27.6달러를 남겼다는 것을 막대로 보여 주는 화면](docs/fin-p1.jpg)

<sub>애플 2026 회계연도 실적을 100달러로 줄인 화면 · 자료 Yahoo Finance · 교육용</sub>

| 화면 | 질문 | 사용하는 오픈소스 |
|---|---|---|
| 1. 실적 | 100달러어치를 팔면 얼마가 남을까? | [finance-skills](https://github.com/himself65/finance-skills)의 `yfinance-data` 스킬 |
| 2. 기업가치 | 가정을 바꾸면 계산이 얼마나 달라질까? | [financial-services](https://github.com/anthropics/financial-services)의 `dcf-model` 스킬 |
| 3. 위험 | 크게 떨어졌을 때 얼마나 줄었을까? | [QuantStats](https://github.com/ranaroussi/quantstats) (주가는 `yfinance-data` 스킬로 수집) |

## 준비

Git, Python 3.11 이상, Node.js, Claude Code가 필요합니다. Windows 11에서 확인했고 macOS는 아직 확인하지 못했습니다.

```
git clone https://github.com/Farfold-ai/farfold-quantlab.git
cd farfold-quantlab/project-3-company-analysis
npx skills add himself65/finance-skills --skill yfinance-data --agent claude-code --yes
npx skills add anthropics/financial-services --skill dcf-model --agent claude-code --yes
claude
```

스킬은 만든 사람의 저장소에서 바로 받습니다. 이 폴더에는 들어 있지 않습니다. QuantStats는 `requirements.txt`에 있어 다른 Python 패키지와 함께 설치됩니다.

## 들어 있는 파일

| 파일 | 하는 일 |
|---|---|
| `report-kit/template.html` | 세 화면의 틀 |
| `report-kit/fill_report.py` | 숫자가 맞는지 확인하고 화면 틀에 채움 |
| `CLAUDE.md` | Claude Code가 읽는 작업 규칙 |
| `requirements.txt` | 필요한 Python 패키지 |

화면 틀이 제대로 있는지는 `python report-kit/fill_report.py --test`로 확인합니다. `시험 통과`가 나오면 됩니다.
기업가치 화면(`p2`)은 엑셀과 화면의 계산이 0.1% 넘게 다르면 멈춥니다. 위험 화면(`p3`)은 QuantStats와 화면의 계산이 0.1%포인트 넘게 다르면 멈춥니다.

내려받은 자료와 결과는 `data`와 `output` 폴더에만 저장되고 Git에는 올라가지 않습니다. 시세 자료는 개인 학습에만 쓰고 다시 배포하지 않습니다.

계산 결과는 교육용이며 투자 자문이나 매매 권유가 아닙니다.
