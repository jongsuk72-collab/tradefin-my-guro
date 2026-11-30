"""1일차: payment_terms_raw 표기 → 표준 결제조건 코드 매핑표 (원본은 읽기만).

실행: uv run python scripts/d1_code_table.py
결과: workbench/day1/outputs/d1_code_table.csv (utf-8-sig, 엑셀용)

규칙은 위에서부터 차례로 보고, 처음 맞는 규칙 하나만 씁니다.
코드를 정할 단어가 없거나 7개 코드 어디에도 맞지 않으면 '검토 필요'로 둡니다(추측하지 않음).
"""
import csv
import re
import sys
from collections import Counter

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
SRC = "data/day1/d1_buyers_raw.xlsx"
OUT = "workbench/day1/outputs/d1_code_table.csv"
REVIEW = "검토 필요"

# (정규식, 표준 코드, 판단 근거, 확신) — 정규화(앞뒤 공백 제거·소문자) 뒤 텍스트에 적용
RULES = [
    (r"30\s*%.*advance.*70\s*%", "TT_SPLIT_30_70",
     "'30% T/T advance' + '70% … after B/L' = 선수금 30% + 잔금 70%", "높음"),
    (r"%.*advance", REVIEW,
     "'advance'(선수) + 'O/A'(후불) 혼합인데 비율이 30/70이 아님 → 7개 코드에 맞는 것 없음", "낮음"),
    (r"t/?t\s*30\s*[/:]\s*70", "TT_SPLIT_30_70",
     "'T/T 30/70' 관행 표기 = 선수 30% + 잔금 70% (잔금 시점은 표기 없음)", "높음"),
    (r"in advance|before shipment", "TT_ADV",
     "'in advance' 또는 'before shipment' = 선적 전 송금", "높음"),
    (r"usance", "LC_USANCE", "'Usance L/C' = 기한부 신용장", "높음"),
    (r"(l/?c|신용장).*(sight|일람불)", "LC_SIGHT",
     "'L/C'(신용장) + 'at sight'(일람불)", "높음"),
    (r"l/?c\s*\d+\s*days", "LC_USANCE",
     "'L/C' + 'N days' → 기한부로 보이나 'usance' 단어가 없어 유효기간일 가능성 배제 못 함", "낮음"),
    # (?=\b|\d): 'O/A30'·'DA90'처럼 숫자가 바로 붙은 표기도 잡기 위함 (\b만으로는 'A3' 사이를 못 잡음)
    (r"\bd/?p(?=\b|\d)|documents against payment", "DP", "'D/P' = 지급인도", "높음"),
    (r"\bd/?a(?=\b|\d)|documents against acceptance", "DA",
     "'D/A' 또는 'Documents against acceptance' = 인수인도", "높음"),
    (r"\bo/?a(?=\b|\d)|open acc", "OA", "'O/A' 또는 'Open account' = 외상(사후송금)", "높음"),
    (r"^net\s*\d+", "OA", "'Net N (days)' = 송장 후 N일 후불 = 외상", "높음"),
    (r"t/?t.*after\s*b/?l", "OA",
     "'T/T N days after B/L' = 선적(B/L) 후 N일 사후송금 = 외상", "높음"),
    (r"t/?t\s*\d+\s*days", "OA",
     "'T/T N days' = 사후송금으로 보이나 기산점(B/L·송장)이 없음", "낮음"),
]


# 사람 판단(규칙보다 우선) — 원래 표기 그대로 : (표준 코드, 판단 근거). 확신 열은 규칙 결과를 그대로 둠.
HUMAN = " (사람 판단)"
OVERRIDES = {
    "10% T/T advance + 90% O/A 90 days": ("OA", "90%의 OA이기 때문에 OA로 판정"),
    "TT": ("TT_ADV", "TT라고 단순히 쓰여 있는 표기는 TT_ADV로 하기로 함"),
    "tt": ("TT_ADV", "'TT'와 동일함"),
}


def classify(raw):
    if raw in OVERRIDES:
        code, why = OVERRIDES[raw]
        return code, why + HUMAN, classify_rule(raw)[2]
    return classify_rule(raw)


def classify_rule(raw):
    t = raw.strip().lower()
    for pat, code, why, conf in RULES:
        if re.search(pat, t):
            return code, why, conf
    return REVIEW, "결제 시점을 정할 단어가 없음('T/T'만 있음: 선수금인지 사후송금인지 알 수 없음)", "낮음"


rows = list(openpyxl.load_workbook(SRC, read_only=True)["buyers"].iter_rows(values_only=True))
i = rows[0].index("payment_terms_raw")
counts = Counter(r[i] for r in rows[1:])
raws = sorted(counts, key=lambda v: (v.strip().lower(), v))

table = [(raw, *classify(raw)) for raw in raws]
with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f, quoting=csv.QUOTE_ALL)  # 앞뒤 공백이 있는 원래 표기를 그대로 보존
    w.writerow(["원래 표기", "표준 코드", "판단 근거(어느 단어로)", "확신(높음/낮음)"])
    w.writerows(table)

# 검산: 고유 표기 전부가 한 번씩 들어갔는지, 코드별 표기 수·행 수
assert len(table) == len(counts) and {t[0] for t in table} == set(counts)
by_code = Counter()
by_rows = Counter()
for raw, code, _, conf in table:
    by_code[(code, conf)] += 1
    by_rows[code] += counts[raw]
print(f"고유 표기 {len(table)} · 데이터 행 {sum(counts.values())}")
for (code, conf), n in sorted(by_code.items()):
    print(f"{code:15s} {conf}  표기 {n}")
print("코드별 행 수:", dict(by_rows))
for raw, code, why, conf in table:
    if conf == "낮음":
        print(f"  [낮음] {raw!r} ({counts[raw]}행) → {code}")
