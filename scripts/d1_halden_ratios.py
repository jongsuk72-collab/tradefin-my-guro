"""1일차 A-2: Halden(가상) 연차보고서 주요 비율 계산.

원문: data/day1/reports/halden_fictional_annual_report.md
재무표 단위는 £'000(천 파운드). 본문 KPI(£m)는 검산용으로만 비교한다.
실행: uv run python scripts/d1_halden_ratios.py
"""

# [H6] 손익계산서 · [H7] 재무상태표 (£'000)
fs = {
    2026: dict(rev=86_420, cogs=68_790, gp=17_630, op=-920, fin=1_240, pbt=-2_160, np=-1_770,
               inv=19_450, ar=18_700, cash=1_140, ca=40_500, ta=55_180,
               ap=16_580, bank_cur=8_370, bank_noncur=0, cl=28_920, tl=34_070,
               equity=21_110, share_cap=2_000, retained=19_110),
    2025: dict(rev=92_950, cogs=71_570, gp=21_380, op=3_500, fin=980, pbt=2_520, np=1_890,
               inv=19_860, ar=14_940, cash=2_860, ca=39_000, ta=54_650,
               ap=12_160, bank_cur=0, bank_noncur=9_000, cl=16_450, tl=31_770,
               equity=22_880, share_cap=2_000, retained=20_880),
}
ebitda = {2026: 1_100, 2025: 5_500}  # [H2] KPI (£m → £'000)

rows = []
for y in (2026, 2025):
    d = fs[y]
    bank = d["bank_cur"] + d["bank_noncur"]
    net_debt = bank - d["cash"]
    rows.append({
        "연도": f"FY{y}",
        "매출증감률(%)": (d["rev"] / fs[2025]["rev"] - 1) * 100 if y == 2026 else None,
        "매출총이익률(%)": d["gp"] / d["rev"] * 100,
        "영업이익률(%)": d["op"] / d["rev"] * 100,
        "유동비율(배)": d["ca"] / d["cl"],
        "당좌비율(배)": (d["ca"] - d["inv"]) / d["cl"],
        "현금/유동부채(%)": d["cash"] / d["cl"] * 100,
        "순차입금(리스 제외, £'000)": net_debt,
        "순차입금/EBITDA(배)": net_debt / ebitda[y],
        "매출채권회전일수(일)": d["ar"] / d["rev"] * 365,
        "매입채무회전일수(일)": d["ap"] / d["cogs"] * 365,
        "자기자본비율(%)": d["equity"] / d["ta"] * 100,
        "자본/자본금(배)": d["equity"] / d["share_cap"],
    })

for r in rows:
    print(r["연도"])
    for k, v in r.items():
        if k == "연도" or v is None:
            continue
        print(f"  {k:<26} {v:>10,.2f}")

# 주석 기반 보조 지표 (£m)
print("기타")
print(f"  연체 60일 초과 비중 FY26  {2.6 / 18.7 * 100:6.1f}%  (FY25 {0.9 / 14.94 * 100:.1f}%)")
print(f"  SCF 확정분 - 새 한도       {7.6 - 3.0:6.1f} £m  (매입채무 중 SCF 비중 {7.6 / 16.58 * 100:.1f}%)")
print(f"  RCF 미사용 한도            {11.0 - 8.4:6.1f} £m  (한도 £11.0m - 인출 £8.4m)")
print(f"  최대 고객 매출(31%)        {86.42 * 0.31:6.1f} £m")
print(f"  EBITDA 약정 대비 FY26      {1.1 / 2.5 * 100:6.1f}%  (FY26 £1.1m / 기준 £2.5m, 측정기간 다름)")
