"""2일차: buyers 시트 정제 — workbench/day2/rules/정제규칙.md 1–7칸을 그대로 옮긴 스크립트.

입력(읽기만): data/checkpoints/d2_start.xlsx (buyers · fx_at_ref 시트)
             workbench/day2/data/fx_krw_daily.csv
출력: workbench/day2/outputs/d2_buyers_clean.csv  (150행, buyer_id 첫 열 · late_30d 마지막 열)
      workbench/day2/outputs/dq_report.md         (전·후 비교)

실행: uv run python scripts/clean_buyers.py
pandas 없이 표준 라이브러리 + openpyxl만 쓴다(이 PC에서는 pandas DLL이 애플리케이션 제어 정책으로 막힘).
결과 열 중 규칙 문서에 없는 정의는 과정 공통 사전(tools/dictionary_spec.py)의 정의를 따른다.
"""

from __future__ import annotations

import csv
import re
import statistics
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
SRC_XLSX = ROOT / "data" / "checkpoints" / "d2_start.xlsx"
SRC_FX_DAILY = ROOT / "workbench" / "day2" / "data" / "fx_krw_daily.csv"
OUT_DIR = ROOT / "workbench" / "day2" / "outputs"
OUT_CSV = OUT_DIR / "d2_buyers_clean.csv"
OUT_MD = OUT_DIR / "dq_report.md"

AS_OF = date(2026, 8, 31)

OUT_COLS = [
    "buyer_id", "payment_method", "ccy_clean", "amt_num", "ar_balance_usd",
    "pct_current", "pct_ar_31p", "pct_91plus", "max_dpd", "avg_days_late",
    "late_ratio", "dpd_trend", "dispute_ratio",
    "current_ratio", "debt_to_equity", "dso_buyer", "op_margin",
    "fin_missing", "neg_equity", "country_risk", "crc_unclassified", "unit_flag",
    "fx_chg_30d", "fx_chg_30d_lag30", "late_30d",
]

# 규칙 1. 통화 — 표기 9종 → 4종
MAP_CCY = {
    "USD": "USD", "US$": "USD", "usd": "USD",
    "EUR": "EUR", "euro": "EUR",
    "JPY": "JPY", "yen": "JPY",
    "CNY": "CNY", "RMB": "CNY",
}
AMOUNT_COLS = ["ar_balance", "ar_current", "ar_1_30", "ar_31_60", "ar_61_90", "ar_91p"]
FIN_COLS = ["current_assets", "current_liabilities", "total_liabilities", "equity", "revenue"]  # 규칙 3. fin_missing 기준
RATIO_COLS = ["current_ratio", "debt_to_equity", "dso_buyer", "op_margin"]
FX_DAILY_COL = {"USD": "usd_krw", "EUR": "eur_krw", "CNY": "cny_krw", "JPY": "jpy100_krw"}
FX_SHEET_CCY = {"USD": "USD", "EUR": "EUR", "CNY": "CNY", "JPY": "JPY100"}


class RuleStop(Exception):
    """규칙이 '멈추고 보고'라고 정한 경우."""


# ---------- 읽기 ----------
def read_sheet(wb, name: str) -> list[dict]:
    rows = list(wb[name].iter_rows(values_only=True))
    head = rows[0]
    return [dict(zip(head, r)) for r in rows[1:]]


def is_blank(v) -> bool:
    return v is None or (isinstance(v, str) and v.strip() == "")


# 규칙 2. 숫자 변환
def to_number(v, ccy_clean: str, buyer_id: str, col: str) -> float | None:
    if is_blank(v):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = v.strip().replace(",", "")
    letters = re.sub(r"[0-9.\-\s]", "", s)
    mult = 1.0
    if letters.endswith("k"):
        mult, letters = 1000.0, letters[:-1]
    if letters:  # 통화 문자가 붙은 경우: currency와 같아야 한다
        if MAP_CCY.get(letters) != ccy_clean:
            raise RuleStop(f"{buyer_id}.{col}: 원문 통화 '{letters}'가 currency({ccy_clean})와 다름 — 원문 {v!r}")
    digits = re.sub(r"[^0-9.\-]", "", s)
    return float(digits) * mult


