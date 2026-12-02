"""실습 C · 한빛식당(가상) 밥 예보 페이지를 만든다.

입력: workbench/day3/outputs/lunch_clean.csv (정제 결과) · labs/day3/lab-c/nutritionist_memo.md (믿음 글, 읽기만)
출력: workbench/day3/outputs/hanbit_lunch.html (손으로 고치지 않는다 — 이 스크립트가 계산해서 쓴다)
실행: uv run python scripts/lunch_page.py

지금 있는 구역(위에서부터): 머리 · '다음 주 예보'(「8. 다음 주 예보」) · '예보 성적표'(「7. 예보관 시험」)
· '영양사님 감 검증'(「5. 감 검증」)
"""

import html
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.linear_model import LinearRegression

sys.stdout.reconfigure(encoding="utf-8")

CLEAN = Path("workbench/day3/outputs/lunch_clean.csv")
MEMO = Path("labs/day3/lab-c/nutritionist_memo.md")
OUT = Path("workbench/day3/outputs/hanbit_lunch.html")

THRESHOLD = 2.0  # 100명당 2명 — 사람이 정한 '차이 있음' 선

# 9-④ 스타일: 포스터(식당 입구) — 배경 1 · 글자 1 · 강조 1(주황) · 경고 1색만. 회색은 글자색을 옅게 쓴 것.
BG = "#fff8ee"       # 배경(크림)
INK = "#1c1917"      # 글자
ACCENT = "#e8650a"   # 강조색(주황 — 수강생 바람)
WARN = "#a3151b"     # 경고색(짙은 빨강)
GRAY = "rgba(28,25,23,0.5)"  # 회색(반만 · 보조) = 글자색을 옅게

# ---------------------------------------------------------------- 데이터
df = pd.read_csv(CLEAN, encoding="utf-8-sig", keep_default_na=False, dtype={"행사": str, "비고": str})
df["최고기온"] = pd.to_numeric(df["최고기온"], errors="coerce")
df["per100"] = df["식수"] / df["출근예정"] * 100
period = (df["날짜"].min(), df["날짜"].max())

base = df[(df["행사"] == "") & (df["월급날"] == 0)]  # 행사 없고 월급날 아닌 날


def avg(sub: pd.DataFrame) -> float:
    return round(float(sub["per100"].mean()), 1)


def judge(diff_in_belief_direction: float) -> str:
    """믿음 방향으로 잰 차이(양수 = 믿음대로)."""
    if diff_in_belief_direction >= THRESHOLD:
        return "맞음"
    if diff_in_belief_direction <= -THRESHOLD:
        return "틀림"
    return "반만"


# ---------------------------------------------------------------- 메모의 믿음 글
memo_text = MEMO.read_text(encoding="utf-8")
beliefs_text = {}
for m in re.finditer(r"^(\d)\. \*\*(.+?)\*\*\s*(.*)$", memo_text, flags=re.M):
    beliefs_text[int(m[1])] = (m[2].strip() + " " + m[3].strip()).strip()

# ---------------------------------------------------------------- 감 검증 계산
cards = []

# 믿음 1 — 비 오는 날이 맑은 날보다 많이 온다
rain, sunny = base[base["날씨"] == "비"], base[base["날씨"] == "맑음"]
a, b = avg(rain), avg(sunny)
cards.append(dict(no=1, title="비 오는 날 vs 맑은 날", labels=["비", "맑음"], values=[a, b],
                  days=[len(rain), len(sunny)], diff=round(a - b, 1), badge=judge(round(a - b, 1)),
                  note=f"비 오는 날이 100명당 {abs(round(a - b, 1))}명 {'더' if a >= b else '덜'} 옵니다."))

# 믿음 2 — 금요일이 월–목보다 적게 온다
fri, mon_thu = base[base["요일"] == "금"], base[base["요일"].isin(["월", "화", "수", "목"])]
a, b = avg(fri), avg(mon_thu)
cards.append(dict(no=2, title="금요일 vs 월–목", labels=["금", "월–목"], values=[a, b],
                  days=[len(fri), len(mon_thu)], diff=round(a - b, 1), badge=judge(round(b - a, 1)),
                  note=f"금요일이 100명당 {abs(round(a - b, 1))}명 {'덜' if a <= b else '더'} 옵니다."))

# 믿음 3 — 돈가스가 최고 인기 (메뉴별 높은 순)
menu = (base.groupby("메인메뉴")["per100"].agg(["mean", "count"])
        .assign(mean=lambda t: t["mean"].round(1)).sort_values(["mean", "count"], ascending=[False, False]))
menu_names, menu_vals, menu_days = list(menu.index), [float(v) for v in menu["mean"]], [int(c) for c in menu["count"]]
first, second = menu_names[0], menu_names[1]
gap = round(menu_vals[0] - menu_vals[1], 1)
if first == "돈가스" and gap >= THRESHOLD:
    b3 = "맞음"
elif "돈가스" in menu_names and round(menu_vals[0] - menu_vals[menu_names.index("돈가스")], 1) < THRESHOLD:
    b3 = "반만"
else:
    b3 = "틀림"
don_rank = menu_names.index("돈가스") + 1
don_val = menu_vals[don_rank - 1]
cards.append(dict(no=3, title="메뉴별(높은 순)", labels=menu_names, values=menu_vals, days=menu_days,
                  diff=gap, badge=b3, wide=True,
                  note=(f"1등 {first} {menu_vals[0]}명 · 2등 {second} {menu_vals[1]}명. "
                        f"돈가스는 {don_rank}등({don_val}명).")))

# 믿음 4 — 더우면(31도 이상) 덜 온다
hot = base[base["최고기온"] >= 31]
warm = base[(base["최고기온"] >= 25) & (base["최고기온"] < 31)]
a, b = avg(hot), avg(warm)
cards.append(dict(no=4, title="31도 이상 vs 25도 이상 31도 미만", labels=["31도 이상", "25–31도"], values=[a, b],
                  days=[len(hot), len(warm)], diff=round(a - b, 1), badge=judge(round(b - a, 1)),
                  note=f"31도 이상인 날 {len(hot)}일. 더운 날이 100명당 {abs(round(a - b, 1))}명 {'덜' if a <= b else '더'} 옵니다."))

# 믿음 5 — 월요일이 화–목보다 적게 온다
mon, tue_thu = base[base["요일"] == "월"], base[base["요일"].isin(["화", "수", "목"])]
a, b = avg(mon), avg(tue_thu)
cards.append(dict(no=5, title="월요일 vs 화–목", labels=["월", "화–목"], values=[a, b],
                  days=[len(mon), len(tue_thu)], diff=round(a - b, 1), badge=judge(round(b - a, 1)),
                  note=f"월요일이 100명당 {abs(round(a - b, 1))}명 {'덜' if a <= b else '더'} 옵니다."))

# 메모에 없던 규칙 — 월급날 vs 보통 날
pay = df[df["월급날"] == 1]
a, b = avg(pay), avg(base)
pdiff = round(a - b, 1)
cards.append(dict(no=0, title="월급날 vs 보통 날", labels=["월급날", "보통 날"], values=[a, b],
                  days=[len(pay), len(base)], diff=pdiff, badge="메모에 없음",
                  note=(f"월급날이 100명당 {abs(pdiff)}명 {'덜' if a <= b else '더'} 옵니다"
                        f"({'차이 있음' if abs(pdiff) >= THRESHOLD else '차이 2명 안쪽'}).")))

for c in cards:
    c["quote"] = beliefs_text.get(c["no"], "메모에 없던 규칙 — 데이터에서 찾은 것")

