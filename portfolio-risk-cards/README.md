# portfolio-risk-cards

FARFOLD 가이드 "내 계좌에서 제일 위험한 종목, Claude로 찾는다면?"에서 받은 표 다섯 장을 가이드 그림과 같은 디자인의 카드 5장으로 그리는 도구입니다.

- 입력: `results.json` (표 다섯 장의 숫자)
- 출력: `risk-cards.html` (브라우저로 여는 카드 5장)
- 필요한 것: Python 3.11 이상. 따로 설치할 패키지는 없습니다.

카드 5장은 다음 내용을 보여 줍니다.

1. 종목별 위험 기여도: 투자 비중과 기여도, 상위 두 종목의 합
2. 하루 VaR: 정규분포 방식과 과거 등락 방식, 선택 입력으로 크게 빠진 하루
3. 종목별 최대 낙폭: 고점, 저점, 회복 날짜
4. 평소 변동성과 최근 변동성
5. 처음 비중과 지금 비중

종목 수와 이름, 기간은 `results.json`에 적은 대로 바뀝니다.

![예시 카드 5장](docs/example.png)

## 사용 순서

### 1. 내려받기

```powershell
git clone https://github.com/Farfold-ai/farfold-quantlab.git
cd farfold-quantlab/portfolio-risk-cards
```

### 2. results.json 만들기

가이드의 스킬 1~5로 표를 받은 Claude Code에서 이 폴더를 열고, `PROMPT.md`의 프롬프트를 붙여 넣습니다. Claude가 표의 숫자를 `results.json`으로 저장하고 3단계까지 실행합니다.

직접 적어도 됩니다. 형식은 `results.schema.md`, 전체 예시는 `example-results.json`에 있습니다.

### 3. 카드 그리기

```powershell
python render.py results.json
```

`risk-cards.html`이 생기면 브라우저로 엽니다. 가이드의 예시 숫자로 먼저 확인하려면 `python render.py example-results.json`을 실행합니다.

PNG 파일이 필요하면 `--png`를 붙입니다. Playwright가 설치되어 있을 때만 `risk-card-1.png`부터 `risk-card-5.png`까지 저장하고, 없으면 설치 방법을 출력합니다.

```powershell
python render.py results.json --png
```

## 폰트

카드는 Pretendard, JetBrains Mono, Press Start 2P를 씁니다. 세 폰트 모두 SIL Open Font License 1.1이고, 페이지를 열 때 CDN(jsDelivr, Google Fonts)에서 불러옵니다. 인터넷에 연결되어 있지 않으면 3초 뒤 시스템 폰트로 그립니다. 이때 글자 모양과 너비가 가이드 그림과 조금 달라집니다.

## 자체 검사

```powershell
python -I -m unittest
```

## 알아 둘 점

- 예시 숫자는 가상 1,000만 원 계좌와 과거 가격으로 계산한 값입니다.
- 이 카드는 투자 권유가 아니고, 앞으로의 손실이나 수익을 예측하지 않습니다.
- 이 저장소에는 카드를 그리는 코드만 들어 있습니다. 위험 계산은 가이드에서 쓰는 Finance Skills(JoelLewis/finance_skills, MIT)가 하고, 그 코드는 여기에 들어 있지 않습니다.
- `results.json`과 만든 카드 파일은 `.gitignore`에 들어 있어 커밋되지 않습니다.

## 라이선스

MIT. 저장소 맨 위 `LICENSE`를 따릅니다.