def fx_daily_on_or_before(daily: list[dict], d: date, col: str) -> tuple[date, float]:
    """그날 관측이 없으면 직전 관측일 값(규칙 7)."""
    best = None
    for r in daily:
        if r["date"] <= d:
            best = r
    if best is None:
        raise RuleStop(f"fx_krw_daily.csv에 {d} 이전 관측이 없음")
    return best["date"], float(best[col])


def safe_div(a, b):
    if a is None or b is None or b == 0:
        return None
    return a / b


def rnd(v, n):
    return None if v is None else round(v, n)


# ---------- 메인 ----------
def main() -> None:
    wb = openpyxl.load_workbook(SRC_XLSX, read_only=True, data_only=True)
    raw = read_sheet(wb, "buyers")
    fx_sheet = read_sheet(wb, "fx_at_ref")
    wb.close()

    with SRC_FX_DAILY.open(encoding="utf-8-sig", newline="") as f:
        daily = list(csv.DictReader(f))
    for r in daily:
        r["date"] = date.fromisoformat(r["date"])
    daily.sort(key=lambda r: r["date"])

    # 규칙 7. 기준일 환율(fx_at_ref, ref_date = 2026-08-31)
    fx_ref = {r["ccy"]: r for r in fx_sheet if r["ref_date"].date() == AS_OF}
    krw_per = {}  # 통화 1단위당 원(엔화는 100엔 값 ÷ 100)
    for c, sheet_c in FX_SHEET_CCY.items():
        v = float(fx_ref[sheet_c]["krw_close"])
        krw_per[c] = v / 100 if sheet_c == "JPY100" else v
    fx_chg_30d = {c: float(fx_ref[FX_SHEET_CCY[c]]["chg_30d"]) for c in FX_SHEET_CCY}

    d30, d60 = AS_OF - timedelta(days=30), AS_OF - timedelta(days=60)
    fx_lag = {}
    lag_dates = {}
    for c, col in FX_DAILY_COL.items():
        od30, v30 = fx_daily_on_or_before(daily, d30, col)
        od60, v60 = fx_daily_on_or_before(daily, d60, col)
        fx_lag[c] = v30 / v60 - 1
        lag_dates[c] = (od30, v30, od60, v60)

    log = {"text_amounts": [], "unit_fixed": [], "bucket_mismatch": []}
    out = []
    for r in raw:
        bid = r["buyer_id"]
        # 1. 통화
        ccy = MAP_CCY.get(str(r["currency"]).strip())
        if ccy is None:
            raise RuleStop(f"{bid}: 매핑에 없는 통화 표기 {r['currency']!r}")

        # 2. 숫자 변환
        amt = {}
        for col in AMOUNT_COLS:
            v = r[col]
            amt[col] = to_number(v, ccy, bid, col)
            if isinstance(v, str):
                log["text_amounts"].append((bid, col, v, amt[col]))

        # 4. 단위 의심 (USD 환산 후 한도 × 10)
        bal = amt["ar_balance"]
        usd = bal * krw_per[ccy] / krw_per["USD"]
        unit_flag = 0
        if usd > r["credit_limit_usd"] * 10:
            unit_flag = 1
            log["unit_fixed"].append((bid, r["currency"], bal, round(usd, 2), r["credit_limit_usd"]))
            bal, usd = bal / 1000, usd / 1000
        bucket_sum = sum(amt[c] for c in AMOUNT_COLS[1:])
        if abs(bucket_sum - bal) > 0.5:
            log["bucket_mismatch"].append((bid, r["ar_balance"], bal, bucket_sum))

        # 잔액 비중(잔액 0이면 빈칸)
        pos = bal if bal > 0 else None
        pct_current = safe_div(amt["ar_current"], pos)
        pct_31p = safe_div(amt["ar_31_60"] + amt["ar_61_90"] + amt["ar_91p"], pos)
        pct_91 = safe_div(amt["ar_91p"], pos)

        # 연체·거래 지표
        inv = r["invoices_12m"]
        late_ratio = safe_div(r["late_invoices_12m"], inv) if inv else None
        dispute_ratio = safe_div(r["dispute_cnt_12m"], inv) if inv else None
        l3, p3 = r["avg_dpd_last3m"], r["avg_dpd_prev3m"]
        dpd_trend = None if (l3 is None or p3 is None) else l3 - p3

        # 3·5. 재무비율(대체 전)
        eq = r["equity"]
        neg_equity = 1 if (eq is not None and eq <= 0) else 0
        fin_missing = 1 if any(is_blank(r[c]) for c in FIN_COLS) else 0
        ratios = {
            "current_ratio": safe_div(r["current_assets"], r["current_liabilities"]),
            "debt_to_equity": None if neg_equity else safe_div(r["total_liabilities"], eq),
            "dso_buyer": None if safe_div(r["accounts_receivable"], r["revenue"]) is None
            else r["accounts_receivable"] / r["revenue"] * 365,
            "op_margin": safe_div(r["operating_income"], r["revenue"]),
        }

        # 6. 국가위험
        crc = r["oecd_crc"]
        if is_blank(crc) or str(crc).strip() == "-":
            country_risk, crc_unc = 0, 1
        else:
            country_risk, crc_unc = int(crc), 0

        out.append({
            "buyer_id": bid,
            "payment_method": r["payment_method"],
            "ccy_clean": ccy,
            "amt_num": round(bal, 2),
            "ar_balance_usd": round(usd, 2),
            "pct_current": rnd(pct_current, 4),
            "pct_ar_31p": rnd(pct_31p, 4),
            "pct_91plus": rnd(pct_91, 4),
            "max_dpd": r["max_dpd"],
            "avg_days_late": r["avg_days_late_12m"],
            "late_ratio": rnd(late_ratio, 4),
            "dpd_trend": rnd(dpd_trend, 1),
            "dispute_ratio": rnd(dispute_ratio, 4),
            **ratios,
            "fin_missing": fin_missing,
            "neg_equity": neg_equity,
            "country_risk": country_risk,
            "crc_unclassified": crc_unc,
            "unit_flag": unit_flag,
            "fx_chg_30d": fx_chg_30d[ccy],
            "fx_chg_30d_lag30": round(fx_lag[ccy], 4),
            "late_30d": r["late_30d"],
        })

    # 3. 결측 — 대체 전 150행에서 그 열의 중위수, 자본잠식 빈칸은 그대로
    medians, imputed, kept_blank = {}, {}, {}
    for c in RATIO_COLS:
        medians[c] = statistics.median(o[c] for o in out if o[c] is not None)
        imputed[c], kept_blank[c] = [], []
        for o in out:
            if o[c] is None:
                if c == "debt_to_equity" and o["neg_equity"] == 1:
                    kept_blank[c].append(o["buyer_id"])
                    continue
                o[c] = medians[c]
                imputed[c].append(o["buyer_id"])
    for o in out:
        o["current_ratio"] = rnd(o["current_ratio"], 4)
        o["debt_to_equity"] = rnd(o["debt_to_equity"], 4)
        o["dso_buyer"] = rnd(o["dso_buyer"], 2)
        o["op_margin"] = rnd(o["op_margin"], 4)

    # ---------- 점검 ----------
    assert len(out) == 150, len(out)
    assert len({o["buyer_id"] for o in out}) == 150
    assert list(out[0].keys()) == OUT_COLS
    # 비중이 0~1을 벗어나면 고치지 않고 보고서 '확인 필요'에 남긴다(규칙에 처리 방법이 없음)
    log["pct_out_of_range"] = [
        (o["buyer_id"], c, o[c]) for o in out
        for c in ("pct_current", "pct_ar_31p", "pct_91plus")
        if o[c] is not None and not (0 <= o[c] <= 1)
    ]

    # ---------- 저장 ----------
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=OUT_COLS)
        w.writeheader()
        for o in out:
            w.writerow({k: ("" if v is None else v) for k, v in o.items()})

    write_report(raw, out, log, medians, imputed, kept_blank, krw_per, fx_chg_30d, fx_lag, lag_dates)
    print(f"저장: {OUT_CSV.relative_to(ROOT)} ({len(out)}행 × {len(OUT_COLS)}열)")
    print(f"저장: {OUT_MD.relative_to(ROOT)}")
    print("fin_missing=1:", sum(o["fin_missing"] for o in out),
          "| 중위수", {c: round(m, 4) for c, m in medians.items()})