# ---------------------------------------------------------------- 예보관 시험 (「7. 예보관 시험」)
SPLIT = "2026-09-14"   # 이 날 전 = 배우는 기간, 이 날부터 = 시험 기간
BUFFER = 10            # AI 준비 = 예보 + 10
COST = 4500            # 1인분 원가(가정)
CAT_COLS = ["요일", "날씨", "메인메뉴", "행사"]
NUM_COLS = ["최고기온", "월급날", "출근예정"]


def half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


train = df[df["날짜"] < SPLIT].copy()
test = df[df["날짜"] >= SPLIT].copy()
TEMP_MEDIAN = float(train["최고기온"].median())  # 최고기온 빈칸 → 배우는 기간의 가운데 값


def make_x(frame: pd.DataFrame, columns=None) -> pd.DataFrame:
    """재료 표: 숫자 열 + 글자 열의 0/1 열(drop_first 없이). columns를 주면 그 열로 맞추고 없는 열은 0."""
    f = frame.copy()
    f["최고기온"] = pd.to_numeric(f["최고기온"], errors="coerce").fillna(TEMP_MEDIAN)
    f["행사"] = f["행사"].replace("", "없음")
    x = pd.concat([f[NUM_COLS].astype(float), pd.get_dummies(f[CAT_COLS], columns=CAT_COLS).astype(float)], axis=1)
    if columns is not None:
        x = x.reindex(columns=columns, fill_value=0.0)
    return x


X_train = make_x(train)
FEATURES = list(X_train.columns)
X_test = make_x(test, FEATURES)
y_train, y_test = train["식수"].astype(float), test["식수"].astype(float)

models = {
    "선형 회귀": LinearRegression(),
    "LightGBM": LGBMRegressor(n_estimators=300, learning_rate=0.05, num_leaves=15,
                              min_child_samples=5, random_state=42, verbose=-1),
}
preds, scores = {}, {}
for name, m in models.items():
    m.fit(X_train, y_train)
    preds[name] = m.predict(X_test)
    scores[name] = float(np.mean(np.abs(preds[name] - y_test.values)))
CHOSEN = min(scores, key=scores.get)
ai_pred = preds[CHOSEN]

MENU_MULT = {"돈가스": 1.1, "카레": 1.1, "샐러드": 0.9}


def formula_for(day: str, weekday: str, menu_name: str) -> float:
    """영양사님 공식: 그날 전 같은 요일 실제 식수 4개(가장 가까운 날부터)의 평균 × 메뉴 배수."""
    prev = df[(df["날짜"] < day) & (df["요일"] == weekday)].sort_values("날짜").tail(4)
    return float(prev["식수"].mean()) * MENU_MULT.get(menu_name, 1.0)


test["AI예보"] = ai_pred
test["공식"] = [formula_for(r["날짜"], r["요일"], r["메인메뉴"]) for _, r in test.iterrows()]
test["AI준비"] = [half_up(p) + BUFFER for p in test["AI예보"]]
test["공식준비"] = [half_up(p) for p in test["공식"]]


def outcome(prep_col: str, pred_col: str) -> dict:
    left = (test[prep_col] - test["식수"]).clip(lower=0)
    short = (test["식수"] - test[prep_col]).clip(lower=0)
    return dict(mae=round(float(np.mean(np.abs(test[pred_col] - test["식수"]))), 1),
                left=int(left.sum()), left_won=int(left.sum()) * COST,
                short=int(short.sum()), short_days=int((short > 0).sum()))


res_ai, res_formula = outcome("AI준비", "AI예보"), outcome("공식준비", "공식")

EVENTS = {"2026-09-23": "추석 연휴 전날 · 돈가스", "2026-09-30": "비 오는 수요일 · 카레"}
test_rows = []
for _, r in test.iterrows():
    test_rows.append(dict(date=r["날짜"], label=f"{int(r['날짜'][5:7])}/{int(r['날짜'][8:10])}({r['요일']})",
                          actual=int(r["식수"]), ai=round(float(r["AI예보"]), 1), formula=round(float(r["공식"]), 1),
                          ai_prep=int(r["AI준비"]), formula_prep=int(r["공식준비"]), event=EVENTS.get(r["날짜"], "")))
event_rows = [t for t in test_rows if t["event"]]

# ---------------------------------------------------------------- 다음 주 예보 (「8. 다음 주 예보」)
PLAN = Path("labs/day3/lab-c/next_week_plan.csv")
plan = pd.read_csv(PLAN, encoding="utf-8-sig", keep_default_na=False, dtype=str)
plan = plan.rename(columns={"날씨예보": "날씨", "최고기온예보": "최고기온"})
plan["월급날"] = plan["월급날"].map(lambda s: 1 if s.strip() == "Y" else 0)
plan["출근예정"] = plan["출근예정"].astype(int)
plan_pred = models[CHOSEN].predict(make_x(plan, FEATURES))  # 시험에서 이긴 예보관(배우는 기간으로 배운 그대로)

# 코멘트 근거로 쓸 감 검증 숫자(위에서 계산한 카드 값 그대로)
CARD = {c["title"]: c for c in cards}
rain_c, fri_c, menu_c, pay_c = (CARD["비 오는 날 vs 맑은 날"], CARD["금요일 vs 월–목"],
                                CARD["메뉴별(높은 순)"], CARD["월급날 vs 보통 날"])
menu_per100 = dict(zip(menu_c["labels"], menu_c["values"]))


def condition_hint(r: pd.Series) -> str:
    """그날 조건 가운데 가장 큰 근거 하나(감 검증에서 계산한 숫자)."""
    if r["월급날"] == 1:
        return (f"월급날은 보통 날보다 출근 100명당 {abs(pay_c['diff'])}명 적게 오셨어요"
                f"({pay_c['values'][0]}명 vs {pay_c['values'][1]}명).")
    if r["날씨"] == "비":
        return (f"비 오는 날은 맑은 날보다 100명당 {rain_c['diff']}명 더 오셨어요"
                f"({rain_c['values'][0]}명 vs {rain_c['values'][1]}명).")
    if r["행사"]:
        return f"{r['행사']}이 있어 출근이 {r['출근예정']}명으로 잡혀 있어요."
    if r["메인메뉴"] in menu_per100 and menu_per100[r["메인메뉴"]] == min(menu_per100.values()):
        return f"{r['메인메뉴']}는 메뉴 가운데 가장 적게 오신 메뉴예요(100명당 {menu_per100[r['메인메뉴']]}명)."
    if r["요일"] == "금":
        return f"금요일은 월–목보다 100명당 {abs(fri_c['diff'])}명 적게 오셨어요."
    return f"출근 {r['출근예정']}명 기준이에요."


def ieyo(word: str) -> str:
    """받침이 있으면 '이에요', 없으면 '예요'."""
    ch = word[-1]
    has_final = "가" <= ch <= "힣" and (ord(ch) - 0xAC00) % 28 != 0
    return word + ("이에요" if has_final else "예요")


next_rows = []
for (_, r), p in zip(plan.iterrows(), plan_pred):
    pred_n = half_up(float(p))
    f_raw = formula_for(r["날짜"], r["요일"], r["메인메뉴"])
    f_n = half_up(f_raw)
    prep = pred_n + BUFFER
    gap = prep - f_n
    gap_txt = (f"영양사님 공식보다 {abs(gap)}인분 {'많이' if gap > 0 else '적게'} 준비하시면 돼요."
               if gap != 0 else "영양사님 공식과 같은 양이에요.")
    cond = f"{r['요일']}요일 · {r['날씨']} · {r['메인메뉴']}" + (f" · {r['행사']}" if r["행사"] else "") \
           + (" · 월급날" if r["월급날"] == 1 else "")
    next_rows.append(dict(
        date=r["날짜"], label=f"{int(r['날짜'][5:7])}/{int(r['날짜'][8:10])}", weekday=r["요일"],
        pred=pred_n, prep=prep, formula=f_n, gap=gap, weather=r["날씨"], menu=r["메인메뉴"],
        event=r["행사"], payday=int(r["월급날"]), attend=int(r["출근예정"]),
        comment=f"영양사님, {ieyo(cond)}. {condition_hint(r)} {gap_txt}"))
