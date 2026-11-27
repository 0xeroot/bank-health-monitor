# Data Dictionary

Complete field mapping for FFIEC Call Reports (031/041) to staging tables.

---

## Schedule RC: Balance Sheet

| FFIEC Code | Staging Column | Description | Type | Units |
|------------|----------------|-------------|------|-------|
| RSSDID | rssd_id | Bank identifier | INTEGER | - |
| REPDTE | report_date | Report date (quarter-end) | DATE | YYYY-MM-DD |
| RCON0010 | cash_balances_due_from | Cash and balances due from depository institutions | BIGINT | $000s |
| RCON1754 | securities_held_to_maturity | Held-to-maturity securities | BIGINT | $000s |
| RCON1773 | securities_available_for_sale | Available-for-sale securities | BIGINT | $000s |
| RCON1350 | federal_funds_sold | Federal funds sold and securities purchased under agreements to resell | BIGINT | $000s |
| RCON2122 | loans_leases_net | Loans and leases, net of unearned income | BIGINT | $000s |
| RCON2123 | loans_leases_gross | Loans and leases, gross | BIGINT | $000s |
| RCON3123 | allowance_loan_losses | Allowance for loan and lease losses | BIGINT | $000s |
| RCON3545 | trading_assets | Trading assets | BIGINT | $000s |
| RCON2145 | premises_fixed_assets | Premises and fixed assets (net) | BIGINT | $000s |
| RCON2150 | other_real_estate_owned | Other real estate owned | BIGINT | $000s |
| RCON2143 | intangible_assets | Intangible assets | BIGINT | $000s |
| RCON2160 | other_assets | Other assets | BIGINT | $000s |
| RCON2170 | total_assets | Total assets | BIGINT | $000s |
| RCON2200 | total_deposits | Total deposits | BIGINT | $000s |
| RCON1351 | federal_funds_purchased | Federal funds purchased and securities sold under agreements to repurchase | BIGINT | $000s |
| RCON3548 | trading_liabilities | Trading liabilities | BIGINT | $000s |
| RCON3190 | other_borrowed_money | Other borrowed money | BIGINT | $000s |
| RCON3200 | subordinated_notes | Subordinated notes and debentures | BIGINT | $000s |
| RCON2930 | other_liabilities | Other liabilities | BIGINT | $000s |
| RCON2948 | total_liabilities | Total liabilities | BIGINT | $000s |
| RCON3283 | perpetual_preferred_stock | Perpetual preferred stock | BIGINT | $000s |
| RCON3230 | common_stock | Common stock | BIGINT | $000s |
| RCON3240 | surplus | Surplus | BIGINT | $000s |
| RCON3247 | retained_earnings | Retained earnings | BIGINT | $000s |
| RCONB530 | accumulated_other_comprehensive_income | Accumulated other comprehensive income | BIGINT | $000s |
| RCON3250 | other_equity_components | Other equity components | BIGINT | $000s |
| RCON3300 | total_equity | Total equity capital | BIGINT | $000s |
| RCON1410 | construction_land_dev | Construction and land development loans | BIGINT | $000s |
| RCON1415 | commercial_real_estate | Commercial real estate loans | BIGINT | $000s |
| RCON1766 | commercial_industrial | Commercial and industrial loans | BIGINT | $000s |
| RCON1975 | loans_to_individuals | Loans to individuals | BIGINT | $000s |
| RCON1590 | agricultural_loans | Agricultural loans | BIGINT | $000s |

---

## Schedule RI: Income Statement

| FFIEC Code | Staging Column | Description | Type | Units |
|------------|----------------|-------------|------|-------|
| RSSDID | rssd_id | Bank identifier | INTEGER | - |
| REPDTE | report_date | Report date | DATE | YYYY-MM-DD |
| RIAD4010 | interest_loans | Interest and fee income on loans | BIGINT | $000s |
| RIAD4065 | interest_investment_securities | Interest income on investment securities | BIGINT | $000s |
| RIAD4020 | interest_fed_funds_sold | Interest income on federal funds sold | BIGINT | $000s |
| RIAD4060 | interest_trading_assets | Interest income on trading assets | BIGINT | $000s |
| RIAD4107 | total_interest_income | Total interest income | BIGINT | $000s |
| RIAD4073 | interest_deposits | Interest expense on deposits | BIGINT | $000s |
| RIAD4180 | interest_fed_funds_purchased | Interest expense on federal funds purchased | BIGINT | $000s |
| RIAD4185 | interest_other_borrowed | Interest expense on other borrowed money | BIGINT | $000s |
| RIAD4079 | total_interest_expense | Total interest expense | BIGINT | $000s |
| RIAD4074 | net_interest_income | Net interest income | BIGINT | $000s |
| RIAD4080 | service_charges_deposits | Service charges on deposit accounts | BIGINT | $000s |
| RIAD4070 | fiduciary_income | Fiduciary income | BIGINT | $000s |
| RIADA220 | trading_revenue | Trading revenue | BIGINT | $000s |
| RIADB490 | investment_banking_fees | Investment banking fees | BIGINT | $000s |
| RIAD4079 | other_noninterest_income | Other noninterest income | BIGINT | $000s |
| RIAD4079 | total_noninterest_income | Total noninterest income | BIGINT | $000s |
| RIAD4135 | salaries_employee_benefits | Salaries and employee benefits | BIGINT | $000s |
| RIAD4217 | premises_equipment | Expenses of premises and fixed assets | BIGINT | $000s |
| RIAD4093 | other_noninterest_expense | Other noninterest expense | BIGINT | $000s |
| RIAD4093 | total_noninterest_expense | Total noninterest expense | BIGINT | $000s |
| RIAD4230 | provision_loan_losses | Provision for loan and lease losses | BIGINT | $000s |
| RIAD4301 | income_before_tax | Income before income taxes | BIGINT | $000s |
| RIAD4302 | income_tax_expense | Applicable income taxes | BIGINT | $000s |
| RIAD4340 | net_income | Net income | BIGINT | $000s |
| RIAD1403 | nonaccrual_loans | Nonaccrual loans | BIGINT | $000s |
| RIAD1407 | loans_90dpd_still_accruing | Loans 90+ days past due still accruing | BIGINT | $000s |
| RIAD2122 | total_loans | Total loans (for ratio denominators) | BIGINT | $000s |