# ---------- 전·후 비교 보고서 ----------
def type_mix(vals) -> str:
    c = Counter(type(v).__name__ for v in vals if v is not None)
    return " · ".join(f"{k} {n}" for k, n in c.most_common()) or "–"


def write_report(raw, out, log, medians, imputed, kept_blank, krw_per, fx_chg_30d, fx_lag, lag_dates):
    n = len(raw)
    L = []
    L.append("# 데이터 품질 보고서 — buyers 정제 전·후 (2일차)\n")
    L.append("- 입력: `data/checkpoints/d2_start.xlsx` › `buyers` (읽기만) · `workbench/day2/data/fx_krw_daily.csv`")
    L.append("- 출력: `workbench/day2/outputs/d2_buyers_clean.csv`")
    L.append("- 규칙: `workbench/day2/rules/정제규칙.md` 1–7칸 · 코드: `scripts/clean_buyers.py` (`uv run python scripts/clean_buyers.py`)")
    L.append(f"- 기준일: {AS_OF} · 행 수: 전 {n} → 후 {len(out)} · 열 수: 전 {len(raw[0])} → 후 {len(OUT_COLS)}\n")

    L.append("## 1) 통화 (규칙 1)\n")
    L.append("| 원문 표기 | 건수 | ccy_clean |\n|---|---|---|")
    for k, v in Counter(r["currency"] for r in raw).most_common():
        L.append(f"| `{k}` | {v} | {MAP_CCY[k]} |")
    after = Counter(o["ccy_clean"] for o in out)
    L.append(f"\n전 {len(set(r['currency'] for r in raw))}종 → 후 {len(after)}종: "
             + " · ".join(f"{k} {v}" for k, v in after.most_common()) + "\n")

    L.append("## 2) 숫자 변환 (규칙 2)\n")
    L.append("| 열 | 전: 타입 | 후: 타입 |\n|---|---|---|")
    for c in AMOUNT_COLS:
        L.append(f"| {c} | {type_mix(r[c] for r in raw)} | float {n} |")
    L.append(f"\n문자열 → 숫자 {len(log['text_amounts'])}건\n")
    L.append("| 바이어 | 열 | 원문 | 변환 |\n|---|---|---|---|")
    for bid, col, v, num in log["text_amounts"]:
        L.append(f"| {bid} | {col} | `{v!r}` | {num:,.2f} |")

    L.append("\n## 3) 단위 의심 (규칙 4)\n")
    L.append("기준: `ar_balance × (KRW/통화) ÷ (KRW/USD) > credit_limit_usd × 10` → `unit_flag=1`, 잔액 ÷1,000\n")
    L.append("| 바이어 | 원문 통화 | 잔액(전) | USD(전) | 한도(USD) | 배수 | 잔액(후) |\n|---|---|---|---|---|---|---|")
    for bid, cur, bal, usd, lim in log["unit_fixed"]:
        L.append(f"| {bid} | {cur} | {bal:,.0f} | {usd:,.2f} | {lim:,} | {usd/lim:,.1f} | {bal/1000:,.2f} |")
    L.append(f"\nunit_flag=1: {sum(o['unit_flag'] for o in out)}건\n")
    L.append("정제 후 버킷 합 점검 (`Σ(ar_current~ar_91p) ≠ amt_num`):\n")
    if log["bucket_mismatch"]:
        L.append("| 바이어 | 원문 | amt_num | 버킷 합 | 차이 |\n|---|---|---|---|---|")
        for bid, rv, bal, s in log["bucket_mismatch"]:
            L.append(f"| {bid} | `{rv!r}` | {bal:,.2f} | {s:,.2f} | {bal - s:,.2f} |")
        L.append("\n남은 차이는 규칙에 고치는 방법이 없어 그대로 두었습니다(확인 필요).\n")
    else:
        L.append("불일치 없음\n")
    if log["pct_out_of_range"]:
        L.append("잔액 비중이 0~1을 벗어난 값(확인 필요 — 위 버킷 합 차이 때문):\n")
        L.append("| 바이어 | 열 | 값 |\n|---|---|---|")
        for bid, c, v in log["pct_out_of_range"]:
            L.append(f"| {bid} | {c} | {v} |")
        L.append("")

    L.append("## 4) 결측 (규칙 3)\n")
    L.append("| 재무 원값 열 | 빈칸 |\n|---|---|")
    for c in FIN_COLS + ["accounts_receivable", "operating_income"]:
        L.append(f"| {c} | {sum(is_blank(r[c]) for r in raw)} |")
    L.append(f"\n`fin_missing=1`(유동자산·유동부채·총부채·자기자본·매출 중 하나라도 빈칸): **{sum(o['fin_missing'] for o in out)}건**\n")
    L.append("| 비율 열 | 계산식 | 대체 전 빈칸 | 중위수(대체값) | 채운 행 | 빈칸 유지 | 대체 후 빈칸 |\n|---|---|---|---|---|---|---|")
    formula = {
        "current_ratio": "유동자산 ÷ 유동부채",
        "debt_to_equity": "총부채 ÷ 자기자본 (자기자본 ≤ 0이면 빈칸)",
        "dso_buyer": "매출채권 ÷ 매출 × 365",
        "op_margin": "영업이익 ÷ 매출",
    }
    for c in RATIO_COLS:
        before = len(imputed[c]) + len(kept_blank[c])
        afterb = sum(o[c] is None for o in out)
        keep = ", ".join(kept_blank[c]) + " (자본잠식)" if kept_blank[c] else "–"
        L.append(f"| {c} | {formula[c]} | {before} | {medians[c]:.4f} | {len(imputed[c])} | {keep} | {afterb} |")
    L.append("\n규칙 밖이라 채우지 않은 빈칸(정의상 계산 불가):\n")
    L.append("| 열 | 빈칸 | 이유 |\n|---|---|---|")
    why = {
        "pct_current": "잔액 0", "pct_ar_31p": "잔액 0", "pct_91plus": "잔액 0",
        "avg_days_late": "12개월 인보이스 0건(원천 빈칸)", "late_ratio": "12개월 인보이스 0건",
        "dispute_ratio": "12개월 인보이스 0건", "dpd_trend": "최근·직전 3개월 중 한쪽 빈칸",
    }
    for c, y in why.items():
        L.append(f"| {c} | {sum(o[c] is None for o in out)} | {y} |")

    L.append("\n## 5) 자본잠식 (규칙 5)\n")
    ne = [(o["buyer_id"], r["equity"]) for o, r in zip(out, raw) if o["neg_equity"]]
    L.append(f"`neg_equity=1`: {len(ne)}건 — " + ", ".join(f"{b} ({e:,})" for b, e in ne)
             + ". `debt_to_equity`는 빈칸으로 둠\n")

    L.append("## 6) 국가위험 (규칙 6)\n")
    L.append("| oecd_crc(전) | 건수 | country_risk | crc_unclassified |\n|---|---|---|---|")
    for k, v in sorted(Counter(str(r["oecd_crc"]) for r in raw).items()):
        cr = 0 if k == "-" else int(k)
        L.append(f"| `{k}` | {v} | {cr} | {1 if k == '-' else 0} |")
    L.append(f"\n전: {type_mix(r['oecd_crc'] for r in raw)} → 후: int {len(out)}\n")

    L.append("## 7) 환율 · 시차 (규칙 7)\n")
    L.append("| 통화 | 원/통화(기준일) | fx_chg_30d | 30일 전 관측일 · 값 | 60일 전 관측일 · 값 | fx_chg_30d_lag30 |\n|---|---|---|---|---|---|")
    for c in FX_DAILY_COL:
        od30, v30, od60, v60 = lag_dates[c]
        L.append(f"| {c} | {krw_per[c]:,.4f} | {fx_chg_30d[c]} | {od30} · {v30} | {od60} · {v60} | {fx_lag[c]:.4f} |")
    L.append("\n- 엔화는 시트 값이 100엔당 원이라 ÷100 해서 환산했습니다.")
    L.append(f"- 30일 전 = {AS_OF - timedelta(days=30)}, 60일 전 = {AS_OF - timedelta(days=60)}. 관측이 없으면 직전 관측일 값을 썼습니다.")
    L.append("- 기준일 이후 날짜의 환율은 쓰지 않았습니다.\n")

    L.append("## 8) 결과 파일 열 빈칸 요약\n")
    L.append("| 열 | 빈칸 |\n|---|---|")
    for c in OUT_COLS:
        L.append(f"| {c} | {sum(o[c] is None for o in out)} |")
    L.append(f"\n라벨 `late_30d`: 1 = {sum(o['late_30d'] for o in out)}건 / 0 = {sum(1 - o['late_30d'] for o in out)}건 (원천 그대로, 특성 계산에 쓰지 않음)")

    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
