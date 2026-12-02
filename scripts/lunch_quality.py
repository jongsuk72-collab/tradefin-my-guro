"""실습 C · 3. 데이터 진단 — 한빛식당(가상) 점심 기록이 어디가 얼마나 엉망인지 센다.

원본 labs/day3/lab-c/hanbit_lunch_log.csv 는 읽기만 한다(고치지 않는다).
결과: workbench/day3/outputs/lunch_quality.md
실행: uv run python scripts/lunch_quality.py
"""

import re
import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")

SRC = Path("labs/day3/lab-c/hanbit_lunch_log.csv")
OUT = Path("workbench/day3/outputs/lunch_quality.md")

WEEKDAY_KO = ["월", "화", "수", "목", "금", "토", "일"]
WEEKDAY_EN = {"Mon": "월", "Tue": "화", "Wed": "수", "Thu": "목", "Fri": "금", "Sat": "토", "Sun": "일"}
STD_WEATHER = {"맑음", "흐림", "비", "눈"}
MENU_VARIANTS = ["돈까스", "카레라이스", "제육", "치킨마요덮밥", "김치 찌개"]
EVENT_VARIANTS = ["외부손님", "전사교육"]

# 모든 열을 글자로 읽는다 — 빈칸은 '' 그대로, 원본 글자를 바꾸지 않는다.
df = pd.read_csv(SRC, encoding="utf-8-sig", dtype=str, keep_default_na=False)
df.insert(0, "원본줄", range(2, len(df) + 2))  # 파일의 줄 번호(머리 줄 = 1)


def date_format(s: str) -> str:
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return "YYYY-MM-DD"
    if re.fullmatch(r"\d{4}/\d{1,2}/\d{1,2}", s):
        return "YYYY/MM/DD"
    if re.fullmatch(r"\d{4}\.\d{1,2}\.\d{1,2}", s):
        return "YYYY.M.D"
    if re.fullmatch(r"\d{1,2}월 \d{1,2}일", s):
        return "N월 N일(연도 없음)"
    return "알 수 없음"


def parse_date(s: str):
    """진단용으로만 날짜를 읽는다. 연도가 없으면 10–12월=2025, 1–9월=2026(안내서 R1)."""
    m = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if m:
        return date(int(m[1]), int(m[2]), int(m[3]))
    m = re.fullmatch(r"(\d{1,2})월 (\d{1,2})일", s)
    if m:
        mo, d = int(m[1]), int(m[2])
        return date(2025 if mo >= 10 else 2026, mo, d)
    return None


def weekday_written(s: str):
    s = s.strip()
    if s in WEEKDAY_EN:
        return WEEKDAY_EN[s]
    if s.endswith("요일"):
        s = s[:-2]
    return s if s in WEEKDAY_KO else None


df["_형식"] = df["날짜"].map(date_format)
df["_날짜"] = df["날짜"].map(parse_date)
df["_실제요일"] = df["_날짜"].map(lambda d: WEEKDAY_KO[d.weekday()] if d else None)
df["_적힌요일"] = df["요일"].map(weekday_written)
holiday = df["비고"] == "휴무"
work = df[~holiday]


def examples(sub: pd.DataFrame, col: str, n: int = 2) -> str:
    vals = []
    for _, r in sub.iterrows():
        v = r[col] if col != "_줄" else f"{r['날짜']} · {r['요일']}"
        txt = f"`{v}`" if v != "" else "(빈칸)"
        vals.append(f"{r['원본줄']}줄 {txt}")
        if len(vals) == n:
            break
    return " / ".join(vals) if vals else "-"


rows = []  # (종류, 줄 수, 예시, 덧붙임)

# 날짜 형식 섞임
bad_date = df[df["_형식"] != "YYYY-MM-DD"]
fmt_counts = bad_date["_형식"].value_counts()
rows.append(("날짜 형식 섞임", len(bad_date), examples(bad_date, "날짜"),
             " · ".join(f"{k} {v}줄" for k, v in fmt_counts.items())))

