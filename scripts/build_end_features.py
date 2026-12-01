"""2일차: 실습 A 정제 결과 + 연체 2열 + 뉴스 30일 창 5열 → d2_end_features.csv (150행 × 32열).

입력(읽기만): workbench/day2/outputs/d2_buyers_clean.csv   (실습 A, 25열)
             workbench/day2/outputs/news_scored.jsonl     (뉴스 점수 100건)
             data/checkpoints/d2_news.csv                 (창 안 기사가 모두 채점됐는지 대조)
             data/checkpoints/d2_start.xlsx › buyer_features_raw (ref_date = 2026-08-31 행만)
                                              › fx_at_ref          (ref_date = 2026-08-31 환율)
출력: workbench/day2/outputs/d2_end_features.csv

정의 (열 뜻은 tools/dictionary_spec.py와 같다)
  창             = (AS_OF − 30일, AS_OF] = (2026-08-01, 2026-08-31]  — 8/1 제외, 8/31 포함, 기사 날짜(date) 기준
  news_cnt_30d        = 창 안 기사 수 (0건이면 0)
  news_sent_0_10_30d  = 창 안 점수 평균, 소수 2자리 (0건이면 5)
  news_sent_min_30d   = 창 안 점수 최솟값 (0건이면 빈칸)
  news_risk_30d       = 10 − news_sent_0_10_30d, 소수 2자리
  no_news_flag        = 창 안 0건이면 1
  overdue_usd         = overdue_amount × (원/overdue_ccy) ÷ (원/USD), 기준일 fx_at_ref 종가, 소수 2자리
                        엔화는 시트 값이 100엔당 원(JPY100)이라 ÷100
  cum_dpd_days        = buyer_features_raw 값 그대로

실행: uv run python scripts/build_end_features.py
"""

from __future__ import annotations

import csv
import json
from datetime import date, timedelta
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "workbench" / "day2" / "outputs"
CLEAN = OUT_DIR / "d2_buyers_clean.csv"
SCORED = OUT_DIR / "news_scored.jsonl"
NEWS = ROOT / "data" / "checkpoints" / "d2_news.csv"
XLSX = ROOT / "data" / "checkpoints" / "d2_start.xlsx"
OUT = OUT_DIR / "d2_end_features.csv"

AS_OF = date(2026, 8, 31)
WIN_START = AS_OF - timedelta(days=30)  # 2026-08-01 (제외)
NEW_COLS = [
    "overdue_usd", "cum_dpd_days",
    "news_cnt_30d", "news_sent_0_10_30d", "news_sent_min_30d", "news_risk_30d", "no_news_flag",
]
FX_SHEET_CCY = {"USD": "USD", "EUR": "EUR", "CNY": "CNY", "JPY": "JPY100"}


def in_window(d: date) -> bool:
    return WIN_START < d <= AS_OF


def read_sheet(wb, name: str) -> list[dict]:
    rows = list(wb[name].iter_rows(values_only=True))
    return [dict(zip(rows[0], r)) for r in rows[1:]]


def as_date(v) -> date:
    return v.date() if hasattr(v, "date") else date.fromisoformat(str(v)[:10])


