# Halden Industrial Supplies Ltd.(가상) — 대금 지급 위험 신호 점검

- 원문: `data/day1/reports/halden_fictional_annual_report.md` (가상 연차보고서, FY2026 = 2025-07-01 ~ 2026-06-30, 감사보고서일 2026-09-24)
- 관점: 수출기업 신용관리 분석가 · 60일 O/A 수출 지속 여부 판단 자료. **결정은 사람이 한다.**
- 작성일: 2026-11-30 · 비율 계산 코드: `scripts/d1_halden_ratios.py` (재무표 £'000 기준)
- 인용은 원문 그대로(영문), 위치는 보고서 내부 번호·쪽.

---

## 1. 체크리스트 8개 유형 점검 결과

| # | 유형 | 판정 | 심각도 |
|---|---|---|:---:|
| 1 | 계속기업 불확실성 | 있음 — 감사인·경영진 모두 '중요한 불확실성' 명시 | **상** |
| 2 | 유동성 부족 | 있음 — 현금 £1.1m, 최소 여유 £0.9m(2026-11), 당좌비율 0.73배 | **상** |
| 3 | 차입 약정 위반 | 있음 — 레버리지 약정 위반 후 조건부 면제(waiver) | **상** |
| 4 | 차입 만기 | 있음 — RCF 2027-03-31 만기, 연장 조건 미합의, 전액 유동부채 | **상** |
| 5 | 매출 감소·영업손실 | 있음 — 매출 −7.0%, 영업손실 £0.9m | **중** |
| 6 | 자본잠식 | **명시되지 않음** — 자본총계 £21.1m(자본금 £2.0m의 10.6배), 이익잉여금 양(+) | — |
| 7 | 결제조건 변경 | 있음 — 공급사 결제기간 60→90일, L/C→O/A 전환, SCF 한도 축소 | **상** |
| 8 | 구조조정 | **명시되지 않음** — 비용·운전자본 조치 언급만 있고 구조조정(인력·사업 정리, 채무조정) 기재 없음 | — |

## 2. 위험 신호 표

| 신호 | 원문 인용 | 위치 | 심각도 |
|---|---|---|:---:|
| ① 계속기업 중요한 불확실성(감사인 강조) | "these events or conditions, along with the other matters set out in note 2, indicate that a material uncertainty exists that may cast significant doubt on the Company's ability to continue as a going concern." | [H5] 감사보고서, p.14 | 상 |
| ① 계속기업 — 경영진 하방 시나리오 | "In a reasonably possible downside scenario, in which revenue is 5% below the base case, the Company would not meet the minimum EBITDA covenant at 31 December 2026 and would require a further waiver from the bank." | [H8] 주석 2, p.21 | 상 |
| ① 계속기업 — 전제에 '공급사 결제조건 유지' 포함 | "The forecasts assume that the revolving credit facility, which expires on 31 March 2027, is renewed on similar terms, that the Company meets the minimum EBITDA covenant at 31 December 2026 and that current supplier payment terms are maintained." | [H8] 주석 2, p.21 | 상 |
| ② 유동성 — 최소 여유 한도 £0.9m (2026년 11월) | "In the base case the Company operates within its facilities, with minimum headroom of £0.9 million in November 2026." | [H8] 주석 2, p.21 | 상 |
| ② 유동성 — 현금 급감 | Cash and cash equivalents: 1,140 (2025: 2,860) | [H7] 재무상태표, p.19 | 상 |
| ② 유동성 — SCF(공급망금융) 한도 £10.0m→£3.0m | "Following its annual review, the bank reduced the programme limit from £10.0 million to £3.0 million with effect from 1 August 2026." | [H8] 주석 16, p.31 | 상 |
| ③ 차입 약정 위반 | "The Company did not meet the leverage covenant (net debt to EBITDA of not more than 3.0 times) at the 31 March 2026 test date." | [H8] 주석 15, p.30 | 상 |
| ③ 면제 조건 — 한도 축소·가산금리 인상 | "(i) the facility limit was reduced from £15.0 million to £11.0 million; (ii) the margin increased from 2.25% to 3.75% over SONIA;" | [H8] 주석 15, p.30 | 상 |
| ③ 다음 약정 시험 2026-12-31 | "(iii) until the facility is refinanced, the leverage covenant is replaced by a minimum EBITDA covenant of £2.5 million for the twelve months to 31 December 2026;" | [H8] 주석 15, p.30 | 상 |
| ④ 차입 만기 임박·연장 미합의 | "The facility expires on 31 March 2027. Discussions on a renewal have commenced, but no terms had been agreed at the date of approval of these financial statements." | [H8] 주석 15, p.30 | 상 |
| ④ 은행 담보 — 전 자산 담보 설정 | "is secured by a fixed and floating charge over all of the Company's assets." | [H8] 주석 15, p.30 | 중 |
| ⑤ 매출 감소 | "Revenue was £86.4 million (2025: £93.0 million), a decrease of 7.0%" | [H1] CEO 리뷰, p.3 | 중 |
| ⑤ 영업손실 전환 | "As a result, we reported an operating loss of £0.9 million (2025: operating profit of £3.5 million)." | [H1] CEO 리뷰, p.3 | 중 |
| ⑤ 매출총이익률 하락 | "Gross margin was 20.4% (2025: 23.0%), reflecting price competition and the higher cost of US dollar-denominated purchases." | [H1] CEO 리뷰, p.3 | 중 |
| ⑦ 아시아 공급사 결제기간 연장·L/C→O/A 전환 | "extending standard payment terms from 60 to 90 days from the bill of lading date and replacing documentary letters of credit with open account terms for suppliers representing approximately 35% of our purchases." | [H3] 재무검토, p.5 | 상 |
| ⑦ 매입채무회전일수 급증 | "Creditor days increased to 88 (2025: 62)." | [H3] 재무검토, p.5 | 상 |
| ⑦ 연장 조건이 SCF 조기지급에 기대고 있음 | "Certain suppliers agreed to extended payment terms on the basis that early payment would be available under the programme." | [H8] 주석 16, p.31 | 상 |
| ⑦ 경영진 스스로 공급사 조건 변경을 유동성 위험으로 인정 | "Changes to the payment terms or to the availability of credit offered by our suppliers could affect our liquidity." | [H4] 주요 위험, p.7 | 중 |
| (추가) 매출채권 연체 증가 | "Trade receivables more than 60 days past due were £2.6 million (2025: £0.9 million)." | [H8] 주석 13, p.28 | 중 |
| (추가) 최대 고객 집중·결제기간 90일 | "Our largest customer accounted for 31% of revenue (2025: 24%) and our three largest customers for 52% (2025: 44%)." | [H4] 주요 위험, p.7 | 중 |
| (추가) 최대 고객 결제기간 연장으로 매출채권 증가 | "mainly reflecting the move of our largest customer to 90-day payment terms from January 2026" | [H3] 재무검토, p.5 | 중 |
| ⑧ 구조조정 | 명시되지 않음 (참고: "We have taken decisive action on costs and working capital" — 구체 내용 없음) | [H1] CEO 리뷰, p.3 | — |
| ⑥ 자본잠식 | 명시되지 않음 (Total equity 21,110 / Share capital 2,000) | [H7] 재무상태표, p.19 | — |

## 3. 안심 요소 표

| 안심 요소 | 원문 인용 | 위치 | 한계(분석가 메모) |
|---|---|---|---|
| 모회사 £4.0m 유상증자(현금 수령 완료) | "On 5 September 2026, Altmoor Holdings Ltd, the Company's parent company, subscribed £4.0 million in cash for 4,000,000 new ordinary shares of £1 each. The proceeds were received on that date and will be used for working capital." | [H8] 주석 24, p.34 | SCF 축소분(£7.6m 확정분 vs 새 한도 £3.0m, 차이 £4.6m)을 다 메우지 못함 |
| 감사의견 적정(비변형) | "Our opinion is not modified in respect of this matter." | [H5] 감사보고서, p.14 | 계속기업 '강조'는 그대로 유효 |
| 은행이 위반을 면제 | "On 12 May 2026 the bank waived the breach in respect of the 31 March and 30 June 2026 test dates." | [H8] 주석 15, p.30 | 한도 축소·금리 인상 등 조건부 |
| 영업현금흐름 양(+) | "Net cash generated from operating activities was £1.9 million (2025: £4.6 million), of which working capital initiatives contributed £4.4 million." | [H3] 재무검토, p.5 | £4.4m이 운전자본(공급사 결제 지연) 효과 → 공급사 부담으로 만든 현금 |
| 매출채권 91% 신용보험 부보, 청구 없음 | "At 30 June 2026, 91% of gross trade receivables (2025: 89%) were covered by trade credit insurance with Arcbridge Credit Insurance Ltd. No claims were made under the policy during the year" | [H8] 주석 13, p.28 | Halden의 '받을 돈' 보호이지 우리(공급사) 채권 보호가 아님 |
| 자본 양(+), 자본잠식 아님 | Total equity 21,110 (2025: 22,880) | [H7] 재무상태표, p.19 | 손실로 자본 감소 중, 영업권·무형자산 £4.0m 포함 |
| 경영진은 연장을 합리적으로 기대 | "The directors nevertheless have a reasonable expectation that the facility will be renewed" | [H8] 주석 2, p.21 | 경영진 의견일 뿐 합의 아님 |

## 4. 계산 확인 (코드: `scripts/d1_halden_ratios.py`)

| 지표 | 계산식 (£'000) | FY2026 | FY2025 |
|---|---|---:|---:|
| 매출증감률 | 86,420 / 92,950 − 1 | −7.0% | — |
| 영업이익률 | 영업손익 / 매출 | −1.1% | 3.8% |
| 유동비율 | 유동자산 / 유동부채 = 40,500 / 28,920 | 1.40배 | 2.37배 |
| 당좌비율 | (유동자산 − 재고) / 유동부채 = 21,050 / 28,920 | 0.73배 | 1.16배 |
| 현금 / 유동부채 | 1,140 / 28,920 | 3.9% | 17.4% |
| 순차입금(리스 제외) | 은행차입 − 현금 = 8,370 − 1,140 | 7,230 | 6,140 |
| 순차입금 / EBITDA | 7.23 / 1.1 (EBITDA는 [H2] KPI) | 6.6배 (약정 ≤3.0배) | 1.1배 |
| 매출채권회전일수 | 매출채권 / 매출 × 365 | 79일 | 59일 |
| 매입채무회전일수 | 매입채무 / 매출원가 × 365 | 88일 | 62일 |
| 자기자본비율 | 자본 / 자산 | 38.3% | 41.9% |
| 60일 초과 연체 비중 | 2.6 / 18.7 (£m) | 13.9% | 6.0% |
| SCF 확정분 − 새 한도 | 7.6 − 3.0 (£m) | £4.6m 부족 | — |
| RCF 미사용 한도 | 11.0 − 8.4 (£m) | £2.6m | — |

- 계산값은 보고서 KPI([H2] 채권 79일·채무 88일·순차입금 £7.2m)와 일치한다.
- EBITDA 최소약정(£2.5m, 2026-12-31까지 12개월)과 FY2026 EBITDA(£1.1m, 2026-06-30까지 12개월)는 측정 기간이 달라 직접 비교할 수 없다 → 2026년 7~12월 실적 **확인 필요**.

## 5. 일정상 주의 (작성일 2026-11-30 기준)

| 날짜 | 사건 | 출처 |
|---|---|---|
| 2026-08-01 | SCF 한도 £10.0m → £3.0m 시행 | 주석 16 |
| 2026-09-05 | 모회사 £4.0m 증자 수령 | 주석 24 |
| 2026-11 | 기본 시나리오상 최소 여유 £0.9m (**지금**) | 주석 2 |
| 2026-12-31 | 최소 EBITDA £2.5m 약정 시험 | 주석 15 |
| 2027-03-31 | RCF 만기 (연장 미합의) | 주석 15 |

> 우리가 오늘 60일 O/A로 선적하면 대금 만기는 대략 2027년 1~2월(B/L일 기준) — **EBITDA 약정 시험(12-31) 이후, RCF 만기(03-31) 직전**에 걸린다. 또 Halden은 아시아 공급사에 90일 조건을 받아내고 있어 60일 조건이 그대로 지켜질지 **확인 필요**.

## 6. 세 줄 요약

1. **계속기업 불확실성 · 차입 약정 위반 · 차입 만기(2027-03-31, 연장 미합의) · 유동성 부족**이 한꺼번에 나타나 있고, 매출 5%만 더 빠져도 2026-12-31 약정을 못 지킨다고 회사 스스로 밝혔다.
2. Halden은 한국·일본·대만 공급사에 **결제기간 60→90일, L/C→O/A 전환**을 요구해 현금을 만들었고, 그 바탕이던 **SCF 한도가 £10.0m→£3.0m로 축소**돼 공급사(=우리) 쪽 위험이 직접 커졌다.
3. 모회사 증자 £4.0m·적정 감사의견·자본 양(+)은 안심 요소지만 위험을 상쇄하지 못한다 — 신규 O/A 선적 전 **노출 한도·무역보험(K-SURE 등) 부보·결제조건 강화(L/C 또는 선수금 일부)**를 검토할 근거가 된다(결정은 담당자).