# 요일 표기 섞임
bad_wd = df[~df["요일"].isin(["월", "화", "수", "목", "금"])]
wd_counts = bad_wd["요일"].value_counts()
rows.append(("요일 표기 섞임", len(bad_wd), examples(bad_wd, "요일"),
             " · ".join(f"`{k}` {v}" for k, v in wd_counts.items())))

# (덧붙임) 적힌 요일이 실제와 다름
wd_wrong = df[df["_적힌요일"] != df["_실제요일"]]
rows.append(("(덧붙임) 적힌 요일 ≠ 날짜의 실제 요일", len(wd_wrong), examples(wd_wrong, "_줄"),
             " · ".join(f"{r['날짜']} 적힘 {r['요일']} → 실제 {r['_실제요일']}" for _, r in wd_wrong.iterrows())))

# 같은 날짜가 두 줄
dup_mask = df["_날짜"].duplicated(keep=False)
dup = df[dup_mask]
dup_dates = dup["_날짜"].nunique()
data_cols = ["날짜", "요일", "날씨", "최고기온", "메인메뉴", "행사", "월급날", "출근예정", "식수", "비고"]
identical, recount = 0, 0
for d, g in dup.groupby("_날짜"):
    if g[data_cols].drop_duplicates().shape[0] == 1:
        identical += 1
    if g["비고"].str.contains("재집계").any():
        recount += 1
rows.append(("같은 날짜가 두 줄", len(dup), examples(dup, "_줄"),
             f"{dup_dates}개 날짜 — 완전히 같은 줄 {identical}개 날짜 · `재집계` 줄 있는 날짜 {recount}개"))

# 휴무 줄
hol = df[holiday]
rows.append(("휴무 줄", len(hol), examples(hol, "_줄"), "출근예정 · 식수 모두 0"))

# 식수 빈칸
meal_blank = df[df["식수"] == ""]
rows.append(("식수 빈칸", len(meal_blank), examples(meal_blank, "식수"), ""))

# 불가능해 보이는 식수 (휴무 제외, 식수 · 출근예정이 모두 있는 줄)
w = work[(work["식수"] != "") & (work["출근예정"] != "")].copy()
w["_식수"] = w["식수"].astype(int)
w["_출근"] = w["출근예정"].astype(int)
over = w[w["_식수"] > w["_출근"]]
under = w[w["_식수"] < w["_출근"] * 0.2]
impossible = pd.concat([over, under]).sort_values("원본줄")
rows.append(("불가능해 보이는 식수", len(impossible), examples(impossible, "식수"),
             f"출근예정보다 많음 {len(over)}줄 · 출근예정의 20% 미만 {len(under)}줄"))

# 날씨 표기 섞임 (휴무 제외)
weather_bad = work[(work["날씨"] != "") & (~work["날씨"].isin(STD_WEATHER))]
weather_blank = work[work["날씨"] == ""]
rows.append(("날씨 표기 섞임", len(weather_bad), examples(weather_bad, "날씨"),
             " · ".join(f"`{k}` {v}" for k, v in weather_bad["날씨"].value_counts().items())))
rows.append(("날씨 빈칸(휴무 제외)", len(weather_blank), examples(weather_blank, "날씨"), ""))

# 최고기온 단위 · 빈칸 (휴무 제외)
t_c1 = work[work["최고기온"].str.contains("℃")]
t_c2 = work[work["최고기온"].str.contains("°C")]
t_blank = work[work["최고기온"] == ""]
rows.append(("최고기온 단위 `℃`", len(t_c1), examples(t_c1, "최고기온"), ""))
rows.append(("최고기온 단위 `°C`", len(t_c2), examples(t_c2, "최고기온"), ""))
rows.append(("최고기온 빈칸(휴무 제외)", len(t_blank), examples(t_blank, "최고기온"), ""))

# 메뉴 · 행사 이름 섞임
menu_bad = df[df["메인메뉴"].isin(MENU_VARIANTS)]
event_bad = df[df["행사"].isin(EVENT_VARIANTS)]
rows.append(("메뉴 이름 섞임", len(menu_bad), examples(menu_bad, "메인메뉴"),
             " · ".join(f"`{k}` {v}" for k, v in menu_bad["메인메뉴"].value_counts().items())))
