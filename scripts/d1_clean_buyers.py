"""1일차: d1_buyers_raw.xlsx → 분석용 표(메모리). 원본 파일은 읽기만 하고 고치지 않습니다.

정리 규칙은 workbench/day1/outputs/d1_quality_report.md 진단을 따릅니다.
  R1 중복: buyer_id가 같은 행은 첫 행만 남김 (B047·B094·B114, 남는 행이 'Co., Ltd.' 표기)
  R2 국가명: country_code별 가장 많이 쓰인 표기로 통일 (Germay→Germany, 터키·Turkey→Türkiye 등)
  R3 max_dpd_days: '90일'·'381 days' → 숫자, '-'·'확인중' → None(결측, 연체 여부 모름)
  R4 금액(ar_balance·overdue_amount): 'USD '·쉼표 제거, 'k'→×1,000, '약 11만9천'→119000.
     '약 …'은 어림값이라 *_is_estimate=True 표시
  R5 통화: usd·US$→USD, €→EUR, ¥→JPY (¥ 2건은 일본 바이어라 JPY로 보지만 currency_check=True로 표시)
  R6 결제조건: workbench/day1/outputs/d1_code_table.csv 의 '원래 표기'(공백 포함 그대로)로 표준 코드 매핑.
     표에 없는 표기가 있으면 추측하지 않고 오류로 멈춤
  R7 since_date: 4가지 형식 → date. 슬래시는 DD/MM 가정, 일·월 모두 ≤12면 since_date_ambiguous=True
  R8 is_overdue: max_dpd_days > 0 (결측이면 None → 비율 계산 분모에서 제외)

pandas는 이 PC에서 DLL 차단으로 쓸 수 없어 openpyxl + list[dict]로 만듭니다.
확인: uv run python scripts/d1_clean_buyers.py
"""
import csv
import re
import sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/day1/d1_buyers_raw.xlsx"
CODE_TABLE = ROOT / "workbench/day1/outputs/d1_code_table.csv"

CURRENCY_MAP = {"USD": "USD", "usd": "USD", "US$": "USD", "EUR": "EUR", "€": "EUR",
                "JPY": "JPY", "¥": "JPY", "CNY": "CNY"}
DPD_MISSING = {"-", "확인중"}


def parse_dpd(v):
    """R3. 숫자면 그대로, '90일'·'381 days'는 숫자만, '-'·'확인중'은 None."""
    if isinstance(v, (int, float)):
        return int(v)
    s = str(v).strip()
    if s in DPD_MISSING:
        return None
    m = re.fullmatch(r"(\d+)\s*(일|days?)?", s)
    if not m:
        raise ValueError(f"max_dpd_days 해석 불가: {v!r}")
    return int(m.group(1))


def parse_amount(v):
    """R4. (금액, 어림값 여부) 반환."""
    if v is None:
        return None, False
    if isinstance(v, (int, float)):
        return float(v), False
    s = str(v).strip()
    estimate = s.startswith("약")
    s = re.sub(r"^(약|USD|US\$)\s*", "", s).replace(",", "")
    if m := re.fullmatch(r"([\d.]+)k", s, re.I):
        return float(m.group(1)) * 1_000, estimate
    if m := re.fullmatch(r"(?:(\d+)만)?(?:(\d+)천)?", s):
        if m.group(1) or m.group(2):
            return float(int(m.group(1) or 0) * 10_000 + int(m.group(2) or 0) * 1_000), estimate
    if re.fullmatch(r"[\d.]+", s):
        return float(s), estimate
    raise ValueError(f"금액 해석 불가: {v!r}")


def parse_since(v):
    """R7. (date, 모호 여부) 반환."""
    s = str(v).strip()
    for fmt in ("%Y-%m-%d", "%Y.%m.%d", "%d/%m/%Y", "%b %d %Y"):
        try:
            d = datetime.strptime(s, fmt).date()
        except ValueError:
            continue
        ambiguous = fmt == "%d/%m/%Y" and int(s[:2]) <= 12 and int(s[3:5]) <= 12
        return d, ambiguous
    raise ValueError(f"since_date 해석 불가: {v!r}")


def load_code_table(path=CODE_TABLE):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {r["원래 표기"]: r["표준 코드"] for r in csv.DictReader(f)}


def load_raw(path=SRC):
    rows = list(openpyxl.load_workbook(path, read_only=True, data_only=True)["buyers"]
                .iter_rows(values_only=True))
    header = list(rows[0])
    return [dict(zip(header, r)) for r in rows[1:]]


def build_analysis_table(raw=None, code_table=None):
    """원본 행 목록 → (분석용 행 목록, 정리 로그 dict). 원본 dict는 바꾸지 않습니다."""
    raw = load_raw() if raw is None else raw
    code_table = load_code_table() if code_table is None else code_table
    log = {"raw_rows": len(raw)}

    # R1 중복 제거
    seen, rows, dropped = set(), [], []
    for i, r in enumerate(raw):
        if r["buyer_id"] in seen:
            dropped.append((i + 2, r["buyer_id"]))  # 엑셀 행 번호
            continue
        seen.add(r["buyer_id"])
        rows.append(r)
    log["dropped_duplicates"] = dropped

    # R2 국가명 기준표 (코드별 최다 표기, 중복 제거 전 전체로 셈)
    by_code = {}
    for r in raw:
        by_code.setdefault(r["country_code"], Counter())[r["country"]] += 1
    country_name = {k: c.most_common(1)[0][0] for k, c in by_code.items()}

    # R6 결제조건 매핑 누락 확인
    missing = sorted({r["payment_terms_raw"] for r in rows} - code_table.keys())
    if missing:
        raise KeyError(f"코드표에 없는 결제조건 표기: {missing}")

    out = []
    for r in rows:
        ar, ar_est = parse_amount(r["ar_balance"])
        od, od_est = parse_amount(r["overdue_amount"])
        dpd = parse_dpd(r["max_dpd_days"])
        since, since_amb = parse_since(r["since_date"])
        cur_raw = r["ar_currency"]
        new = dict(r)  # 원본 열 보존 + 아래에서 정리 값으로 덮거나 열 추가
        new.update(
            country=country_name[r["country_code"]],
            country_raw=r["country"],
            max_dpd_days=dpd,
            max_dpd_raw=r["max_dpd_days"],
            is_overdue=None if dpd is None else dpd > 0,
            ar_balance=ar, ar_balance_is_estimate=ar_est,
            overdue_amount=od, overdue_amount_is_estimate=od_est,
            ar_currency=CURRENCY_MAP[cur_raw], currency_check=cur_raw == "¥",
            pay_method=code_table[r["payment_terms_raw"]],
            since_date=since, since_date_ambiguous=since_amb,
        )
        out.append(new)
    log["rows"] = len(out)
    log["dpd_missing"] = [(r["buyer_id"], r["max_dpd_raw"]) for r in out if r["max_dpd_days"] is None]
    return out, log


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    table, log = build_analysis_table()
    print(f"원본 {log['raw_rows']}행 → 분석용 {log['rows']}행")
    print("제거한 중복(엑셀 행, ID):", log["dropped_duplicates"])
    print("DPD 결측:", log["dpd_missing"])
    print("pay_method:", dict(Counter(r["pay_method"] for r in table)))
