# 뉴스 점수 평가 — news_score_v1 vs 정답 20건

- 예측: `workbench/day2/outputs/news_scored.jsonl` (규칙 `workbench/day2/prompts/news_score_v1.md`, 채점자가 원문을 직접 읽고 채점)
- 정답: `data/checkpoints/d2_news_answer.csv`
- 계산 코드: `scripts/eval_scores.py` (`uv run python scripts/eval_scores.py`)
- 비교 건수 n = 20 (정답 20건 모두 예측에 있음)

## 지표

| 지표 | 계산식 | 값 |
|---|---|---|
| MAE | Σ\|pred − true\| / n = 8 / 20 | **0.40** |
| ±2 이내 비율 | #(\|pred − true\| ≤ 2) / n = 20 / 20 | **100%** |
| 라벨 일치율 | #(label = label_true) / n = 19 / 20 | **95%** |
| (참고) 평균 오차 | Σ(pred − true) / n = -4 / 20 | -0.20 |

평균 오차가 음수이면 정답보다 낮게(더 위험하게) 매겼다는 뜻입니다.

## 차이가 가장 큰 2건

> 최대 |차이|는 1점이며 이 차이를 가진 건이 8건입니다. 라벨 불일치 건을 먼저, 그다음 정답 파일 순서로 2건을 골랐습니다.

### N01339 (B032) — 예측 4 (high) / 정답 5 (watch) / 차이 -1

- 원문 headline: "Nilora Water & Wastewater Authority warns margins will narrow on higher input costs" (`d2_news.csv` news_id=N01339)
- 원문 body_short: "Management expects operating margin to fall by about 19 points this year."
- 내 evidence: "Management expects operating margin to fall by about 19 points this year." · confidence 0.6
- 이유: 영업이익률 '약 19포인트 하락' 폭을 보고 4(high)로 올렸지만, 정답 메모는 이를 '원가 상승·실적 둔화 전망'으로 보고 앵커 5(watch)를 준다.

### N01371 (B066) — 예측 4 (high) / 정답 3 (high) / 차이 +1

- 원문 headline: "Marano Home & Lab Stores FZE to cut 6% of workforce in restructuring" (`d2_news.csv` news_id=N01371)
- 원문 body_short: "The layoffs follow two quarters of losses."
- 내 evidence: "The layoffs follow two quarters of losses." · confidence 0.65
- 이유: 6%는 '대규모 감원'이 아니라고 보고 3–4 대역 상단 4를 줬지만, 정답 메모는 감원(layoffs) 자체를 위험 표현으로 보고 3을 준다.

## 전체 비교 (20건)

| news_id | 예측 | 정답 | 차이 | 예측 라벨 | 정답 라벨 | 라벨 일치 |
|---|---|---|---|---|---|---|
| N01383 | 7 | 7 | +0 | low | low | O |
| N01381 | 9 | 9 | +0 | low | low | O |
| N01374 | 2 | 2 | +0 | severe | severe | O |
| N01371 | 4 | 3 | +1 | high | high | O |
| N01361 | 7 | 8 | -1 | low | low | O |
| N01360 | 8 | 9 | -1 | low | low | O |
| N01357 | 7 | 7 | +0 | low | low | O |
| N01356 | 7 | 8 | -1 | low | low | O |
| N01354 | 0 | 0 | +0 | severe | severe | O |
| N01351 | 9 | 9 | +0 | low | low | O |
| N01347 | 9 | 10 | -1 | low | low | O |
| N01343 | 5 | 5 | +0 | watch | watch | O |
| N01339 | 4 | 5 | -1 | high | watch | **X** |
| N01334 | 5 | 5 | +0 | watch | watch | O |
| N01327 | 7 | 7 | +0 | low | low | O |
| N01321 | 7 | 8 | -1 | low | low | O |
| N01311 | 0 | 0 | +0 | severe | severe | O |
| N01312 | 7 | 7 | +0 | low | low | O |
| N01314 | 4 | 3 | +1 | high | high | O |
| N01295 | 7 | 7 | +0 | low | low | O |