---

## Schedule RC-R: Regulatory Capital

| FFIEC Code | Staging Column | Description | Type | Units |
|------------|----------------|-------------|------|-------|
| RCONP859 | common_equity_tier1_capital | Common equity tier 1 capital | BIGINT | $000s |
| RCON8274 | tier1_capital | Tier 1 capital | BIGINT | $000s |
| RCON3792 | total_capital | Total capital | BIGINT | $000s |
| RCONA223 | risk_weighted_assets | Risk-weighted assets | BIGINT | $000s |
| RCONP860 | cet1_ratio_bps | CET1 ratio (basis points) | INTEGER | bps |
| RCON7206 | tier1_ratio_bps | Tier 1 ratio (basis points) | INTEGER | bps |
| RCON7205 | total_capital_ratio_bps | Total capital ratio (basis points) | INTEGER | bps |
| RCON7204 | tier1_leverage_ratio_bps | Tier 1 leverage ratio (basis points) | INTEGER | bps |

---

## Schedule RC-C: Loans

| FFIEC Code | Staging Column | Description | Type | Units |
|------------|----------------|-------------|------|-------|
| RCON1410 | construction_land_dev | Construction and land development | BIGINT | $000s |
| RCON1415 | commercial_real_estate | Commercial real estate | BIGINT | $000s |
| RCON1766 | commercial_industrial | Commercial and industrial | BIGINT | $000s |
| RCON1975 | loans_to_individuals | Loans to individuals | BIGINT | $000s |
| RCON1590 | agricultural_loans | Agricultural loans | BIGINT | $000s |
| RCON1406 | past_due_30_89 | Past due 30-89 days | BIGINT | $000s |
| RCON1407 | past_due_90_plus | Past due 90+ days | BIGINT | $000s |
| RCON1403 | nonaccrual | Nonaccrual | BIGINT | $000s |

---

## Schedule RC-E: Deposits

| FFIEC Code | Staging Column | Description | Type | Units |
|------------|----------------|-------------|------|-------|
| RCON2210 | noninterest_demand | Noninterest-bearing demand deposits | BIGINT | $000s |
| RCON2215 | interest_checking | Interest-bearing checking | BIGINT | $000s |
| RCON2216 | money_market | Money market deposits | BIGINT | $000s |
| RCON2217 | savings | Savings deposits | BIGINT | $000s |
| RCON2604 | time_deposits_under_250k | Time deposits ≤$250K | BIGINT | $000s |
| RCON2605 | time_deposits_over_250k | Time deposits >$250K | BIGINT | $000s |
| RCON2200 | total_deposits | Total deposits | BIGINT | $000s |
| RCON2343 | brokered_deposits | Brokered deposits | BIGINT | $000s |

---

## Schedule RC-O: Other Data

| FFIEC Code | Staging Column | Description | Type | Units |
|------------|----------------|-------------|------|-------|
| RCON0010 | cash_due_from_banks | Cash and due from banks | BIGINT | $000s |
| RCON1773 | securities_afs | Available-for-sale securities | BIGINT | $000s |
| RCON1350 | federal_funds_sold | Federal funds sold | BIGINT | $000s |
| RCON1351 | fed_funds_purchased | Federal funds purchased | BIGINT | $000s |
| RCON2245 | repo_agreements | Repurchase agreements | BIGINT | $000s |
| RCON2246 | fhlb_advances | FHLB advances | BIGINT | $000s |
| RCON3190 | other_borrowed | Other borrowed money | BIGINT | $000s |
| RCON4074 | repricing_gap_1yr | Repricing gap ≤1 year | BIGINT | $000s |
| RCON4075 | repricing_gap_1_5yr | Repricing gap 1-5 years | BIGINT | $000s |

