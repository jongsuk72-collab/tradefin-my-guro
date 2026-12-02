"""실습 C · 4. 정제 — workbench/day3/outputs/lunch_rules.md 의 규칙 10개를 그 순서대로 적용한다.

원본 labs/day3/lab-c/hanbit_lunch_log.csv 는 읽기만 한다.
결과: workbench/day3/outputs/lunch_clean.csv (UTF-8 BOM) · lunch_clean_log.md
실행: uv run python scripts/lunch_clean.py

'수기 집계' 줄 결정(수강생): 뺀다.
"""

import math
import re
import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")

SRC = Path("labs/day3/lab-c/hanbit_lunch_log.csv")
OUT_DIR = Path("workbench/day3/outputs")
OUT_CSV = OUT_DIR / "lunch_clean.csv"
OUT_LOG = OUT_DIR / "lunch_clean_log.md"

HANDWRITTEN_DECISION = "뺀다"  # '수기 집계' 줄: '뺀다' 또는 '×10 보정'

WEEKDAY_KO = ["월", "화", "수", "목", "금", "토", "일"]
WEEKDAY_EN = {"Mon": "월", "Tue": "화", "Wed": "수", "Thu": "목", "Fri": "금", "Sat": "토", "Sun": "일"}
WEATHER_MAP = {
    "맑": "맑음", "sunny": "맑음",
    "구름많음": "흐림", "cloudy": "흐림",
    "rain": "비", "우천": "비", "소나기": "비", "흐리고 비": "비",
    "snow": "눈",
    "": "모름",
}
MENU_MAP = {"돈까스": "돈가스", "카레라이스": "카레", "제육": "제육볶음",
            "치킨마요덮밥": "치킨마요", "김치 찌개": "김치찌개"}
EVENT_MAP = {"외부손님": "외부 손님 방문", "전사교육": "전사 교육"}
COLS = ["날짜", "요일", "날씨", "최고기온", "메인메뉴", "행사", "월급날", "출근예정", "식수", "비고"]

df = pd.read_csv(SRC, encoding="utf-8-sig", dtype=str, keep_default_na=False)
n_start = len(df)
log = []  # (적용 순서, 번호, 할 일, 고친/뺀 줄 수, 남은 줄 수)


def record(step, rid, what, n):
    log.append((step, rid, what, n, len(df)))


def half_up(x: float) -> int:
    """반올림(.5는 올림). 파이썬 round()의 '짝수로' 반올림을 피한다."""
    return int(math.floor(x + 0.5))


# 1. R1 날짜 → YYYY-MM-DD
def to_iso(s: str) -> str:
    m = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s.strip())
    if m:
        return date(int(m[1]), int(m[2]), int(m[3])).isoformat()
    m = re.fullmatch(r"(\d{1,2})월\s*(\d{1,2})일", s.strip())
    if m:
        mo, d = int(m[1]), int(m[2])
        return date(2025 if mo >= 10 else 2026, mo, d).isoformat()
    raise ValueError(f"읽을 수 없는 날짜: {s!r}")


new_date = df["날짜"].map(to_iso)
n = int((new_date != df["날짜"]).sum())
df["날짜"] = new_date
record(1, "R1", "날짜를 YYYY-MM-DD로", n)

# 2. R2 요일 다시 계산 (적힌 요일이 실제와 '달랐던' 줄만 센다)
actual = df["날짜"].map(lambda s: WEEKDAY_KO[date.fromisoformat(s).weekday()])
written = df["요일"].map(lambda s: WEEKDAY_EN.get(s.strip(), s.strip().removesuffix("요일")))
n = int((written != actual).sum())
df["요일"] = actual
record(2, "R2", "요일을 날짜에서 다시 계산(실제와 달랐던 줄)", n)

# 3. R3 휴무 줄 빼기
mask = df["비고"] == "휴무"
n = int(mask.sum())
df = df[~mask].reset_index(drop=True)
record(3, "R3", "비고 '휴무' 줄 빼기", n)

# 4. R4 같은 날짜 두 줄 → '재집계' 줄, 없으면 나중 줄
keep_idx = []
for d, g in df.groupby("날짜", sort=False):
    re_rows = g[g["비고"].str.contains("재집계")]
    keep_idx.append(re_rows.index[-1] if len(re_rows) else g.index[-1])
n = len(df) - len(keep_idx)
df = df.loc[sorted(keep_idx)].reset_index(drop=True)
record(4, "R4", "같은 날짜 두 줄 → 하나만 남기기(뺀 줄)", n)

# 5. R5 식수 빈칸 줄 빼기
mask = df["식수"].str.strip() == ""
n = int(mask.sum())
df = df[~mask].reset_index(drop=True)
record(5, "R5", "식수 빈칸 줄 빼기", n)

# 6. R10 출근예정 빈칸 → 같은 요일 바로 앞 기록 4개(출근예정 있는 줄)의 median 반올림
df = df.sort_values("날짜", kind="stable").reset_index(drop=True)
filled = []
for i in df.index[df["출근예정"].str.strip() == ""]:
    prev = df[(df["날짜"] < df.at[i, "날짜"]) & (df["요일"] == df.at[i, "요일"]) & (df["출근예정"].str.strip() != "")]
    last4 = prev.tail(4)["출근예정"].astype(int)
    if len(last4) < 4:
        raise ValueError(f"{df.at[i, '날짜']}: 같은 요일 앞 기록이 4개보다 적음")
    val = half_up(float(last4.median()))
    filled.append((df.at[i, "날짜"], df.at[i, "요일"], list(last4), val))
    df.at[i, "출근예정"] = str(val)
