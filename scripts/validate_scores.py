"""2일차: 뉴스 채점 결과(news_scored.jsonl) 검증 — prompts/news_score_v1.md [척도]·[규칙]·[출력] 기준.

입력(읽기만): workbench/day2/outputs/news_scored.jsonl
             data/checkpoints/d2_news.csv  (1–100행, 원문 대조용)
검사:
  1. 줄 수가 100인지 (입력 행 수 = 출력 줄 수)
  2. 각 줄이 JSON이고 news_id가 원문에 있는지
  3. news_sent_0_10이 0–10 정수인지 (bool·실수 불가)
  4. label이 점수 대역과 맞는지: 0–2 severe · 3–4 high · 5 watch · 6–10 low
  5. evidence가 원문 headline 또는 body_short 안에 글자 그대로 있는지

실행: uv run python scripts/validate_scores.py            (기본 파일)
      uv run python scripts/validate_scores.py 다른.jsonl  (다른 파일 검사)
위반이 있으면 행 번호와 함께 출력하고 종료 코드 1, 없으면 0.
이 스크립트는 검사만 한다. 점수를 매기거나 파일을 고치지 않는다.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCORED = ROOT / "workbench" / "day2" / "outputs" / "news_scored.jsonl"
NEWS = ROOT / "data" / "checkpoints" / "d2_news.csv"
EXPECTED_LINES = 100


def band_label(score: int) -> str:
    if score <= 2:
        return "severe"
    if score <= 4:
        return "high"
    if score == 5:
        return "watch"
    return "low"


def main() -> int:
    # 콘솔 인코딩(cp949 등)에 없는 글자(베트남어 evidence 등)가 있어도 중단되지 않게 한다.
    sys.stdout.reconfigure(errors="replace")
    scored = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else SCORED
    with NEWS.open(encoding="utf-8-sig", newline="") as f:
        news = {r["news_id"]: r for r in list(csv.DictReader(f))[:EXPECTED_LINES]}

    lines = [l for l in scored.read_text(encoding="utf-8").splitlines() if l.strip()]
    violations: list[str] = []

    if len(lines) != EXPECTED_LINES:
        violations.append(f"[줄 수] {len(lines)}줄 (기대 {EXPECTED_LINES})")

    for i, line in enumerate(lines, start=1):
        try:
            o = json.loads(line)
        except json.JSONDecodeError as e:
            violations.append(f"{i}행 [JSON] 파싱 실패: {e}")
            continue

        nid = o.get("news_id")
        src = news.get(nid)
        if src is None:
            violations.append(f"{i}행 {nid} [news_id] 원문 1-{EXPECTED_LINES}행에 없음")

        score = o.get("news_sent_0_10")
        score_ok = isinstance(score, int) and not isinstance(score, bool) and 0 <= score <= 10
        if not score_ok:
            violations.append(f"{i}행 {nid} [점수] 0-10 정수가 아님: {score!r}")
        elif o.get("label") != band_label(score):
            violations.append(
                f"{i}행 {nid} [라벨] {o.get('label')!r}, 점수 {score}의 대역 {band_label(score)!r}"
            )

        ev = o.get("evidence")
        if src is not None:
            if not isinstance(ev, str) or not ev.strip():
                violations.append(f"{i}행 {nid} [evidence] 비어 있음")
            elif ev not in src["headline"] and ev not in src["body_short"]:
                violations.append(f"{i}행 {nid} [evidence] 원문 headline·body_short에 그대로 없음: {ev!r}")

    print(f"검사 파일: {scored}  ({len(lines)}줄)")
    if violations:
        print(f"위반 {len(violations)}건")
        for v in violations:
            print("  -", v)
        return 1
    print("위반 0건")
    return 0


if __name__ == "__main__":
    sys.exit(main())
