"""2일차: 뉴스 채점(news_scored.jsonl)을 정답 20건과 비교해 eval.md를 쓴다.

입력(읽기만): workbench/day2/outputs/news_scored.jsonl
             data/checkpoints/d2_news_answer.csv  (정답 20건)
             data/checkpoints/d2_news.csv         (원문 인용용)
출력: workbench/day2/outputs/eval.md

지표 (n = 정답과 news_id가 겹치는 건수)
  MAE        = Σ|pred - true| / n
  ±2 이내    = #(|pred - true| ≤ 2) / n
  라벨 일치율 = #(label == label_true) / n
  평균 오차   = Σ(pred - true) / n   (음수면 정답보다 낮게 = 더 위험하게 매김)

차이 큰 2건: |차이| 큰 순 → 라벨 불일치 우선 → 정답 파일 순서.
이유 문장은 사람이(채점자가) 원문을 읽고 쓴 판단이라 아래 REASONS에 둔다.

실행: uv run python scripts/eval_scores.py
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCORED = ROOT / "workbench" / "day2" / "outputs" / "news_scored.jsonl"
ANSWER = ROOT / "data" / "checkpoints" / "d2_news_answer.csv"
NEWS = ROOT / "data" / "checkpoints" / "d2_news.csv"
OUT = ROOT / "workbench" / "day2" / "outputs" / "eval.md"
PROMPT = "workbench/day2/prompts/news_score_v1.md"

# 차이 큰 건의 이유 — 채점자 판단(원문과 규칙 대조). 없으면 '확인 필요'로 남는다.
REASONS = {
    "N01339": "영업이익률 '약 19포인트 하락' 폭을 보고 4(high)로 올렸지만, 정답 메모는 이를 '원가 상승·실적 둔화 전망'으로 보고 앵커 5(watch)를 준다.",
    "N01371": "6%는 '대규모 감원'이 아니라고 보고 3–4 대역 상단 4를 줬지만, 정답 메모는 감원(layoffs) 자체를 위험 표현으로 보고 3을 준다.",
}


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def main() -> int:
    pred = {}
    for line in SCORED.read_text(encoding="utf-8").splitlines():
        if line.strip():
            o = json.loads(line)
            pred[o["news_id"]] = o
    answers = read_csv(ANSWER)
    news = {r["news_id"]: r for r in read_csv(NEWS)}

    rows, missing = [], []
    for i, a in enumerate(answers):
        p = pred.get(a["news_id"])
        if p is None:
            missing.append(a["news_id"])
            continue
        t = int(a["news_sent_0_10_true"])
        rows.append({
            "order": i,
            "news_id": a["news_id"],
            "buyer_id": p["buyer_id"],
            "pred": p["news_sent_0_10"],
            "true": t,
            "diff": p["news_sent_0_10"] - t,
            "label": p["label"],
            "label_true": a["label_true"],
            "evidence": p["evidence"],
            "confidence": p["confidence"],
        })

    n = len(rows)
    if n == 0:
        print("정답과 겹치는 news_id가 없습니다.")
        return 1
    abs_sum = sum(abs(r["diff"]) for r in rows)
    within2 = sum(abs(r["diff"]) <= 2 for r in rows)
    label_ok = sum(r["label"] == r["label_true"] for r in rows)
    signed = sum(r["diff"] for r in rows)
    mae = abs_sum / n

    top = sorted(rows, key=lambda r: (-abs(r["diff"]), r["label"] == r["label_true"], r["order"]))[:2]
    max_abs = max(abs(r["diff"]) for r in rows)
    n_at_max = sum(abs(r["diff"]) == max_abs for r in rows)

    L = []
    L.append("# 뉴스 점수 평가 — news_score_v1 vs 정답 20건\n")
    L.append(f"- 예측: `workbench/day2/outputs/news_scored.jsonl` (규칙 `{PROMPT}`, 채점자가 원문을 직접 읽고 채점)")
    L.append("- 정답: `data/checkpoints/d2_news_answer.csv`")
    L.append("- 계산 코드: `scripts/eval_scores.py` (`uv run python scripts/eval_scores.py`)")
    L.append(f"- 비교 건수 n = {n}" + (f" · 예측에 없는 정답 {len(missing)}건: {', '.join(missing)}" if missing else " (정답 20건 모두 예측에 있음)") + "\n")

    L.append("## 지표\n")
    L.append("| 지표 | 계산식 | 값 |")
    L.append("|---|---|---|")
    L.append(f"| MAE | Σ\\|pred − true\\| / n = {abs_sum} / {n} | **{mae:.2f}** |")
    L.append(f"| ±2 이내 비율 | #(\\|pred − true\\| ≤ 2) / n = {within2} / {n} | **{within2 / n:.0%}** |")
    L.append(f"| 라벨 일치율 | #(label = label_true) / n = {label_ok} / {n} | **{label_ok / n:.0%}** |")
    L.append(f"| (참고) 평균 오차 | Σ(pred − true) / n = {signed} / {n} | {signed / n:+.2f} |")
    L.append("")
    L.append("평균 오차가 음수이면 정답보다 낮게(더 위험하게) 매겼다는 뜻입니다.\n")

    L.append("## 차이가 가장 큰 2건\n")
    if n_at_max > 2:
        L.append(f"> 최대 |차이|는 {max_abs}점이며 이 차이를 가진 건이 {n_at_max}건입니다. "
                 "라벨 불일치 건을 먼저, 그다음 정답 파일 순서로 2건을 골랐습니다.\n")
    for r in top:
        src = news.get(r["news_id"], {})
        L.append(f"### {r['news_id']} ({r['buyer_id']}) — 예측 {r['pred']} ({r['label']}) / 정답 {r['true']} ({r['label_true']}) / 차이 {r['diff']:+d}\n")
        L.append(f"- 원문 headline: \"{src.get('headline', '확인 필요')}\" (`d2_news.csv` news_id={r['news_id']})")
        L.append(f"- 원문 body_short: \"{src.get('body_short', '확인 필요')}\"")
        L.append(f"- 내 evidence: \"{r['evidence']}\" · confidence {r['confidence']}")
        L.append(f"- 이유: {REASONS.get(r['news_id'], '확인 필요')}\n")

    L.append("## 전체 비교 (20건)\n")
    L.append("| news_id | 예측 | 정답 | 차이 | 예측 라벨 | 정답 라벨 | 라벨 일치 |")
    L.append("|---|---|---|---|---|---|---|")
    for r in rows:
        ok = "O" if r["label"] == r["label_true"] else "**X**"
        L.append(f"| {r['news_id']} | {r['pred']} | {r['true']} | {r['diff']:+d} | {r['label']} | {r['label_true']} | {ok} |")
    L.append("")

    OUT.write_text("\n".join(L), encoding="utf-8")
    sys.stdout.reconfigure(errors="replace")
    print(f"n={n}  MAE={mae:.2f}  within2={within2}/{n}  label={label_ok}/{n}  bias={signed / n:+.2f}")
    print("top2:", [(r["news_id"], r["pred"], r["true"]) for r in top])
    print("wrote", OUT.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