record(6, "R10", "출근예정 빈칸 채우기(같은 요일 앞 4개 median)", len(filled))

# 7. R6 불가능한 식수 줄 빼기 / '수기 집계' 줄은 수강생 결정대로
meal = df["식수"].astype(int)
att = df["출근예정"].astype(int)
bad = (meal > att) | (meal < att * 0.2)
hand = df["비고"] == "수기 집계"
r6_rows = df[bad | hand][["날짜", "출근예정", "식수", "비고"]].copy()
if HANDWRITTEN_DECISION == "×10 보정":
    df.loc[hand, "식수"] = (meal[hand] * 10).astype(str)
    drop = bad & ~hand
    n = int(drop.sum() + hand.sum())
else:  # '뺀다'
    drop = bad | hand
    n = int(drop.sum())
df = df[~drop].reset_index(drop=True)
record(7, "R6", f"불가능한 식수 줄 빼기('수기 집계' 줄: {HANDWRITTEN_DECISION})", n)

# 8. R7 날씨 네 가지로 (+ 빈칸 → 모름)
new = df["날씨"].map(lambda s: WEATHER_MAP.get(s.strip(), s.strip()))
unknown = set(new) - {"맑음", "흐림", "비", "눈", "모름"}
if unknown:
    raise ValueError(f"규칙에 없는 날씨: {unknown}")
n = int((new != df["날씨"]).sum())
df["날씨"] = new
record(8, "R7", "날씨를 맑음 · 흐림 · 비 · 눈(빈칸 → 모름)으로", n)

# 9. R8 최고기온 단위 · 공백 떼기
new = df["최고기온"].str.replace("℃", "", regex=False).str.replace("°C", "", regex=False).str.replace(" ", "", regex=False)
n = int((new != df["최고기온"]).sum())
df["최고기온"] = new
record(9, "R8", "최고기온에서 ℃ · °C · 공백 떼기", n)

# 10. R9 이름 통일 (메뉴 · 행사 따로 세어 더함)
new_menu = df["메인메뉴"].map(lambda s: MENU_MAP.get(s, s))
new_event = df["행사"].map(lambda s: EVENT_MAP.get(s, s))
n_menu = int((new_menu != df["메인메뉴"]).sum())
n_event = int((new_event != df["행사"]).sum())
df["메인메뉴"], df["행사"] = new_menu, new_event
record(10, "R9", f"메뉴 · 행사 이름 통일(메뉴 {n_menu} + 행사 {n_event})", n_menu + n_event)

# 마무리: 월급날 Y→1 · 빈칸→0, 정수, 날짜순, UTF-8 BOM, 열 10개
df["월급날"] = df["월급날"].map(lambda s: 1 if s.strip() == "Y" else 0).astype(int)
df["출근예정"] = df["출근예정"].astype(int)
df["식수"] = df["식수"].astype(int)
df = df.sort_values("날짜").reset_index(drop=True)[COLS]
OUT_DIR.mkdir(parents=True, exist_ok=True)
df.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")

# 로그
L = ["# 한빛식당(가상) 점심 기록 — 정제 로그", "",
     f"- 원본 `{SRC.as_posix()}` {n_start}줄 → `{OUT_CSV.as_posix()}` {len(df)}줄",
     "- 규칙 표: `workbench/day3/outputs/lunch_rules.md` · 코드: `scripts/lunch_clean.py`",
     "- 세는 법: 그 규칙을 적용할 때 남아 있는 줄에서 셈. R2는 실제 요일과 달랐던 줄만, R9는 메뉴 + 행사.", "",
     "| 적용 순서 | 번호 | 할 일 | 고친(뺀) 줄 수 | 적용 뒤 남은 줄 수 |", "|---:|---|---|---:|---:|"]
for step, rid, what, n, left in log:
    L.append(f"| {step} | {rid} | {what} | {n} | {left} |")
L += ["", "## R10 — 채운 출근예정", "", "| 날짜 | 요일 | 앞 기록 4개 | 채운 값 |", "|---|---|---|---:|"]
for d, wd, vals, v in filled:
    L.append(f"| {d} | {wd} | {' · '.join(map(str, vals))} | {v} |")
L += ["", f"## R6 — 걸린 줄('수기 집계' 줄 결정: {HANDWRITTEN_DECISION})", "",
      "| 날짜 | 출근예정 | 식수 | 비고 |", "|---|---:|---:|---|"]
for _, r in r6_rows.iterrows():
    L.append(f"| {r['날짜']} | {r['출근예정']} | {r['식수']} | {r['비고'] or '(빈칸)'} |")
L.append("")
OUT_LOG.write_text("\n".join(L), encoding="utf-8")

print(f"처음 {n_start}줄 → 남은 {len(df)}줄 · 기간 {df['날짜'].min()} ~ {df['날짜'].max()}")
for step, rid, what, n, left in log:
    print(f"  {step:>2}. {rid:<3} {what}: {n} (남은 {left})")
print("R10 채움:", filled)
print("R6 걸린 줄:\n", r6_rows.to_string(index=False))
print("열:", list(df.columns))
print("날씨 값:", dict(df["날씨"].value_counts()))
print(f"→ {OUT_CSV.as_posix()} · {OUT_LOG.as_posix()}")