rows.append(("행사 이름 섞임", len(event_bad), examples(event_bad, "행사"),
             " · ".join(f"`{k}` {v}" for k, v in event_bad["행사"].value_counts().items())))

# 출근예정 빈칸
att_blank = df[df["출근예정"] == ""]
rows.append(("출근예정 빈칸", len(att_blank), examples(att_blank, "_줄"), ""))

# 비고 열
memo = df[df["비고"] != ""]["비고"].value_counts()

# ---------- 보고서 ----------
dmin, dmax = df["_날짜"].min(), df["_날짜"].max()
L = []
L.append("# 한빛식당(가상) 점심 기록 — 데이터 진단")
L.append("")
L.append(f"- 원본: `{SRC.as_posix()}` (UTF-8 BOM, 읽기만 함 · 고치지 않음)")
L.append("- 만든 코드: `scripts/lunch_quality.py` — 이 문서의 숫자는 모두 이 스크립트가 센 값입니다.")
L.append("")
L.append("## 1. 줄 수 · 열 이름 · 날짜 범위")
L.append("")
L.append("| 항목 | 값 |")
L.append("|---|---|")
L.append(f"| 줄 수(머리 줄 제외) | {len(df)} |")
L.append(f"| 열 이름({len(data_cols)}개) | {' · '.join(df.columns[1:11])} |")
L.append(f"| 날짜 범위 | {dmin} ~ {dmax} |")
L.append("")
L.append("> 날짜 범위는 여러 형식을 진단용으로만 읽어 계산했습니다. 연도가 없는 `N월 N일`은 10–12월 = 2025년, 1–9월 = 2026년으로 읽었습니다.")
L.append("")
L.append("## 2. 엉망인 곳 — 종류별")
L.append("")
L.append("예시는 `원본 줄 번호(머리 줄 = 1)`와 원본 글자 그대로입니다. 날씨 · 최고기온 빈칸은 휴무 줄을 뺀 나머지에서 셌습니다.")
L.append("")
L.append("| 종류 | 줄 수 | 예시 2개 | 덧붙임 |")
L.append("|---|---:|---|---|")
for k, n, ex, note in rows:
    L.append(f"| {k} | {n} | {ex} | {note} |")
L.append("")
L.append("## 3. 비고 열에 나오는 글")
L.append("")
L.append("| 비고(원본 그대로) | 줄 수 |")
L.append("|---|---:|")
for k, v in memo.items():
    L.append(f"| {k} | {v} |")
L.append(f"| (빈칸) | {(df['비고'] == '').sum()} |")
L.append("")
L.append("## 4. 사람이 정해야 할 줄")
L.append("")
L.append("식수가 출근예정보다 많거나 출근예정의 20% 미만인 줄입니다. 지울지 · 고칠지(예: ×10 보정)는 정제 단계(R6)에서 사람이 정합니다.")
L.append("")
L.append("| 원본 줄 | 날짜 | 출근예정 | 식수 | 비고 | 걸린 기준 |")
L.append("|---:|---|---:|---:|---|---|")
for _, r in impossible.iterrows():
    why = "출근예정보다 많음" if r["_식수"] > r["_출근"] else "출근예정의 20% 미만"
    L.append(f"| {r['원본줄']} | {r['날짜']} | {r['출근예정']} | {r['식수']} | {r['비고'] or '(빈칸)'} | {why} |")
L.append("")

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text("\n".join(L), encoding="utf-8")

# ---------- 콘솔 요약 ----------
print(f"줄 수 {len(df)} · 날짜 범위 {dmin} ~ {dmax}")
for k, n, _, note in rows:
    print(f"  {k}: {n}  {note}")
print("비고:", dict(memo))
print("사람이 정할 줄:")
for _, r in impossible.iterrows():
    print(f"  {r['날짜']} 출근예정 {r['출근예정']} 식수 {r['식수']} 비고 {r['비고'] or '(빈칸)'}")
print(f"→ {OUT.as_posix()}")