max_i = max(range(len(next_rows)), key=lambda i: next_rows[i]["pred"])
min_i = min(range(len(next_rows)), key=lambda i: next_rows[i]["pred"])
for i, n in enumerate(next_rows):
    n["mark"] = "이번 주 가장 많은 날" if i == max_i else ("이번 주 가장 적은 날" if i == min_i else "")

# ---------------------------------------------------------------- 아침 브리핑 (「9-③」) — 상냥하게 · 기분 나쁘지 않게
def day_name(n: dict) -> str:
    return f"{n['label']}({n['weekday']})"


lo_pred, hi_pred = next_rows[min_i]["pred"], next_rows[max_i]["pred"]
b1 = (f"영양사님, 좋은 아침이에요. 다음 주({next_rows[0]['label']}–{next_rows[-1]['label']}) 점심 예보 정리해서 보내 드려요. "
      f"하루 {lo_pred}–{hi_pred}명쯤 오실 것 같아요.")
b2 = (f"가장 많이 오실 날은 {day_name(next_rows[max_i])} {hi_pred}명, "
      f"가장 적게 오실 날은 {day_name(next_rows[min_i])} {lo_pred}명으로 보여요.")

# ③ 공식과 가장 많이 다른 날과 그 까닭(감 검증 숫자 · 공식의 메뉴 배수에서)
def day_reason(n: dict) -> str:
    """그날 예보가 공식과 다른 까닭 한 줄(감 검증 숫자 · 공식의 메뉴 배수에서)."""
    why_less, why_more = [], []
    if n["payday"]:
        why_less.append(f"월급날(100명당 {abs(pay_c['diff'])}명 적음)")
    if n["weekday"] == "금":
        why_less.append(f"금요일(100명당 {abs(fri_c['diff'])}명 적음)")
    if n["weather"] == "비":
        why_more.append(f"비(100명당 {rain_c['diff']}명 많음)")
    if n["event"]:
        why_more.append(f"{n['event']}(출근 {n['attend']}명)")
    mult = MENU_MULT.get(n["menu"], 1.0)
    mult_txt = (f"공식은 {n['menu']}라 {round((mult - 1) * 100)}% 더 잡게 되어 있고" if mult > 1 else
                f"공식은 {n['menu']}라 {round((1 - mult) * 100)}% 덜 잡게 되어 있고" if mult < 1 else "")
    why = why_less if n["gap"] < 0 else why_more
    lead = ("" if not why else
            f"{' · '.join(why)}이 겹치는 날인데, " if len(why) > 1 else f"{why[0]}인 날인데, ")
    return lead + \
           (f"{mult_txt}, 이런 날 사정은 공식에 따로 들어가 있지 않아서 그런 것 같아요." if mult_txt else
            "이런 날 사정은 공식에 따로 들어가 있지 않아서 그런 것 같아요.")


g = max(next_rows, key=lambda n: abs(n["gap"]))
b3 = (f"영양사님 공식과 가장 차이가 나는 날은 {day_name(g)}이에요. 예보는 {g['pred']}명으로, 공식({g['formula']}인분)보다 "
      f"{abs(g['gap'])}인분 {'적게' if g['gap'] < 0 else '많이'} 잡혔어요. {day_reason(g)}")

# ④ 지난달 9/23 · 9/30과 닮은 날 — 같은 메뉴이면서 (둘 다 월급날 또는 둘 다 비)
past = {d: df[df["날짜"] == d].iloc[0] for d in EVENTS}
past_actual = {t["date"]: t["actual"] for t in test_rows}
alikes, alike_of = [], {}
for d, p in past.items():
    for n in next_rows:
        if n["menu"] == p["메인메뉴"] and ((n["payday"] and p["월급날"] == 1) or (n["weather"] == "비" and p["날씨"] == "비")):
            how = "월급날" if (n["payday"] and p["월급날"] == 1) else "비 오는 날"
            past_txt = f"지난달 {int(d[5:7])}/{int(d[8:10])}({p['메인메뉴']} · {how}, 실제 {past_actual[d]}명)"
            alikes.append(f"{day_name(n)}은 {past_txt}과 닮았어요")
            alike_of[n["date"]] = past_txt
b4 = (". ".join(alikes) + ". 그날을 떠올리시며 봐 주시면 좋겠어요.") if alikes else \
     "지난달 9/23 · 9/30과 닮은 날은 이번 주엔 없어요."
b5 = "숫자는 참고용이에요. 준비량은 영양사님이 정해 주세요. 늘 맛있는 점심 고맙습니다."
brief_lines = [b1, b2, b3, b4, b5]
brief_table = [dict(date=n["label"], weekday=n["weekday"], menu=n["menu"], pred=n["pred"], prep=n["prep"],
                    formula=n["formula"]) for n in next_rows]
brief_text = "\n".join(brief_lines) + "\n\n" + "날짜 | 요일 | 메뉴 | 예보 | 준비 인분 | 공식이면\n" + "\n".join(
    f"{t['date']} | {t['weekday']} | {t['menu']} | {t['pred']}명 | {t['prep']}인분 | {t['formula']}인분" for t in brief_table)
# 요일별 아침 메시지 — 하루 치씩 5개(매일 아침 보내는 글). 숫자는 위에서 계산한 값만.
daily = []
for i, n in enumerate(next_rows):
    conds = " · ".join([n["weather"], n["menu"]] + ([n["event"]] if n["event"] else []) + (["월급날"] if n["payday"] else []))
    d1 = f"영양사님, 좋은 아침이에요. 오늘 {day_name(n)} 점심 예보 보내 드려요. 오늘은 {ieyo(conds)}."
    d2 = f"오늘은 {n['pred']}명쯤 오실 것 같아요. 예보에 여유 {BUFFER}인분을 더하면 {n['prep']}인분이에요."
    if n["gap"] == 0:
        d3 = f"영양사님 공식({n['formula']}인분)과 같은 양이에요."
    elif abs(n["gap"]) <= 5:
        d3 = f"영양사님 공식({n['formula']}인분)과는 {abs(n['gap'])}인분 차이라 거의 비슷해요."
    else:
        d3 = (f"영양사님 공식({n['formula']}인분)보다 {abs(n['gap'])}인분 {'적게' if n['gap'] < 0 else '많이'} 잡혔어요. "
              f"{day_reason(n)}")
    pos = ("이번 주 가장 많이 오실 날이에요." if i == max_i else
           "이번 주 가장 적게 오실 날이에요." if i == min_i else
           f"이번 주(하루 {lo_pred}–{hi_pred}명) 가운데쯤이에요.")
    d4 = pos + (f" {alike_of[n['date']]}과 닮은 날이라, 그날을 떠올리시며 봐 주시면 좋겠어요." if n["date"] in alike_of else "")
    thanks = ("이번 주도 잘 부탁드려요." if n["weekday"] == "월" else
              "한 주 동안 맛있는 점심 고맙습니다." if n["weekday"] == "금" else "오늘도 맛있는 점심 고맙습니다.")
    d5 = f"숫자는 참고용이에요. 준비량은 영양사님이 정해 주세요. {thanks}"
    lines = [d1, d2, d3, d4, d5]
    daily.append(dict(title=f"{day_name(n)} 아침", lines=lines, text="\n".join(lines)))

