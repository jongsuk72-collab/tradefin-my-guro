"""2일차: buyers 정제 결과 검증.

먼저 정제를 돌린 뒤 검사합니다.
    uv run python scripts/clean_buyers.py
    uv run pytest workbench/day2/tests -q
"""

import csv
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
CLEAN_CSV = ROOT / "workbench" / "day2" / "outputs" / "d2_buyers_clean.csv"


@pytest.fixture(scope="module")
def rows():
    assert CLEAN_CSV.exists(), f"{CLEAN_CSV} 없음 — scripts/clean_buyers.py를 먼저 실행"
    with CLEAN_CSV.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_row_count(rows):
    assert len(rows) == 150


def test_buyer_id_unique(rows):
    ids = [r["buyer_id"] for r in rows]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    assert not dup, f"중복 buyer_id: {dup}"
    assert all(i.strip() for i in ids), "빈 buyer_id가 있음"


def test_currency_four_kinds(rows):
    kinds = {r["ccy_clean"] for r in rows}
    assert kinds == {"USD", "EUR", "JPY", "CNY"}, kinds


@pytest.mark.parametrize("col", ["amt_num", "ar_balance_usd"])
def test_amount_non_negative(rows, col):
    bad = []
    for r in rows:
        v = r[col]
        if v == "":
            bad.append((r["buyer_id"], "빈칸"))
        elif float(v) < 0:
            bad.append((r["buyer_id"], v))
    assert not bad, f"{col} 빈칸 또는 음수: {bad}"


def test_b072_unit_flag(rows):
    b072 = next(r for r in rows if r["buyer_id"] == "B072")
    assert b072["unit_flag"] == "1"
    assert float(b072["amt_num"]) == pytest.approx(8320.0)  # 8,320,000 ÷ 1,000
    others = [r["buyer_id"] for r in rows if r["unit_flag"] == "1" and r["buyer_id"] != "B072"]
    assert not others, f"B072 외 unit_flag=1: {others}"
