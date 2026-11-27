# CAMELS Rating Methodology

Implementation details, regulatory basis, and scoring thresholds for the CAMELS ratios computed in `sql/03_marts/camels_ratios.sql`.

---

## Overview

CAMELS is the supervisory rating system used by U.S. banking regulators (OCC, Fed, FDIC) to assess bank safety and soundness. Each component is rated 1–5 (1 = strongest), and a composite rating is assigned.

**This project computes *analytical* CAMELS ratios and component scores for monitoring and benchmarking. These are NOT official supervisory ratings, which are confidential.**

---

## Component Definitions & Thresholds

### C — Capital Adequacy

**Regulatory Basis:** Basel III / Regulatory Capital Rules (12 CFR Part 3/217)

| Ratio | Formula | 1 (Strong) | 2 | 3 (Adequate) | 4 | 5 (Critical) |
|-------|---------|------------|---|--------------|---|--------------|
| Tier 1 RBC | Tier 1 Capital / RWA | ≥ 12% | 10–12% | 8–10% | 6–8% | < 6% |
| Total RBC | Total Capital / RWA | ≥ 14% | 12–14% | 10–12% | 8–10% | < 8% |
| Tier 1 Leverage | Tier 1 Capital / Avg Assets | ≥ 8% | 7–8% | 5–7% | 4–5% | < 4% |
| CET1 | CET1 / RWA | ≥ 9% | 7–9% | 5.5–7% | 4.5–5.5% | < 4.5% |

**Scoring Logic (camels_c_score):** Uses Tier 1 RBC as primary driver.
- Community banks often have CET1 ≈ Tier 1 (limited AT1/T2)
- Well-capitalized threshold: Tier 1 ≥ 8%, Total ≥ 10%, Leverage ≥ 5%

---

### A — Asset Quality

**Regulatory Basis:** Interagency Policy Statement on Allowance for Loan Losses (2020), Call Report Instructions

| Ratio | Formula | 1 | 2 | 3 | 4 | 5 |
|-------|---------|---|---|---|---|---|
| NPL Ratio | (Nonaccrual + 90+ DPD Accruing) / Total Loans | ≤ 1% | 1–2% | 2–4% | 4–7% | > 7% |
| NCO Ratio | Net Charge-offs (annualized) / Avg Loans | ≤ 0.25% | 0.25–0.5% | 0.5–1% | 1–1.5% | > 1.5% |
| Reserve Coverage | ALLL / (Nonaccrual + 90+ DPD) | ≥ 150% | 100–150% | 75–100% | 50–75% | < 50% |
| CRE Concentration | CRE Loans / Tier 1 Capital | ≤ 100% | 100–200% | 200–300% | 300–400% | > 400% |

**Scoring Logic (camels_a_score):** Primary weight on NPL Ratio.
- NPL includes: Nonaccrual (RCON1403) + 90+ DPD still accruing (RIAD1407)
- Excludes: Restructured loans (TDRs) — not consistently reported historically

---

### M — Management

**Regulatory Basis:** OCC Comptroller's Handbook "Management", FDIC Supervisory Guidance

| Ratio | Formula | 1 | 2 | 3 | 4 | 5 |
|-------|---------|---|---|---|---|---|
| Efficiency Ratio | Nonint Expense / (NII + Nonint Income) | ≤ 50% | 50–60% | 60–70% | 70–85% | > 85% |
| Expense Ratio | Nonint Expense / Avg Assets | ≤ 2% | 2–2.5% | 2.5–3% | 3–4% | > 4% |

**Scoring Logic (camels_m_score):** Efficiency Ratio primary.
- Uses YTD figures for stability (quarterly too volatile)
- Lower = better (cost control)
- Peer-adjusted: Community banks typically 60–75%

---

### E — Earnings

**Regulatory Basis:** Uniform Bank Performance Report (UBPR) methodology

| Ratio | Formula | 1 | 2 | 3 | 4 | 5 |
|-------|---------|---|---|---|---|---|
| ROA | (Net Income YTD × 4/Q) / Avg Assets | ≥ 1.5% | 1.0–1.5% | 0.5–1.0% | 0–0.5% | < 0% |
| ROE | (Net Income YTD × 4/Q) / Avg Equity | ≥ 15% | 10–15% | 5–10% | 0–5% | < 0% |
| NIM | (NII YTD × 4/Q) / Earning Assets | ≥ 4% | 3.5–4% | 3–3.5% | 2.5–3% | < 2.5% |
| Return on RWA | (Net Income YTD × 4/Q) / RWA | ≥ 2% | 1.5–2% | 1–1.5% | 0.5–1% | < 0.5% |

**Scoring Logic (camels_e_score):** ROA primary.
- Annualized: YTD × (4 / quarter_number)
- Q1 = ×4, Q2 = ×2, Q3 = ×1.33, Q4 = ×1
- Earning Assets = Total Assets – Cash & Due From Banks

---

### L — Liquidity

**Regulatory Basis:** Basel III LCR/NSFR (large banks), Interagency Liquidity Risk Guidance (all banks)