BRIEFING = dict(lines=brief_lines, table=brief_table, text=brief_text, daily=daily)

# ---------------------------------------------------------------- '만약에' 시뮬레이터 (「9-②」)
# 우리 예보관이 선형 회귀면 그 모델을, LightGBM이면 이 구역만 선형 회귀로 계산한다.
lin = models["선형 회귀"]
SIM_NOTE = "" if CHOSEN == "선형 회귀" else \
    f"우리 예보관은 {CHOSEN}이지만, 이 구역만 선형 회귀로 계산합니다(브라우저에서 바로 계산하려고)."
BASE_DAY = dict(요일="화", 날씨="맑음", 최고기온=22.0, 메인메뉴="비빔밥", 행사="없음", 월급날=0, 출근예정=470)


def lin_predict(day: dict) -> float:
    """절편 + Σ(계수 × 값) — 브라우저 JavaScript와 같은 식."""
    total = float(lin.intercept_)
    for col, coef in zip(FEATURES, lin.coef_):
        if col in NUM_COLS:
            v = float(day[col])
        else:
            group, val = col.split("_", 1)
            v = 1.0 if str(day[group]) == val else 0.0
        total += float(coef) * v
    return total


base_pred_sim = half_up(lin_predict(BASE_DAY))
sim_days = []
for _, r in plan.iterrows():
    d = dict(요일=r["요일"], 날씨=r["날씨"], 최고기온=float(r["최고기온"]), 메인메뉴=r["메인메뉴"],
             행사=r["행사"] or "없음", 월급날=int(r["월급날"]), 출근예정=int(r["출근예정"]))
    sim_days.append(dict(label=f"{int(r['날짜'][5:7])}/{int(r['날짜'][8:10])}({r['요일']})", day=d,
                         card=next((n["pred"] for n in next_rows if n["date"] == r["날짜"]), None)))
# 스스로 확인: 같은 식으로 다시 계산한 값이 '다음 주 예보' 카드 숫자와 같은지(우리 예보관이 선형 회귀일 때)
sim_check = [(s["label"], half_up(lin_predict(s["day"])), s["card"]) for s in sim_days]
if CHOSEN == "선형 회귀":
    assert all(a == b for _, a, b in sim_check), f"시뮬레이터 식과 카드 숫자가 다름: {sim_check}"

SIM = dict(
    intercept=float(lin.intercept_), coefs={c: float(v) for c, v in zip(FEATURES, lin.coef_)},
    num_cols=NUM_COLS, base=BASE_DAY, base_pred=base_pred_sim, buffer=BUFFER, note=SIM_NOTE,
    options=dict(요일=["월", "화", "수", "목", "금"], 날씨=["맑음", "흐림", "비", "눈"],
                 메인메뉴=sorted(df["메인메뉴"].unique().tolist()),
                 행사=["없음"] + sorted([e for e in df["행사"].unique() if e])),
    days=sim_days)

FORECAST = dict(split=SPLIT, train_days=len(train), test_days=len(test),
                test_period=(test["날짜"].min(), test["날짜"].max()),
                scores={k: round(v, 1) for k, v in scores.items()}, chosen=CHOSEN,
                ai=res_ai, formula=res_formula, rows=test_rows, cost=COST, buffer=BUFFER,
                next_week=next_rows)

# ---------------------------------------------------------------- HTML
DATA = {"period": period, "base_days": len(base), "threshold": THRESHOLD, "cards": cards,
        "forecast": FORECAST, "briefing": BRIEFING, "sim": SIM, "colors": {"accent": ACCENT, "warn": WARN, "gray": GRAY, "ink": INK}}
data_json = json.dumps(DATA, ensure_ascii=False).replace("</", "<\\/")

BADGE_CLASS = {"맞음": "ok", "반만": "half", "틀림": "no", "메모에 없음": "half"}


def card_html(i: int, c: dict) -> str:
    head = f"믿음 {c['no']}" if c["no"] else "메모에 없던 규칙"
    if c.get("wide"):
        nums = (f'<p class="nums"><b>{html.escape(c["labels"][0])}</b> {c["values"][0]}명 · '
                f'<b>{html.escape(c["labels"][1])}</b> {c["values"][1]}명</p>')
        h = max(220, 28 * len(c["labels"]))
    else:
        nums = (f'<p class="nums"><b>{html.escape(c["labels"][0])}</b> {c["values"][0]}명'
                f'<span class="days">({c["days"][0]}일)</span> · '
                f'<b>{html.escape(c["labels"][1])}</b> {c["values"][1]}명'
                f'<span class="days">({c["days"][1]}일)</span></p>')
        h = 120
    return f"""
    <article class="card{' wide' if c.get('wide') else ''}{' extra' if not c['no'] else ''}">
      <div class="card-top"><span class="tag">{head}</span>
        <span class="badge {BADGE_CLASS[c['badge']]}">{c['badge']}</span></div>
      <h3>{html.escape(c['title'])}</h3>
      <blockquote>{html.escape(c['quote'])}</blockquote>
      {nums}
      <div class="chart" style="height:{h}px"><canvas id="chart{i}" aria-label="{html.escape(c['title'])} 막대 그래프"></canvas></div>
      <p class="note">{html.escape(c['note'])}</p>
    </article>"""


cards_html = "".join(card_html(i, c) for i, c in enumerate(cards))


def won(n: int) -> str:
    return f"{n:,}원"


def model_row(name: str) -> str:
    chosen = name == CHOSEN
    return (f'<div class="model{" chosen" if chosen else ""}"><span class="mname">{name}</span>'
            f'<span class="mscore">하루 평균 <b>{FORECAST["scores"][name]}</b>인분 차이</span>'
            f'{"<span class=\"badge ok\">우리 예보관</span>" if chosen else ""}</div>')


event_html = "".join(
    f'<li><b>{t["label"]} {html.escape(t["event"])}</b> — 실제 {t["actual"]}명 · '
    f'{CHOSEN} 예보 {t["ai"]}명(준비 {t["ai_prep"]}인분) · 영양사님 공식 {t["formula"]}명(준비 {t["formula_prep"]}인분)</li>'
    for t in event_rows)


def stat_card(title: str, ai_val: str, f_val: str, ai_sub: str = "", f_sub: str = "") -> str:
    return f"""
      <article class="card stat">
        <h3>{title}</h3>
        <div class="pair">
          <div><span class="who">AI(+{BUFFER}인분)</span><span class="big">{ai_val}</span><span class="sub">{ai_sub}</span></div>
          <div><span class="who">영양사님 공식</span><span class="big">{f_val}</span><span class="sub">{f_sub}</span></div>
        </div>
      </article>"""


def day_card(n: dict) -> str:
    chips = [n["weather"], n["menu"]] + ([n["event"]] if n["event"] else []) + (["월급날"] if n["payday"] else [])
    chips_html = "".join(f'<span class="chip">{html.escape(c)}</span>' for c in chips)
    mark_cls = " top" if "많은" in n["mark"] else (" low" if "적은" in n["mark"] else "")
    mark_html = f'<span class="mark{mark_cls}">{n["mark"]}</span>' if n["mark"] else ""
    return f"""
      <article class="day{mark_cls}">
        <div class="day-when"><span class="dwd">{n['weekday']}</span><span class="ddate">{n['label']}</span>{mark_html}</div>
        <div class="dbig">{n['pred']}<small>명</small></div>
        <div class="day-prep"><div class="dprep">준비 {n['prep']}인분</div>
          <div class="dformula">영양사님 공식이면 {n['formula']}인분</div></div>
        <div class="chips">{chips_html}</div>
        <p class="dcomment">{html.escape(n['comment'])}</p>
      </article>"""