def main() -> None:
    # ---------- 실습 A 결과 (문자열 그대로 유지) ----------
    with CLEAN.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        base_cols = list(reader.fieldnames)
        base = list(reader)
    assert base_cols[0] == "buyer_id" and base_cols[-1] == "late_30d", base_cols
    head_cols = base_cols[:-1]  # buyer_id … fx_chg_30d_lag30
    assert head_cols[-1] == "fx_chg_30d_lag30", head_cols[-1]
    out_cols = head_cols + NEW_COLS + ["late_30d"]
    ids = [r["buyer_id"] for r in base]

    # ---------- buyer_features_raw (08-31) · fx_at_ref (08-31) ----------
    wb = openpyxl.load_workbook(XLSX, read_only=True, data_only=True)
    raw = [r for r in read_sheet(wb, "buyer_features_raw") if as_date(r["ref_date"]) == AS_OF]
    fx_rows = [r for r in read_sheet(wb, "fx_at_ref") if as_date(r["ref_date"]) == AS_OF]
    wb.close()
    raw_by_id = {r["buyer_id"]: r for r in raw}
    assert len(raw) == len(raw_by_id) == 150, ("buyer_features_raw 08-31 행 수/중복", len(raw), len(raw_by_id))

    fx_close = {r["ccy"]: float(r["krw_close"]) for r in fx_rows}
    krw_per = {c: fx_close[s] / 100 if s == "JPY100" else fx_close[s] for c, s in FX_SHEET_CCY.items()}

    # ---------- 뉴스 점수 → 창 필터 ----------
    scored = [json.loads(l) for l in SCORED.read_text(encoding="utf-8").splitlines() if l.strip()]
    for s in scored:
        s["_d"] = date.fromisoformat(s["date"])
    win = [s for s in scored if in_window(s["_d"])]

    # 원문에서 창 안 기사가 빠짐없이 채점됐는지 대조(빠지면 집계가 틀어진다)
    with NEWS.open(encoding="utf-8-sig", newline="") as f:
        src_win_ids = {r["news_id"] for r in csv.DictReader(f) if in_window(date.fromisoformat(r["date"]))}
    unscored = src_win_ids - {s["news_id"] for s in win}
    assert not unscored, f"창 안 기사 중 채점 안 된 건: {sorted(unscored)}"

    agg: dict[str, list[int]] = {}
    for s in win:
        agg.setdefault(s["buyer_id"], []).append(s["news_sent_0_10"])
    not_in_base = set(agg) - set(ids)
    assert not not_in_base, f"정제 결과에 없는 바이어의 기사: {sorted(not_in_base)}"

    # ---------- LEFT JOIN (정제 결과 150행 기준) ----------
    out = []
    for r in base:
        bid = r["buyer_id"]
        fr = raw_by_id[bid]
        ccy = fr["overdue_ccy"]
        overdue_usd = round(float(fr["overdue_amount"]) * krw_per[ccy] / krw_per["USD"], 2)

        scores = agg.get(bid, [])
        mean = round(sum(scores) / len(scores), 2) if scores else 5.0
        row = {c: r[c] for c in head_cols}
        row.update({
            "overdue_usd": overdue_usd,
            "cum_dpd_days": fr["cum_dpd_days"],
            "news_cnt_30d": len(scores),
            "news_sent_0_10_30d": mean,
            "news_sent_min_30d": min(scores) if scores else "",
            "news_risk_30d": round(10 - mean, 2),
            "no_news_flag": 0 if scores else 1,
            "late_30d": r["late_30d"],
        })
        out.append(row)

    # ---------- 검사 ----------
    future = [s["news_id"] for s in win if s["_d"] > AS_OF]
    sept = [s["news_id"] for s in win if (s["_d"].year, s["_d"].month) == (2026, 9)]
    assert len(future) == 0 and len(sept) == 0, f"기준일 뒤(9월) 기사가 창에 섞임: {future or sept}"
    assert len(out) == 150, f"행 수 {len(out)} ≠ 150"
    assert len({o["buyer_id"] for o in out}) == len(out), "buyer_id 중복"
    assert len(out_cols) == 32 and out_cols[0] == "buyer_id" and out_cols[-1] == "late_30d", out_cols
    assert sum(o["news_cnt_30d"] for o in out) == len(win), "조인 후 기사 수가 창 기사 수와 다름(LEFT JOIN 누락)"

    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=out_cols)
        w.writeheader()
        w.writerows(out)

    n_news = sum(1 for o in out if o["no_news_flag"] == 0)
    print(f"창 ({WIN_START}, {AS_OF}] 기사 {len(win)}건 (원문 창 기사 {len(src_win_ids)}건 모두 채점됨) · 9월 기사 {len(sept)}건")
    print(f"행 {len(out)} · buyer_id 중복 0 · 열 {len(out_cols)} (첫 열 {out_cols[0]}, 끝 열 {out_cols[-1]})")
    print(f"뉴스 있는 바이어 {n_news}곳 · no_news_flag=1 {len(out) - n_news}곳")
    print("기준일 환율(원/통화):", {c: round(v, 4) for c, v in krw_per.items()})
    print(f"overdue_usd > 0: {sum(o['overdue_usd'] > 0 for o in out)}곳 · 합계 {sum(o['overdue_usd'] for o in out):,.2f} USD")
    print("저장:", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