---

## Institution Structure (dim_bank)

| Field | Staging Column | Description |
|-------|----------------|-------------|
| RSSDID | rssd_id | Bank identifier |
| NAME | institution_name | Legal name |
| CHARTER | charter_type | 1=National, 2=State Member, 3=State Non-Member |
| CHARTER_NUM | charter_number | Charter number |
| FDIC_CERT | fdic_cert_number | FDIC certificate number |
| PRIM_REG | primary_regulator | 1=OCC, 2=Fed, 3=FDIC |
| CITY | city | Headquarter city |
| STATE | state | Headquarter state |
| ZIP | zip_code | ZIP code |
| COUNTY | county | County |
| CBSA | cbsa_code | CBSA code |

---

## Core Layer: fact_bank_quarterly

All amounts in **thousands of dollars** ($000s) per FFIEC convention.

| Column | Source | Description |
|--------|--------|-------------|
| bank_key | dim_bank | Surrogate key |
| date_key | dim_date | Quarter-end date key |
| regulator_key | dim_regulator | Primary regulator |
| peer_group_key | dim_peer_group | Asset-size peer group |
| total_assets | RC:RCON2170 | Total assets |
| total_loans_gross | RC:RCON2123 | Total loans gross |
| total_loans_net | RC:RCON2122 | Total loans net |
| allowance_loan_losses | RC:RCON3123 | ALLL |
| total_deposits | RC:RCON2200 | Total deposits |
| total_equity | RC:RCON3300 | Total equity |
| tier1_capital | RCR:RCON8274 | Tier 1 capital |
| total_capital | RCR:RCON3792 | Total capital |
| risk_weighted_assets | RCR:RCONA223 | RWA |
| commercial_real_estate | RC:RCON1415 | CRE loans |
| nonaccrual_loans | RI:RIAD1403 | Nonaccrual loans |
| loans_90dpd_still_accruing | RI:RIAD1407 | 90+ DPD accruing |
| net_charge_offs_ytd | RI:RIAD4230 | NCO YTD (approx via provision) |
| net_interest_income_ytd | RI:RIAD4074 | NII YTD |
| net_income_ytd | RI:RIAD4340 | Net income YTD |
| liquid_assets | RC:RCON0010+1773+1350 | Cash + AFS + Fed funds sold |
| total_wholesale_funding | RCO:sum wholesale | Fed funds + repo + FHLB + other borrowed |

---

## Mart Layer: fact_camels_ratios

All ratios expressed as **decimals** (e.g., 0.12 = 12%).

| Ratio | Formula | Component |
|-------|---------|-----------|
| tier1_risk_based_ratio | tier1_capital / risk_weighted_assets | C |
| total_risk_based_ratio | total_capital / risk_weighted_assets | C |
| tier1_leverage_ratio | tier1_capital / avg_total_assets | C |
| cet1_ratio | tier1_capital / risk_weighted_assets | C |
| npl_ratio | (nonaccrual + 90dpd) / total_loans_gross | A |
| nco_ratio | net_charge_offs_ytd / avg_total_loans | A |
| loan_loss_reserve_coverage | allowance / (nonaccrual + 90dpd) | A |
| cre_concentration_ratio | cre_loans / tier1_capital | A |
| efficiency_ratio | nonint_expense_ytd / (nii_ytd + nonint_income_ytd) | M |
| expense_ratio | nonint_expense_ytd / avg_total_assets | M |
| roa | (net_income_ytd * 4/quarter) / avg_total_assets | E |
| roe | (net_income_ytd * 4/quarter) / avg_total_equity | E |
| net_interest_margin | (nii_ytd * 4/quarter) / earning_assets | E |
| loan_to_deposit_ratio | total_loans_gross / total_deposits | L |
| liquid_assets_ratio | liquid_assets / total_assets | L |
| wholesale_funding_ratio | wholesale_funding / total_assets | L |
| brokered_deposit_ratio | brokered_deposits / total_deposits | L |
| repricing_gap_1yr_ratio | repricing_gap_1yr / total_assets | S |

---

## Units & Conventions

- **All dollar amounts**: Thousands ($000s) — per FFIEC reporting standard
- **Ratios**: Decimal (0.12 = 12%)
- **Basis points**: Integer (1200 = 12.00%)
- **Dates**: Quarter-end (March 31, June 30, Sept 30, Dec 31)
- **Null handling**: NULL = not reported / not applicable (not zero)

---

## References

- FFIEC 031 Instructions: https://www.ffiec.gov/ffiec_forms.htm
- FFIEC 041 Instructions: https://www.ffiec.gov/ffiec_forms.htm
- FDIC Call Reports: https://cdr.ffiec.gov/public/
- RCON/RIAD Code Definitions: FFIEC Technical Specifications