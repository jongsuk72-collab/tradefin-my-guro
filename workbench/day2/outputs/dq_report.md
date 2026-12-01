# 데이터 품질 보고서 — buyers 정제 전·후 (2일차)

- 입력: `data/checkpoints/d2_start.xlsx` › `buyers` (읽기만) · `workbench/day2/data/fx_krw_daily.csv`
- 출력: `workbench/day2/outputs/d2_buyers_clean.csv`
- 규칙: `workbench/day2/rules/정제규칙.md` 1–7칸 · 코드: `scripts/clean_buyers.py` (`uv run python scripts/clean_buyers.py`)
- 기준일: 2026-08-31 · 행 수: 전 150 → 후 150 · 열 수: 전 28 → 후 25

## 1) 통화 (규칙 1)

| 원문 표기 | 건수 | ccy_clean |
|---|---|---|
| `USD` | 81 | USD |
| `EUR` | 18 | EUR |
| `US$` | 15 | USD |
| `usd` | 14 | USD |
| `JPY` | 8 | JPY |
| `CNY` | 5 | CNY |
| `euro` | 5 | EUR |
| `RMB` | 2 | CNY |
| `yen` | 2 | JPY |

전 9종 → 후 4종: USD 110 · EUR 23 · JPY 10 · CNY 7

## 2) 숫자 변환 (규칙 2)

| 열 | 전: 타입 | 후: 타입 |
|---|---|---|
| ar_balance | int 140 · str 9 · float 1 | float 150 |
| ar_current | int 148 · str 2 | float 150 |
| ar_1_30 | int 148 · str 2 | float 150 |
| ar_31_60 | int 149 · float 1 | float 150 |
| ar_61_90 | int 150 | float 150 |
| ar_91p | int 150 | float 150 |

문자열 → 숫자 13건

| 바이어 | 열 | 원문 | 변환 |
|---|---|---|---|
| B005 | ar_balance | `' 195900 '` | 195,900.00 |
| B008 | ar_1_30 | `'6,850'` | 6,850.00 |
| B009 | ar_balance | `'CNY 317,000'` | 317,000.00 |
| B015 | ar_balance | `'7,680'` | 7,680.00 |
| B034 | ar_balance | `'200,520'` | 200,520.00 |
| B043 | ar_balance | `'155,200 CNY'` | 155,200.00 |
| B072 | ar_1_30 | `'8,320'` | 8,320.00 |
| B076 | ar_current | `'51,970'` | 51,970.00 |
| B083 | ar_balance | `'2,200'` | 2,200.00 |
| B086 | ar_balance | `'EUR 143,620'` | 143,620.00 |
| B091 | ar_current | `'7,980'` | 7,980.00 |
| B114 | ar_balance | `' 1458000 '` | 1,458,000.00 |
| B141 | ar_balance | `'47.0k'` | 47,000.00 |

## 3) 단위 의심 (규칙 4)

기준: `ar_balance × (KRW/통화) ÷ (KRW/USD) > credit_limit_usd × 10` → `unit_flag=1`, 잔액 ÷1,000

| 바이어 | 원문 통화 | 잔액(전) | USD(전) | 한도(USD) | 배수 | 잔액(후) |
|---|---|---|---|---|---|---|
| B072 | euro | 8,320,000 | 9,665,368.17 | 10,000 | 966.5 | 8,320.00 |

unit_flag=1: 1건

정제 후 버킷 합 점검 (`Σ(ar_current~ar_91p) ≠ amt_num`):

| 바이어 | 원문 | amt_num | 버킷 합 | 차이 |
|---|---|---|---|---|
| B141 | `'47.0k'` | 47,000.00 | 47,030.00 | -30.00 |

남은 차이는 규칙에 고치는 방법이 없어 그대로 두었습니다(확인 필요).

잔액 비중이 0~1을 벗어난 값(확인 필요 — 위 버킷 합 차이 때문):

| 바이어 | 열 | 값 |
|---|---|---|
| B141 | pct_current | 1.0006 |

## 4) 결측 (규칙 3)

| 재무 원값 열 | 빈칸 |
|---|---|
| current_assets | 18 |
| current_liabilities | 39 |
| total_liabilities | 18 |
| equity | 34 |
| revenue | 18 |
| accounts_receivable | 39 |
| operating_income | 37 |

