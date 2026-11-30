"""1일차: d1_buyers_raw.xlsx 품질 진단 (읽기 전용, 고치지 않음).

실행: uv run python scripts/d1_quality_check.py
결과 해설: workbench/day1/outputs/d1_quality_report.md
참고: 이 PC에서는 numpy DLL이 응용 프로그램 제어 정책에 막혀 pandas 대신 openpyxl만 씁니다.
"""
import collections
import re
import sys
from datetime import date

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
SRC = "data/day1/d1_buyers_raw.xlsx"
BASE_DATE = date(2026, 9, 30)  # readme 시트의 기준일

wb = openpyxl.load_workbook(SRC, read_only=True, data_only=True)
rows = list(wb["buyers"].iter_rows(values_only=True))
H, D = list(rows[0]), [list(r) for r in rows[1:]]
col = {c: i for i, c in enumerate(H)}
xl_row = lambda k: k + 2  # 엑셀 행 번호(헤더=1행)
print(f"데이터 행 {len(D)} · 열 {len(H)}")


def is_blank(v):
    return v is None or (isinstance(v, str) and v.strip() == "")


# 1) 열별 유형 · 결측
print("\n## 열별 유형/결측")
for c in H:
    vals = [r[col[c]] for r in D]
    t = collections.Counter("blank" if is_blank(v) else type(v).__name__ for v in vals)
    dash = sum(1 for v in vals if isinstance(v, str) and v.strip() in {"-", "확인중", "N/A", "n/a"})
    ws = sum(1 for v in vals if isinstance(v, str) and v != v.strip())
    print(f"{c}: {dict(t)} | 대체기호(-,확인중) {dash} | 앞뒤공백 {ws}")

# 2) 중복
print("\n## 중복")
full = collections.defaultdict(list)
for k, r in enumerate(D):
    full[tuple(r)].append(xl_row(k))
print("완전 동일 행:", [v for v in full.values() if len(v) > 1])
for key in ("buyer_id", "buyer_name"):
    g = collections.defaultdict(list)
    for k, r in enumerate(D):
        g[str(r[col[key]]).strip().lower()].append(k)
    for v, ks in g.items():
        if len(ks) > 1:
            diff = [H[i] for i in range(len(H)) if len({repr(D[k][i]) for k in ks}) > 1]
            print(f"{key}={v!r} 행{[xl_row(k) for k in ks]} id={[D[k][0] for k in ks]} 다른 열={diff}")
            for k in ks:
                print("   ", {h: D[k][col[h]] for h in diff})

# 3) 숫자처럼 보이는 글자 (숫자 열에 str로 들어간 값)
print("\n## 숫자처럼 보이는 글자")
NUM_COLS = ["ar_balance", "max_dpd_days", "overdue_amount", "pay_score", "oecd_crc",
            "revenue_usd_fy2025", "current_ratio_fy2025", "debt_to_equity_fy2025",
            "dso_fy2025", "op_margin_fy2025"]
for c in NUM_COLS:
    for k, r in enumerate(D):
        v = r[col[c]]
        if isinstance(v, str):
            print(f"{c} | 행{xl_row(k)} {r[0]} | {v!r} | 통화열={r[col['ar_currency']]}")
    floats = [(xl_row(k), r[0], r[col[c]]) for k, r in enumerate(D)
              if isinstance(r[col[c]], float) and c in ("ar_balance", "overdue_amount", "max_dpd_days")]
    if floats:
        print(f"{c} 소수값:", floats)

# 4) 날짜 형식 종류
print("\n## since_date 형식")
PAT = [
    ("YYYY-MM-DD", r"^\d{4}-\d{2}-\d{2}$"),
    ("YYYY.M.D", r"^\d{4}\.\d{1,2}\.\d{1,2}$"),
    ("DD/MM/YYYY 또는 MM/DD/YYYY", r"^\d{2}/\d{2}/\d{4}$"),
    ("Mon D YYYY", r"^[A-Z][a-z]{2} \d{1,2} \d{4}$"),
]
fmt = collections.defaultdict(list)
for k, r in enumerate(D):
    v = r[col["since_date"]]
    name = "datetime(엑셀 날짜)" if not isinstance(v, str) else next(
        (n for n, p in PAT if re.match(p, v.strip())), "기타")
    fmt[name].append((xl_row(k), r[0], v))
for n, lst in fmt.items():
    print(n, len(lst), [x[2] for x in lst[:4]])
slash = fmt["DD/MM/YYYY 또는 MM/DD/YYYY"]
a = [s for s in slash if int(s[2][:2]) > 12]
b = [s for s in slash if int(s[2][3:5]) > 12]
amb = [s for s in slash if int(s[2][:2]) <= 12 and int(s[2][3:5]) <= 12]
print(f"슬래시: 앞자리>12 {len(a)} · 가운데>12 {len(b)} · 둘다<=12(모호) {len(amb)}", [s[2] for s in amb])


