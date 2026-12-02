"""실습 C · 한빛식당(가상) 밥 예보 페이지를 만든다.

입력: workbench/day3/outputs/lunch_clean.csv (정제 결과) · labs/day3/lab-c/nutritionist_memo.md (믿음 글, 읽기만)
출력: workbench/day3/outputs/hanbit_lunch.html (손으로 고치지 않는다 — 이 스크립트가 계산해서 쓴다)
실행: uv run python scripts/lunch_page.py

지금 있는 구역: 머리 · 구역 1 '영양사님 감 검증'(안내서 「5. 감 검증」)
"""

import html
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")

CLEAN = Path("workbench/day3/outputs/lunch_clean.csv")
MEMO = Path("labs/day3/lab-c/nutritionist_memo.md")
OUT = Path("workbench/day3/outputs/hanbit_lunch.html")

THRESHOLD = 2.0  # 100명당 2명 — 사람이 정한 '차이 있음' 선

ACCENT = "#1f6feb"   # 강조색
WARN = "#d1453b"     # 경고색
GRAY = "#8a919c"     # 회색(반만 · 보조)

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

# ---------------------------------------------------------------- HTML
DATA = {"period": period, "base_days": len(base), "threshold": THRESHOLD, "cards": cards,
        "colors": {"accent": ACCENT, "warn": WARN, "gray": GRAY}}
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
  :root {{ --accent: {ACCENT}; --warn: {WARN}; --gray: {GRAY}; --bg: #f5f6f8; --card: #ffffff; --ink: #1d2330; --sub: #5b6472; }}
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; padding: 0; }}
  body {{ font-family: 'Noto Sans KR', sans-serif; background: var(--bg); color: var(--ink);
         word-break: keep-all; overflow-wrap: break-word; font-size: 16px; line-height: 1.6; }}
  .wrap {{ max-width: 1080px; margin: 0 auto; padding: 24px 16px 48px; }}
  header.top {{ padding: 8px 0 20px; border-bottom: 3px solid var(--accent); margin-bottom: 28px; }}
  header.top h1 {{ margin: 0 0 6px; font-size: 30px; font-weight: 700; }}
  header.top p {{ margin: 0; color: var(--sub); font-size: 15px; }}
  section h2 {{ font-size: 22px; margin: 0 0 6px; }}
  section .lead {{ color: var(--sub); margin: 0 0 16px; font-size: 15px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 16px; }}
  .card {{ background: var(--card); border-radius: 12px; padding: 18px; border: 1px solid #e3e6eb; min-width: 0; }}
  .card.wide {{ grid-column: 1 / -1; }}
  .card.extra {{ border-style: dashed; }}
  .card-top {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
  .tag {{ font-size: 14px; color: var(--sub); font-weight: 500; }}
  .badge {{ font-size: 14px; font-weight: 700; padding: 2px 12px; border-radius: 999px; color: #fff; white-space: nowrap; }}
  .badge.ok {{ background: var(--accent); }}
  .badge.half {{ background: var(--gray); }}
  .badge.no {{ background: var(--warn); }}
  .card h3 {{ margin: 8px 0 6px; font-size: 18px; }}
  blockquote {{ margin: 0 0 10px; padding: 6px 12px; border-left: 3px solid #d6dae0; color: var(--sub); font-size: 15px; }}
  .nums {{ margin: 0 0 8px; font-size: 16px; }}
  .days {{ color: var(--sub); font-size: 14px; margin-left: 2px; }}
  .chart {{ position: relative; width: 100%; }}
  .note {{ margin: 8px 0 0; font-size: 15px; }}
  @media (max-width: 420px) {{
    header.top h1 {{ font-size: 26px; }}
    .grid {{ grid-template-columns: 1fr; }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <header class="top">
    <h1>한빛식당 밥 예보</h1>
    <p>(가상) 한빛정밀(주) 본사 구내식당 · 기록 기간 {period[0]} ~ {period[1]} · 만든 사람 총무팀 최 대리(가상)</p>
  </header>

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
print(f"→ {OUT.as_posix()}")