`fin_missing=1`(유동자산·유동부채·총부채·자기자본·매출 중 하나라도 빈칸): **47건**

| 비율 열 | 계산식 | 대체 전 빈칸 | 중위수(대체값) | 채운 행 | 빈칸 유지 | 대체 후 빈칸 |
|---|---|---|---|---|---|---|
| current_ratio | 유동자산 ÷ 유동부채 | 39 | 1.4218 | 39 | – | 0 |
| debt_to_equity | 총부채 ÷ 자기자본 (자기자본 ≤ 0이면 빈칸) | 36 | 1.4579 | 34 | B013, B048 (자본잠식) | 2 |
| dso_buyer | 매출채권 ÷ 매출 × 365 | 39 | 66.4395 | 39 | – | 0 |
| op_margin | 영업이익 ÷ 매출 | 37 | 0.0654 | 37 | – | 0 |

규칙 밖이라 채우지 않은 빈칸(정의상 계산 불가):

| 열 | 빈칸 | 이유 |
|---|---|---|
| pct_current | 51 | 잔액 0 |
| pct_ar_31p | 51 | 잔액 0 |
| pct_91plus | 51 | 잔액 0 |
| avg_days_late | 11 | 12개월 인보이스 0건(원천 빈칸) |
| late_ratio | 11 | 12개월 인보이스 0건 |
| dispute_ratio | 11 | 12개월 인보이스 0건 |
| dpd_trend | 55 | 최근·직전 3개월 중 한쪽 빈칸 |

## 5) 자본잠식 (규칙 5)

`neg_equity=1`: 2건 — B013 (-15,126,000), B048 (-37,662,000). `debt_to_equity`는 빈칸으로 둠

## 6) 국가위험 (규칙 6)

| oecd_crc(전) | 건수 | country_risk | crc_unclassified |
|---|---|---|---|
| `-` | 57 | 0 | 1 |
| `2` | 35 | 2 | 0 |
| `3` | 40 | 3 | 0 |
| `4` | 4 | 4 | 0 |
| `5` | 7 | 5 | 0 |
| `6` | 7 | 6 | 0 |

전: int 93 · str 57 → 후: int 150

## 7) 환율 · 시차 (규칙 7)

| 통화 | 원/통화(기준일) | fx_chg_30d | 30일 전 관측일 · 값 | 60일 전 관측일 · 값 | fx_chg_30d_lag30 |
|---|---|---|---|---|---|
| USD | 1,368.2500 | -0.0477 | 2026-07-31 · 1436.81 | 2026-07-02 · 1538.05 | -0.0658 |
| EUR | 1,589.5000 | -0.0396 | 2026-07-31 · 1655.06 | 2026-07-02 · 1760.76 | -0.0600 |
| CNY | 203.6200 | -0.0433 | 2026-07-31 · 212.83 | 2026-07-02 · 226.56 | -0.0606 |
| JPY | 8.5655 | -0.0512 | 2026-07-31 · 902.75 | 2026-07-02 · 955.9 | -0.0556 |

- 엔화는 시트 값이 100엔당 원이라 ÷100 해서 환산했습니다.
- 30일 전 = 2026-08-01, 60일 전 = 2026-07-02. 관측이 없으면 직전 관측일 값을 썼습니다.
- 기준일 이후 날짜의 환율은 쓰지 않았습니다.

## 8) 결과 파일 열 빈칸 요약

| 열 | 빈칸 |
|---|---|
| buyer_id | 0 |
| payment_method | 0 |
| ccy_clean | 0 |
| amt_num | 0 |
| ar_balance_usd | 0 |
| pct_current | 51 |
| pct_ar_31p | 51 |
| pct_91plus | 51 |
| max_dpd | 0 |
| avg_days_late | 11 |
| late_ratio | 11 |
| dpd_trend | 55 |
| dispute_ratio | 11 |
| current_ratio | 0 |
| debt_to_equity | 2 |
| dso_buyer | 0 |
| op_margin | 0 |
| fin_missing | 0 |
| neg_equity | 0 |
| country_risk | 0 |
| crc_unclassified | 0 |
| unit_flag | 0 |
| fx_chg_30d | 0 |
| fx_chg_30d_lag30 | 0 |
| late_30d | 0 |

라벨 `late_30d`: 1 = 13건 / 0 = 137건 (원천 그대로, 특성 계산에 쓰지 않음)