def parse(v):
    from datetime import datetime
    for f in ("%Y-%m-%d", "%Y.%m.%d", "%d/%m/%Y", "%b %d %Y"):
        try:
            return datetime.strptime(v.strip(), f).date()
        except ValueError:
            pass


dates = [(xl_row(k), r[0], parse(r[col["since_date"]])) for k, r in enumerate(D)]
print("파싱 실패:", [d for d in dates if d[2] is None])
print("기준일 이후:", [d for d in dates if d[2] and d[2] > BASE_DATE])
print("범위:", min(d[2] for d in dates if d[2]), "~", max(d[2] for d in dates if d[2]))

# 5) 열 간 정합성
print("\n## 정합성")
cc = collections.defaultdict(collections.Counter)
for r in D:
    cc[r[col["country_code"]]][r[col["country"]]] += 1
for k, v in cc.items():
    if len(v) > 1:
        print("국가코드", k, dict(v))
rg = collections.defaultdict(set)
crc = collections.defaultdict(collections.Counter)
for r in D:
    rg[r[col["country_code"]]].add(r[col["region"]])
    crc[r[col["country_code"]]][repr(r[col["oecd_crc"]])] += 1
print("코드별 region 2개 이상:", {k: v for k, v in rg.items() if len(v) > 1})
print("코드별 oecd_crc:", {k: dict(v) for k, v in crc.items()})
seg = collections.Counter((r[col["segment"]], r[col["buyer_type"]], r[col["industry"]]) for r in D)
print("segment×buyer_type×industry:", dict(seg))
print("industry 결측 행:", [(xl_row(k), r[0], r[col["segment"]], r[col["buyer_type"]])
                         for k, r in enumerate(D) if is_blank(r[col["industry"]])])
cur = collections.Counter((r[col["country_code"]], r[col["ar_currency"]]) for r in D
                          if r[col["ar_currency"]] in ("¥", "€", "US$", "usd"))
print("통화 기호/소문자 × 국가:", dict(cur))
print("pay_score 결측 × ksure:", collections.Counter(r[col["ksure_insured"]] for r in D if r[col["pay_score"]] is None))
print("pay_score 극단(<50):", [(xl_row(k), r[0], r[col["pay_score"]]) for k, r in enumerate(D)
                              if isinstance(r[col["pay_score"]], int) and r[col["pay_score"]] < 50])
for k, r in enumerate(D):
    dpd, od, ar = r[col["max_dpd_days"]], r[col["overdue_amount"]], r[col["ar_balance"]]
    if isinstance(dpd, int) and isinstance(od, (int, float)) and ((dpd == 0) != (od == 0)):
        print("DPD↔연체액 불일치", xl_row(k), r[0], dpd, od)
    if isinstance(od, (int, float)) and isinstance(ar, (int, float)) and od > ar:
        print("연체액>매출채권", xl_row(k), r[0], od, ar)
    if isinstance(dpd, int) and dpd > 180:
        print("DPD>180", xl_row(k), r[0], dpd)
nr = [(xl_row(k), r[0]) for k, r in enumerate(D) if "not received" in r[col["fin_summary_text"]]]
print("재무 미수령 문구 행 수:", len(nr))
fin = ["revenue_usd_fy2025", "current_ratio_fy2025", "debt_to_equity_fy2025", "dso_fy2025", "op_margin_fy2025"]
allnone = [(xl_row(k), r[0]) for k, r in enumerate(D) if all(r[col[c]] is None for c in fin)]
print("재무 5개 전부 결측 행 수:", len(allnone), "· 미수령 문구와 일치:", set(nr) == set(allnone))
print("음수 D/E:", [(xl_row(k), r[0], r[col["debt_to_equity_fy2025"]]) for k, r in enumerate(D)
                  if isinstance(r[col["debt_to_equity_fy2025"]], float) and r[col["debt_to_equity_fy2025"]] < 0])
print("ar_balance 상위5:", sorted(((r[col["ar_balance"]], r[0], r[col["ar_currency"]]) for r in D
                                 if isinstance(r[col["ar_balance"]], (int, float))), reverse=True)[:5])
ptn = collections.Counter()
for r in D:
    v = r[col["payment_terms_raw"]]
    ptn["앞뒤공백" if v != v.strip() else "정상"] += 1
    ptn["소문자만" if v == v.lower() and re.search("[a-z]", v) else "-"] += 1
    ptn["대문자만" if v == v.upper() and re.search("[A-Z]{3}", v) else "--"] += 1
    ptn["한글" if re.search("[가-힣]", v) else "---"] += 1
print("payment_terms 표기:", dict(ptn), "고유값", len({r[col['payment_terms_raw']] for r in D}),
      "정규화(공백·대소문자) 후", len({r[col['payment_terms_raw']].strip().lower() for r in D}))