brief_rows_html = "".join(
    f"<tr><td>{t['date']}</td><td>{t['weekday']}</td><td>{html.escape(t['menu'])}</td>"
    f"<td class='num'><b>{t['pred']}명</b></td><td class='num'>{t['prep']}인분</td><td class='num'>{t['formula']}인분</td></tr>"
    for t in brief_table)
briefing_html = f"""
  <section id="briefing">
    <h2>아침 브리핑</h2>
    <p class="lead">영양사님께 메신저로 그대로 보낼 글이에요. 단추를 누르면 글과 표가 함께 복사됩니다.</p>
    <div class="brief-box" id="brief-box">
      {''.join(f'<p>{html.escape(line)}</p>' for line in brief_lines)}
      <div class="tbl-wrap"><table class="brief-tbl">
        <thead><tr><th>날짜</th><th>요일</th><th>메뉴</th><th>예보</th><th>준비 인분</th><th>공식이면</th></tr></thead>
        <tbody>{brief_rows_html}</tbody>
      </table></div>
    </div>
    <div class="copy-row"><button type="button" id="copy-btn">브리핑 복사</button><span id="copy-status" role="status"></span></div>

    <h3 class="daily-head">요일별 아침 메시지 — 매일 아침 하루 치씩</h3>
    <p class="lead">위 주간 브리핑을 날마다 나눈 글입니다. 그날 아침에 해당 카드만 복사해 보내시면 됩니다.</p>
    <div class="daily-grid">{''.join(f'''
      <article class="daily">
        <h4>{html.escape(m["title"])}</h4>
        <div class="daily-box" id="daily-box-{i}">{''.join(f'<p>{html.escape(line)}</p>' for line in m["lines"])}</div>
        <div class="copy-row"><button type="button" class="daily-btn" data-i="{i}">이 메시지 복사</button>
          <span class="copy-status" id="daily-status-{i}" role="status"></span></div>
      </article>''' for i, m in enumerate(daily))}
    </div>
  </section>
"""

next_html = f"""
  <section id="next-week">
    <p class="kicker">다음 주 예보 · {next_rows[0]['label']} – {next_rows[-1]['label']}</p>
    <h2 class="poster-title">이번 주<br>점심 예보</h2>
    <p class="lead">시험에서 이긴 우리 예보관({CHOSEN})에게 다음 주 계획을 물었습니다. 예보는 반올림, 준비 = 예보 + {BUFFER}인분.</p>
    <div class="week">{''.join(day_card(n) for n in next_rows)}
    </div>
  </section>
"""

A, F = FORECAST["ai"], FORECAST["formula"]
def sim_select(name: str, label: str) -> str:
    opts = "".join(f'<option value="{html.escape(o)}">{html.escape(o)}</option>' for o in SIM["options"][name])
    return f'<label class="fld"><span>{label}</span><select id="sim-{name}" data-key="{name}">{opts}</select></label>'


sim_html = f"""
  <section id="what-if">
    <h2>만약에 — 조건을 골라 보기</h2>
    <p class="lead">조건을 바꾸면 우리 예보관의 계산(절편 + 계수 × 값의 합)으로 예보가 바로 바뀝니다.
      처음 값은 기준 하루(화 · 맑음 · 22도 · 비빔밥 · 행사 없음 · 월급날 아님 · 출근 470명)입니다.</p>
    {f'<p class="sim-note">{html.escape(SIM_NOTE)}</p>' if SIM_NOTE else ''}
    <div class="sim">
      <div class="sim-form">
        {sim_select('요일', '요일')}
        {sim_select('날씨', '날씨')}
        {sim_select('메인메뉴', '메인메뉴')}
        {sim_select('행사', '행사')}
        <label class="fld"><span>월급날</span><select id="sim-월급날" data-key="월급날">
          <option value="0">아님</option><option value="1">맞음</option></select></label>
        <label class="fld"><span>출근 인원(명)</span><input id="sim-출근예정" data-key="출근예정" type="number" min="0" step="1" inputmode="numeric"></label>
        <label class="fld"><span>최고기온(도)</span><input id="sim-최고기온" data-key="최고기온" type="number" step="0.1" inputmode="decimal"></label>
      </div>
      <div class="sim-out" aria-live="polite">
        <div class="sim-big"><span id="sim-n">-</span>명 · 준비 <span id="sim-prep">-</span>인분</div>
        <p id="sim-diff" class="sim-diff"></p>
        <p id="sim-check" class="sim-check"></p>
      </div>
    </div>
    <div class="sim-days"><span class="sim-days-label">다음 주 하루 불러오기</span>
      {''.join(f'<button type="button" class="day-btn" data-i="{i}">{s["label"]}</button>' for i, s in enumerate(sim_days))}
      <button type="button" class="day-btn ghost" data-i="base">기준 하루로</button>
    </div>
  </section>
"""

forecast_html = f"""
  <section id="scoreboard">
    <h2>예보 성적표</h2>
    <p class="lead">{FORECAST['split']} 전 {FORECAST['train_days']}일로 배우고, 그 뒤 {FORECAST['test_days']}일
      ({FORECAST['test_period'][0]} ~ {FORECAST['test_period'][1]})로 시험했습니다. 시험 기간은 배울 때 쓰지 않았습니다.</p>

    <div class="card">
      <h3>예보관 두 명의 시험 성적</h3>
      {model_row('선형 회귀')}
      {model_row('LightGBM')}
      <p class="note"><b>복잡한 쪽이 늘 이기지는 않는다 — 시험으로 고른다.</b> 예보관 설정은 모두 같은 결과를 보려고 고정했습니다.</p>
    </div>

    <div class="card" style="margin-top:16px">
      <h3>시험 {FORECAST['test_days']}일 — 실제 · 우리 예보관({CHOSEN}) · 영양사님 공식</h3>
      <div class="chart" style="height:300px"><canvas id="testChart" aria-label="시험 기간 식수 선 그래프"></canvas></div>
      <ul class="events">{event_html}</ul>
    </div>

    <div class="grid" style="margin-top:16px">{stat_card('하루 평균 몇 인분 차이', f"{A['mae']}인분", f"{F['mae']}인분", '예보와 실제의 차이', '공식과 실제의 차이')}{stat_card('남은 밥(시험 기간 합)', f"{A['left']:,}인분", f"{F['left']:,}인분", won(A['left_won']), won(F['left_won']))}{stat_card('모자란 밥 = 컵라면을 드신 분', f"{A['short']:,}인분", f"{F['short']:,}인분", f"모자란 날 {A['short_days']}일", f"모자란 날 {F['short_days']}일")}
    </div>
    <p class="lead" style="margin-top:10px">AI 준비 = 예보(반올림) + {BUFFER}인분 · 영양사님 준비 = 공식(반올림). 1인분 원가 {COST:,}원(가정).</p>
  </section>
"""

page = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>한빛식당 밥 예보</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700&display=swap" rel="stylesheet">
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>
  /* 9-④ 포스터(식당 입구) 스타일 — 배경 · 글자 · 강조(주황) · 경고 4색만 */
  :root {{ --accent: {ACCENT}; --warn: {WARN}; --gray: {GRAY}; --bg: {BG}; --ink: {INK};
          --sub: rgba(28,25,23,0.72); --line: rgba(28,25,23,0.16); --tint: rgba(28,25,23,0.06); }}
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; padding: 0; }}
  body {{ font-family: 'Noto Sans KR', sans-serif; background: var(--bg); color: var(--ink);
         word-break: keep-all; overflow-wrap: break-word; font-size: 16px; line-height: 1.6; }}
  .wrap {{ max-width: 860px; margin: 0 auto; padding: 28px 18px 56px; }}

  /* 머리 — 제목을 크게 */
  header.top {{ text-align: center; padding: 12px 0 22px; border-bottom: 8px solid var(--accent); margin-bottom: 32px; }}
  header.top h1 {{ margin: 0 0 8px; font-size: clamp(44px, 11vw, 84px); font-weight: 700; line-height: 1.1; letter-spacing: -1px; }}
  header.top p {{ margin: 0; color: var(--sub); font-size: 15px; }}

  section {{ margin-bottom: 48px; }}
  section h2 {{ font-size: clamp(28px, 6vw, 40px); margin: 0 0 8px; line-height: 1.2; }}
  section .lead {{ color: var(--sub); margin: 0 0 18px; font-size: 15px; }}

  /* 이번 주 점심 예보 — 포스터 한가운데 */
  #next-week {{ text-align: center; }}
  .kicker {{ display: inline-block; margin: 0 0 10px; padding: 4px 16px; border: 2px solid var(--ink); border-radius: 999px;
            font-size: 16px; font-weight: 700; }}
  .poster-title {{ font-size: clamp(56px, 16vw, 120px) !important; font-weight: 700; line-height: 1.02 !important;
                  letter-spacing: -2px; margin: 0 0 14px !important; color: var(--accent); }}
  .week {{ display: flex; flex-direction: column; gap: 0; border-top: 4px solid var(--ink); text-align: left; }}
  .day {{ display: grid; grid-template-columns: 1fr auto; grid-template-areas: "when big" "prep prep" "chips chips" "cmt cmt";
         gap: 4px 16px; align-items: center; padding: 16px 4px; border-bottom: 2px solid var(--ink); }}
  @media (min-width: 640px) {{
    .day {{ grid-template-columns: 150px 1fr auto; grid-template-areas: "when big prep" "chips chips chips" "cmt cmt cmt"; }}
  }}
  .day.top {{ background: rgba(232,101,10,0.10); }}
  .day-when {{ grid-area: when; display: flex; flex-direction: column; align-items: flex-start; gap: 2px; }}
  .dwd {{ font-size: 40px; font-weight: 700; line-height: 1; }}
  .ddate {{ font-size: 16px; color: var(--sub); font-weight: 500; }}
  .mark {{ font-size: 14px; font-weight: 700; padding: 1px 10px; border-radius: 999px; color: #fff; background: var(--gray); margin-top: 4px; }}
  .mark.top {{ background: var(--accent); }}
  .dbig {{ grid-area: big; font-size: clamp(56px, 15vw, 96px); font-weight: 700; line-height: 1; text-align: right; }}
  .dbig small {{ font-size: 0.35em; margin-left: 4px; font-weight: 700; }}
  .day.top .dbig {{ color: var(--accent); }}
  .day-prep {{ grid-area: prep; text-align: right; }}
  .dprep {{ font-size: 20px; font-weight: 700; color: var(--accent); }}
  .dformula {{ font-size: 14px; color: var(--sub); }}
  .chips {{ grid-area: chips; display: flex; flex-wrap: wrap; gap: 6px; }}
  .chip {{ font-size: 14px; padding: 1px 12px; border-radius: 999px; border: 1.5px solid var(--ink); color: var(--ink); font-weight: 500; }}
  .dcomment {{ grid-area: cmt; margin: 2px 0 0; font-size: 15px; color: var(--sub); }}

  /* 아침 브리핑 */
  .brief-box {{ border: 2px solid var(--ink); border-radius: 4px; padding: 16px 18px; background: var(--bg); }}
  .brief-box p {{ margin: 0 0 10px; font-size: 16px; }}
  .tbl-wrap {{ max-width: 100%; overflow-x: auto; margin-top: 6px; }}
  .brief-tbl {{ width: 100%; border-collapse: collapse; font-size: 15px; }}
  .brief-tbl th, .brief-tbl td {{ padding: 6px 6px; border-bottom: 1px solid var(--line); text-align: left; white-space: nowrap; }}
  .brief-tbl th {{ border-bottom: 2px solid var(--ink); font-size: 14px; }}
  .brief-tbl td.num {{ text-align: right; }}
  .copy-row {{ display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-top: 12px; }}
  #copy-btn {{ font-family: inherit; font-size: 17px; font-weight: 700; color: #fff; background: var(--accent);
              border: 0; border-radius: 999px; padding: 10px 24px; cursor: pointer; }}
  #copy-btn:focus-visible {{ outline: 3px solid var(--ink); outline-offset: 2px; }}
  #copy-status {{ font-size: 15px; color: var(--sub); }}
  @media (max-width: 420px) {{ .brief-tbl {{ font-size: 14px; }} .brief-tbl th, .brief-tbl td {{ padding: 6px 3px; }} }}

  .daily-head {{ font-size: 22px; margin: 28px 0 4px; }}
  .daily-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 14px; }}
  .daily {{ border: 2px solid var(--ink); border-radius: 4px; padding: 14px 16px; min-width: 0; }}
  .daily h4 {{ margin: 0 0 8px; font-size: 18px; color: var(--accent); }}
  .daily-box p {{ margin: 0 0 8px; font-size: 15px; }}
  .daily-btn {{ font-family: inherit; font-size: 15px; font-weight: 700; color: var(--ink); background: var(--bg);
               border: 2px solid var(--accent); border-radius: 999px; padding: 8px 18px; cursor: pointer; }}
  .daily-btn:hover {{ background: var(--accent); color: #fff; }}
  .daily-btn:focus-visible {{ outline: 3px solid var(--ink); outline-offset: 2px; }}
  .copy-status {{ font-size: 15px; color: var(--sub); }}
  @media (max-width: 420px) {{ .daily-grid {{ grid-template-columns: 1fr; }} }}

  /* '만약에' 시뮬레이터 */
  .sim {{ display: grid; grid-template-columns: 1fr; gap: 16px; border: 2px solid var(--ink); border-radius: 4px; padding: 16px; }}
  @media (min-width: 720px) {{ .sim {{ grid-template-columns: 1.2fr 1fr; align-items: center; }} }}
  .sim-form {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px 12px; }}
  .fld {{ display: flex; flex-direction: column; gap: 2px; min-width: 0; }}
  .fld span {{ font-size: 14px; font-weight: 700; }}
  .fld select, .fld input {{ font-family: inherit; font-size: 16px; padding: 8px 10px; border: 2px solid var(--ink); border-radius: 4px;
                             background: var(--bg); color: var(--ink); width: 100%; min-width: 0; }}
  .fld select:focus-visible, .fld input:focus-visible {{ outline: 3px solid var(--accent); outline-offset: 1px; }}
  .sim-out {{ text-align: center; }}
  .sim-big {{ font-size: clamp(30px, 8vw, 44px); font-weight: 700; line-height: 1.2; }}
  #sim-n {{ color: var(--accent); font-size: 1.4em; }}
  .sim-diff {{ margin: 8px 0 0; font-size: 17px; font-weight: 500; }}
  .sim-check {{ margin: 6px 0 0; font-size: 14px; color: var(--sub); min-height: 1em; }}
  .sim-note {{ font-size: 15px; font-weight: 700; color: var(--warn); margin: 0 0 10px; }}
  .sim-days {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 12px; }}
  .sim-days-label {{ font-size: 15px; font-weight: 700; margin-right: 4px; }}
  .day-btn {{ font-family: inherit; font-size: 15px; font-weight: 700; padding: 8px 14px; border-radius: 999px; cursor: pointer;
             border: 2px solid var(--accent); background: var(--bg); color: var(--ink); }}
  .day-btn:hover, .day-btn.on {{ background: var(--accent); color: #fff; }}
  .day-btn.ghost {{ border-color: var(--ink); }}
  .day-btn.ghost:hover {{ background: var(--ink); }}
  .day-btn:focus-visible {{ outline: 3px solid var(--ink); outline-offset: 2px; }}

  /* 나머지 구역 카드 */
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 16px; }}
  .card {{ background: var(--bg); border-radius: 4px; padding: 18px; border: 2px solid var(--ink); min-width: 0; }}
  .card.wide {{ grid-column: 1 / -1; }}
  .card.extra {{ border-style: dashed; }}
  .card-top {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
  .tag {{ font-size: 14px; color: var(--sub); font-weight: 500; }}
  .badge {{ font-size: 14px; font-weight: 700; padding: 2px 12px; border-radius: 999px; color: #fff; white-space: nowrap; }}
  .badge.ok {{ background: var(--accent); }}
  .badge.half {{ background: var(--gray); }}
  .badge.no {{ background: var(--warn); }}
  .card h3 {{ margin: 8px 0 6px; font-size: 19px; }}
  blockquote {{ margin: 0 0 10px; padding: 6px 12px; border-left: 4px solid var(--accent); color: var(--sub); font-size: 15px; }}
  .nums {{ margin: 0 0 8px; font-size: 16px; }}
  .days {{ color: var(--sub); font-size: 14px; margin-left: 2px; }}
  .chart {{ position: relative; width: 100%; }}
  .note {{ margin: 8px 0 0; font-size: 15px; }}
  .model {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px 12px; padding: 10px 0; border-bottom: 1px solid var(--line); }}
  .model .mname {{ font-weight: 700; min-width: 90px; }}
  .model.chosen .mscore b {{ color: var(--accent); }}
  .events {{ margin: 12px 0 0; padding-left: 18px; font-size: 15px; }}
  .events li {{ margin-bottom: 4px; }}
  .stat .pair {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
  .stat .pair > div {{ display: flex; flex-direction: column; }}
  .stat .who {{ font-size: 14px; color: var(--sub); }}
  .stat .big {{ font-size: 30px; font-weight: 700; line-height: 1.3; }}
  .stat .pair > div:first-child .big {{ color: var(--accent); }}
  .stat .sub {{ font-size: 14px; color: var(--sub); }}
  @media (max-width: 420px) {{
    .grid {{ grid-template-columns: 1fr; }}
    .dwd {{ font-size: 32px; }}
  }}

  /* 인쇄 — A4 세로 한 장: 머리와 '이번 주 점심 예보'만 */
  @page {{ size: A4 portrait; margin: 12mm; }}
  @media print {{
    * {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
    body {{ font-size: 12pt; }}
    .wrap {{ max-width: none; padding: 0; }}
    #briefing, #what-if, #scoreboard, #belief-check {{ display: none !important; }}
    section {{ margin-bottom: 0; }}
    header.top {{ padding: 0 0 4mm; margin-bottom: 5mm; border-bottom-width: 2.5mm; }}
    header.top h1 {{ font-size: 40pt; }}
    header.top p {{ font-size: 10pt; }}
    .kicker {{ font-size: 12pt; margin-bottom: 2mm; }}
    .poster-title {{ font-size: 60pt !important; margin-bottom: 4mm !important; }}
    #next-week .lead {{ font-size: 10pt; margin-bottom: 3mm; }}
    .day {{ grid-template-columns: 34mm 1fr auto; grid-template-areas: "when big prep" "chips chips chips";
           padding: 2.5mm 1mm; break-inside: avoid; }}
    .dwd {{ font-size: 26pt; }}
    .ddate, .dformula, .chip, .mark {{ font-size: 10pt; }}
    .dbig {{ font-size: 44pt; }}
    .dprep {{ font-size: 15pt; }}
    .dcomment {{ display: none; }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <header class="top">
    <h1>한빛식당 밥 예보</h1>
    <p>(가상) 한빛정밀(주) 본사 구내식당 · 기록 기간 {period[0]} ~ {period[1]} · 만든 사람 총무팀 최 대리(가상)</p>
  </header>
{briefing_html}{next_html}{sim_html}{forecast_html}
  <section id="belief-check">
    <h2>영양사님 감 검증</h2>
    <p class="lead">출근 인원이 다른 날도 견줄 수 있게 '출근 100명당 식수'(식수 ÷ 출근예정 × 100)로 비교했습니다.
      행사가 없고 월급날이 아닌 날 {len(base)}일만 썼습니다(월급날 카드는 월급날 모두와 견줌).
      100명당 {THRESHOLD:g}명 이상 차이 나면 '차이 있음' — 믿음대로면 맞음, {THRESHOLD:g}명 안쪽이면 반만, 반대면 틀림.</p>
    <div class="grid">{cards_html}
    </div>
  </section>
</div>

<script type="application/json" id="page-data">{data_json}</script>
<script>
(function () {{
  const D = JSON.parse(document.getElementById('page-data').textContent);
  const C = D.colors;
  Chart.defaults.font.family = "'Noto Sans KR', sans-serif";
  Chart.defaults.font.size = 14;
  D.cards.forEach(function (c, i) {{
    const el = document.getElementById('chart' + i);
    if (!el) return;
    const wide = c.labels.length > 2;
    const colors = c.labels.map(function (lab, j) {{
      if (wide) return lab === '돈가스' ? C.accent : C.gray;
      return j === 0 ? C.accent : C.gray;
    }});
    new Chart(el, {{
      type: 'bar',
      data: {{ labels: c.labels, datasets: [{{ data: c.values, backgroundColor: colors, borderRadius: 4 }}] }},
      options: {{
        indexAxis: 'y', responsive: true, maintainAspectRatio: false, animation: false,
        plugins: {{ legend: {{ display: false }},
          tooltip: {{ callbacks: {{ label: function (t) {{ return '100명당 ' + t.parsed.x + '명 (' + c.days[t.dataIndex] + '일)'; }} }} }} }},
        scales: {{ x: {{ beginAtZero: true, suggestedMax: 100, ticks: {{ callback: function (v) {{ return v + '명'; }} }} }},
                  y: {{ grid: {{ display: false }} }} }}
      }}
    }});
  }});

  // '만약에' 시뮬레이터 — 절편 + Σ(계수 × 값), fetch 없음
  const S = D.sim;
  const keys = ['요일', '날씨', '메인메뉴', '행사', '월급날', '출근예정', '최고기온'];
  const el = {{}};
  keys.forEach(function (k) {{ el[k] = document.getElementById('sim-' + k); }});
  function halfUp(x) {{ return Math.floor(x + 0.5); }}
  function predict(day) {{
    let total = S.intercept;
    Object.keys(S.coefs).forEach(function (col) {{
      let v;
      if (S.num_cols.indexOf(col) >= 0) {{ v = Number(day[col]) || 0; }}
      else {{ const i = col.indexOf('_'); v = String(day[col.slice(0, i)]) === col.slice(i + 1) ? 1 : 0; }}
      total += S.coefs[col] * v;
    }});
    return total;
  }}
  function readDay() {{
    return {{ 요일: el['요일'].value, 날씨: el['날씨'].value, 메인메뉴: el['메인메뉴'].value, 행사: el['행사'].value,
             월급날: Number(el['월급날'].value), 출근예정: Number(el['출근예정'].value), 최고기온: Number(el['최고기온'].value) }};
  }}
  let loaded = null;
  function render() {{
    const n = halfUp(predict(readDay()));
    document.getElementById('sim-n').textContent = n;
    document.getElementById('sim-prep').textContent = n + S.buffer;
    const d = n - S.base_pred;
    document.getElementById('sim-diff').textContent =
      d === 0 ? '기준 하루(' + S.base_pred + '명)와 같음' : '기준 하루보다 ' + Math.abs(d) + '명 ' + (d > 0 ? '많음' : '적음');
    const chk = document.getElementById('sim-check');
    if (loaded !== null && loaded.card !== null) {{
      chk.textContent = loaded.label + " '다음 주 예보' 카드: " + loaded.card + '명 — ' + (loaded.card === n ? '같아요' : '조건을 바꿔서 달라졌어요');
    }} else {{ chk.textContent = ''; }}
  }}
  function fill(day) {{ keys.forEach(function (k) {{ el[k].value = String(day[k]); }}); }}
  keys.forEach(function (k) {{
    el[k].addEventListener('input', render); el[k].addEventListener('change', render);
  }});
  document.querySelectorAll('.day-btn').forEach(function (b) {{
    b.addEventListener('click', function () {{
      document.querySelectorAll('.day-btn').forEach(function (x) {{ x.classList.remove('on'); }});
      if (b.dataset.i === 'base') {{ loaded = null; fill(S.base); }}
      else {{ loaded = S.days[Number(b.dataset.i)]; fill(loaded.day); b.classList.add('on'); }}
      render();
    }});
  }});
  fill(S.base); render();

  // 아침 브리핑 — 복사 단추
  function copyText(text, boxId, btn, status) {{
    const label = btn.textContent;
    function copied() {{
      btn.textContent = '복사됨'; status.textContent = '';
      setTimeout(function () {{ btn.textContent = label; }}, 2000);
    }}
    function selectFallback() {{
      const range = document.createRange();
      range.selectNodeContents(document.getElementById(boxId));
      const sel = window.getSelection(); sel.removeAllRanges(); sel.addRange(range);
      status.textContent = '선택됨 — Ctrl+C';
    }}
    if (navigator.clipboard && window.isSecureContext) {{
      navigator.clipboard.writeText(text).then(copied, selectFallback);
    }} else {{
      selectFallback();
    }}
  }}
  const btn = document.getElementById('copy-btn');
  btn.addEventListener('click', function () {{
    copyText(D.briefing.text, 'brief-box', btn, document.getElementById('copy-status'));
  }});
  document.querySelectorAll('.daily-btn').forEach(function (b) {{
    b.addEventListener('click', function () {{
      const i = Number(b.dataset.i);
      copyText(D.briefing.daily[i].text, 'daily-box-' + i, b, document.getElementById('daily-status-' + i));
    }});
  }});

  // 예보 성적표 — 시험 기간 선 그래프
  const F = D.forecast;
  const ev = F.rows.map(function (r) {{ return !!r.event; }});
  new Chart(document.getElementById('testChart'), {{
    type: 'line',
    data: {{
      labels: F.rows.map(function (r) {{ return r.label; }}),
      datasets: [
        {{ label: '실제', data: F.rows.map(function (r) {{ return r.actual; }}), borderColor: C.ink, backgroundColor: C.ink,
          borderWidth: 2, pointRadius: ev.map(function (e) {{ return e ? 7 : 3; }}),
          pointBackgroundColor: ev.map(function (e) {{ return e ? C.warn : C.ink; }}),
          pointBorderColor: ev.map(function (e) {{ return e ? C.warn : C.ink; }}) }},
        {{ label: '우리 예보관(' + F.chosen + ')', data: F.rows.map(function (r) {{ return r.ai; }}),
          borderColor: C.accent, backgroundColor: C.accent, borderWidth: 2, pointRadius: 2 }},
        {{ label: '영양사님 공식', data: F.rows.map(function (r) {{ return r.formula; }}),
          borderColor: C.gray, backgroundColor: C.gray, borderWidth: 2, borderDash: [6, 4], pointRadius: 2 }}
      ]
    }},
    options: {{
      responsive: true, maintainAspectRatio: false, animation: false,
      interaction: {{ mode: 'index', intersect: false }},
      plugins: {{ legend: {{ position: 'bottom', labels: {{ boxWidth: 14 }} }},
        tooltip: {{ callbacks: {{ afterTitle: function (items) {{ const r = F.rows[items[0].dataIndex]; return r.event ? r.event : ''; }},
                                   label: function (t) {{ return t.dataset.label + ' ' + t.parsed.y + '명'; }} }} }} }},
      scales: {{ y: {{ ticks: {{ callback: function (v) {{ return v + '명'; }} }} }},
                x: {{ ticks: {{ maxRotation: 0, autoSkip: true }} }} }}
    }}
  }});
}})();
</script>
</body>
</html>
"""

OUT.write_text(page, encoding="utf-8")

# ---------------------------------------------------------------- 콘솔 요약
print(f"기간 {period[0]} ~ {period[1]} · 전체 {len(df)}일 · 보통 날(행사 없음 · 월급날 아님) {len(base)}일")
for c in cards:
    head = f"믿음 {c['no']}" if c["no"] else "월급날"
    if c.get("wide"):
        print(f"{head} {c['title']}: " + " · ".join(f"{n} {v}({d}일)" for n, v, d in zip(c["labels"], c["values"], c["days"]))
              + f" → 1·2등 차이 {c['diff']} → {c['badge']}")
    else:
        print(f"{head} {c['title']}: {c['labels'][0]} {c['values'][0]}({c['days'][0]}일) vs "
              f"{c['labels'][1]} {c['values'][1]}({c['days'][1]}일) · 차이 {c['diff']} → {c['badge']}")
print(f"\n[예보관 시험] 배우는 기간 {len(train)}일 · 시험 기간 {len(test)}일 ({FORECAST['test_period'][0]} ~ {FORECAST['test_period'][1]})")
print(f"  재료 열 {len(FEATURES)}개 · 최고기온 빈칸 → {TEMP_MEDIAN}")
for k, v in FORECAST["scores"].items():
    print(f"  {k}: 하루 평균 {v}인분 차이")
print(f"  우리 예보관: {CHOSEN}")
for t in event_rows:
    print(f"  {t['label']} {t['event']}: 실제 {t['actual']} · AI 예보 {t['ai']}(준비 {t['ai_prep']}) · 공식 {t['formula']}(준비 {t['formula_prep']})")
print(f"  AI   : 평균 차이 {A['mae']} · 남은 밥 {A['left']}인분({A['left_won']:,}원) · 모자란 밥 {A['short']}인분 · 모자란 날 {A['short_days']}일")
print(f"  공식 : 평균 차이 {F['mae']} · 남은 밥 {F['left']}인분({F['left_won']:,}원) · 모자란 밥 {F['short']}인분 · 모자란 날 {F['short_days']}일")
print(f"\n[다음 주 예보] 우리 예보관 {CHOSEN}")
for n in next_rows:
    print(f"  {n['label']}({n['weekday']}) {n['menu']}: 예보 {n['pred']}명 · 준비 {n['prep']}인분 · 공식 {n['formula']}인분"
          f" · 차이 {n['gap']:+d} {n['mark']}")
    print(f"     {n['comment']}")
print("\n[아침 브리핑]")
print(BRIEFING["text"])
for m in BRIEFING["daily"]:
    print(f"\n  [{m['title']}]")
    for line in m["lines"]:
        print("   ", line)
print("\n[만약에 시뮬레이터]", "기준 하루 예보", SIM["base_pred"], "명 · 메모:", SIM["note"] or "우리 예보관 = 선형 회귀")
for lab, a, b in sim_check:
    print(f"  {lab}: 시뮬레이터 식 {a}명 · 카드 {b}명 · {'같음' if a == b else '다름'}")
sections = re.findall(r'<section id="([^"]+)"', page)
print("구역 순서:", " → ".join(["머리"] + sections))
print(f"→ {OUT.as_posix()}")