| Ratio | Formula | 1 | 2 | 3 | 4 | 5 |
|-------|---------|---|---|---|---|---|
| Loan/Deposit | Total Loans / Total Deposits | ≤ 70% | 70–85% | 85–100% | 100–120% | > 120% |
| Liquid Assets | (Cash + AFS + Fed Funds Sold) / Total Assets | ≥ 20% | 15–20% | 10–15% | 5–10% | < 5% |
| Wholesale Funding | Wholesale Funding / Total Assets | ≤ 10% | 10–20% | 20–30% | 30–40% | > 40% |
| Brokered Deposits | Brokered Deposits / Total Deposits | ≤ 5% | 5–10% | 10–15% | 15–25% | > 25% |

**Scoring Logic (camels_l_score):** Composite of Loan/Deposit + Liquid Assets.
- Wholesale = Fed Funds Purchased + Repo + FHLB Advances + Other Borrowed
- Brokered deposits = RCON2343

---

### S — Sensitivity to Market Risk

**Regulatory Basis:** OCC Interest Rate Risk Guidance (2010), Basel IRRBB

| Ratio | Formula | 1 | 2 | 3 | 4 | 5 |
|-------|---------|---|---|---|---|---|
| Repricing Gap (1yr) | Gap ≤1yr / Total Assets | < 5% | 5–10% | 10–20% | 20–35% | > 35% |
| IRR Score | Supervisory proxy | Low | Mod-Low | Moderate | Mod-High | High |

**Scoring Logic (camels_s_score):** Absolute repricing gap.
- Gap = Rate-sensitive assets – Rate-sensitive liabilities (≤1 year)
- Positive gap = asset-sensitive (benefits from rising rates)
- Negative gap = liability-sensitive (benefits from falling rates)
- Both directions create earnings volatility

---

## Composite Score

**Simple Average:** `ROUND((C + A + M + E + L + S) / 6.0)`

| Composite | Supervisory Category |
|-----------|---------------------|
| 1.0–1.5 | **1** — Strong |
| 1.5–2.5 | **2** — Satisfactory |
| 2.5–3.5 | **3** — Less Than Satisfactory |
| 3.5–4.5 | **4** — Deficient |
| 4.5–5.0 | **5** — Critically Deficient |

> **Note:** Official composite uses weighted judgment, not simple average. This is an analytical approximation.

---

## Peer Group Benchmarking

Banks grouped by asset size (same as UBPR):

| Peer Group | Asset Range | Key |
|------------|-------------|-----|
| Community | < $1B | 1 |
| Regional | $1B – $10B | 2 |
| Large Regional | $10B – $50B | 3 |
| Super Regional | $50B – $250B | 4 |
| Money Center | > $250B | 5 |

**Percentiles computed per peer group per quarter:**
- `pct_tier1_ratio_peer`: Percentile rank of Tier 1 RBC (higher = better)
- `pct_npl_ratio_peer`: Percentile rank of NPL (lower = better → inverted)
- `pct_roa_peer`: Percentile rank of ROA (higher = better)
- `pct_efficiency_peer`: Percentile rank of Efficiency (lower = better → inverted)
- `pct_loan_deposit_peer`: Percentile rank of Loan/Deposit (lower = better → inverted)

---

## Data Quality Considerations

| Issue | Handling |
|-------|----------|
| Missing RWA (small banks) | Tier 1 Leverage used as proxy |
| No CET1 reported | Tier 1 used as CET1 proxy (community banks) |
| YTD → Quarterly conversion | Difference from prior quarter (Q2-Q4) |
| Merger spikes | Flagged in validation (>200% QoQ asset change) |
| Negative equity | Excluded from ROE, flagged |
| Zero deposits | Loan/Deposit = NULL, flagged |

---

## Regulatory References

1. **FDIC CAMELS Rating System** — https://www.fdic.gov/resources/deposit-insurance/bank-ratings/
2. **OCC Comptroller's Handbook: Bank Rating System** — https://www.occ.gov/publications-and-resources/publications/comptrollers-handbook/
3. **Federal Reserve SR 13-1 / CA 13-3** — Supervisory Rating System
4. **FFIEC 031/041 Call Report Instructions** — https://www.ffiec.gov/ffiec_forms.htm
5. **Uniform Bank Performance Report (UBPR) User Guide** — https://www.ffiec.gov/ubpr.htm
6. **Basel III Capital Rules** — 12 CFR Part 3 (OCC), Part 217 (Fed), Part 324 (FDIC)
7. **Interagency Policy Statement on Allowances for Credit Losses** (2020)

---

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2024-11 | Initial implementation |
| 1.1 | 2024-12 | Added peer percentiles, fixed Q1 annualization |
| 1.2 | 2025-01 | CRE concentration threshold updated per OCC 2023 guidance |

---

## Validation Tests

See `tests/test_camels_calc.py` for known-value tests against:
- FDIC Quarterly Banking Profile aggregates
- UBPR peer group medians
- Published supervisory highlights (e.g., "Community Bank NPL ratio 0.85% in Q3 2024")