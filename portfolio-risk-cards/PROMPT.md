# Claude Code에 붙여 넣을 프롬프트

가이드의 스킬 1~5로 표 다섯 장을 받은 같은 대화에서, 이 저장소 폴더를 연 Claude Code에 아래를 그대로 붙여 넣습니다.

```text
앞에서 받은 표 다섯 장(위험 기여도, 하루 VaR, 최대 낙폭, 변동성 비교, 비중 변화)의 숫자를 results.json으로 저장하고 카드를 그려 주세요.
① 형식은 results.schema.md를 따르고, example-results.json과 같은 모양으로 적어 주세요. 퍼센트는 % 단위 숫자(37.3%는 37.3)로 적습니다.
② 표에 없는 값은 계산해서 채우지 말고 빼 주세요. 선택 항목(account_krw, big_day, notes, names)은 표에 근거가 있을 때만 넣습니다.
③ 저장한 뒤 python render.py results.json 을 실행해 주세요.
제약: 매매, 비중 조정 의견은 넣지 않기
검증: 표 숫자와 results.json 숫자가 같은지 항목마다 대조한 목록을 보여 주고, 다른 값이 있으면 고친 뒤 다시 실행해 주세요.
```

`risk-cards.html`이 생기면 브라우저로 엽니다.
