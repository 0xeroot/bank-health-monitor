-- ─────────────────────────────────────────────────────────────────
-- CAMELS Ratios Calculation
-- Computes all CAMELS component ratios and composite scores
-- Based on FFIEC 031/041 Call Report data
-- Methodology: FDIC CAMELS Rating System + supervisory guidance
-- ─────────────────────────────────────────────────────────────────

-- ─── CTE: Cleaned quarterly financials with lagged values ───────
WITH quarterly AS (
    SELECT
        f.bank_key,
        f.date_key,
        f.regulator_key,
        f.peer_group_key,

        -- Balance Sheet
        f.total_assets,
        f.total_loans_gross,
        f.total_loans_net,
        f.allowance_loan_losses,
        f.total_deposits,
        f.total_equity,
        f.tier1_capital,
        f.total_capital,
        f.risk_weighted_assets,

        -- Loan Composition
        f.construction_land_dev,
        f.commercial_real_estate,
        f.commercial_industrial,
        f.loans_to_individuals,

        -- Asset Quality
        f.nonaccrual_loans,
        f.loans_90dpd_still_accruing,
        f.past_due_30_89,
        f.net_charge_offs_ytd,

        -- Income (YTD)
        f.net_interest_income_ytd,
        f.total_noninterest_income_ytd,
        f.total_noninterest_expense_ytd,
        f.provision_loan_losses_ytd,
        f.net_income_ytd,

        -- Quarterly (derived)
        f.net_interest_income_qtr,
        f.net_income_qtr,
        f.provision_loan_losses_qtr,

        -- Liquidity / Funding
        f.cash_due_from_banks,
        f.securities_afs,
        f.federal_funds_sold,
        f.fed_funds_purchased,
        f.repo_agreements,
        f.fhlb_advances,
        f.brokered_deposits,
        f.total_wholesale_funding,

        -- Interest Rate Risk
        f.repricing_gap_1yr,
        f.repricing_gap_1_5yr,

        -- Lagged values for averages
        LAG(f.total_assets) OVER (PARTITION BY f.bank_key ORDER BY f.date_key) AS prev_total_assets,
        LAG(f.total_equity) OVER (PARTITION BY f.bank_key ORDER BY f.date_key) AS prev_total_equity,
        LAG(f.total_loans_gross) OVER (PARTITION BY f.bank_key ORDER BY f.date_key) AS prev_total_loans,
        LAG(f.tier1_capital) OVER (PARTITION BY f.bank_key ORDER BY f.date_key) AS prev_tier1_capital,

        -- Quarter number for YTD→QTD conversion
        d.quarter AS quarter_num

    FROM fact_bank_quarterly f
    JOIN dim_date d ON f.date_key = d.date_key
    WHERE f.total_assets IS NOT NULL AND f.total_assets > 0
),

-- ─── CTE: Computed averages and derived fields ──────────────────
computed AS (
    SELECT
        *,
        -- Average assets (2-quarter average)
        CASE
            WHEN prev_total_assets IS NOT NULL AND prev_total_assets > 0
            THEN (total_assets + prev_total_assets) / 2.0
            ELSE total_assets
        END AS avg_total_assets,

        CASE
            WHEN prev_total_equity IS NOT NULL AND prev_total_equity > 0
            THEN (total_equity + prev_total_equity) / 2.0
            ELSE total_equity
        END AS avg_total_equity,

        CASE
            WHEN prev_total_loans IS NOT NULL AND prev_total_loans > 0
            THEN (total_loans_gross + prev_total_loans) / 2.0
            ELSE total_loans_gross
        END AS avg_total_loans,

        -- Liquid assets
        (cash_due_from_banks + securities_afs + federal_funds_sold) AS liquid_assets,

        -- Earning assets proxy
        (total_assets - cash_due_from_banks) AS earning_assets,

        -- Quarterly conversions (YTD to QTD)
        CASE quarter_num
            WHEN 1 THEN net_interest_income_ytd
            WHEN 2 THEN net_interest_income_ytd - LAG(net_interest_income_ytd) OVER (PARTITION BY bank_key ORDER BY date_key)
            WHEN 3 THEN net_interest_income_ytd - LAG(net_interest_income_ytd, 2) OVER (PARTITION BY bank_key ORDER BY date_key)
            WHEN 4 THEN net_interest_income_ytd - LAG(net_interest_income_ytd, 3) OVER (PARTITION BY bank_key ORDER BY date_key)
        END AS net_interest_income_qtr_calc,

        CASE quarter_num
            WHEN 1 THEN net_income_ytd
            WHEN 2 THEN net_income_ytd - LAG(net_income_ytd) OVER (PARTITION BY bank_key ORDER BY date_key)
            WHEN 3 THEN net_income_ytd - LAG(net_income_ytd, 2) OVER (PARTITION BY bank_key ORDER BY date_key)
            WHEN 4 THEN net_income_ytd - LAG(net_income_ytd, 3) OVER (PARTITION BY bank_key ORDER BY date_key)
        END AS net_income_qtr_calc,

        CASE quarter_num
            WHEN 1 THEN provision_loan_losses_ytd
            WHEN 2 THEN provision_loan_losses_ytd - LAG(provision_loan_losses_ytd) OVER (PARTITION BY bank_key ORDER BY date_key)
            WHEN 3 THEN provision_loan_losses_ytd - LAG(provision_loan_losses_ytd, 2) OVER (PARTITION BY bank_key ORDER BY date_key)
            WHEN 4 THEN provision_loan_losses_ytd - LAG(provision_loan_losses_ytd, 3) OVER (PARTITION BY bank_key ORDER BY date_key)
        END AS provision_qtr_calc,

        CASE quarter_num
            WHEN 1 THEN total_noninterest_expense_ytd
            WHEN 2 THEN total_noninterest_expense_ytd - LAG(total_noninterest_expense_ytd) OVER (PARTITION BY bank_key ORDER BY date_key)
            WHEN 3 THEN total_noninterest_expense_ytd - LAG(total_noninterest_expense_ytd, 2) OVER (PARTITION BY bank_key ORDER BY date_key)
            WHEN 4 THEN total_noninterest_expense_ytd - LAG(total_noninterest_expense_ytd, 3) OVER (PARTITION BY bank_key ORDER BY date_key)
        END AS nonint_expense_qtr_calc,

        CASE quarter_num
            WHEN 1 THEN total_noninterest_income_ytd
            WHEN 2 THEN total_noninterest_income_ytd - LAG(total_noninterest_income_ytd) OVER (PARTITION BY bank_key ORDER BY date_key)
            WHEN 3 THEN total_noninterest_income_ytd - LAG(total_noninterest_income_ytd, 2) OVER (PARTITION BY bank_key ORDER BY date_key)
            WHEN 4 THEN total_noninterest_income_ytd - LAG(total_noninterest_income_ytd, 3) OVER (PARTITION BY bank_key ORDER BY date_key)
        END AS nonint_income_qtr_calc

    FROM quarterly
),

-- ─── CTE: Raw ratios ────────────────────────────────────────────
ratios AS (
    SELECT
        bank_key,
        date_key,
        regulator_key,
        peer_group_key,

        -- ─── CAPITAL ADEQUACY ───
        -- Tier 1 Risk-Based Capital Ratio
        CASE WHEN risk_weighted_assets > 0
             THEN tier1_capital / risk_weighted_assets::DECIMAL
        END AS tier1_risk_based_ratio,

        -- Total Risk-Based Capital Ratio
        CASE WHEN risk_weighted_assets > 0
             THEN total_capital / risk_weighted_assets::DECIMAL
        END AS total_risk_based_ratio,

        -- Tier 1 Leverage Ratio
        CASE WHEN avg_total_assets > 0
             THEN tier1_capital / avg_total_assets::DECIMAL
        END AS tier1_leverage_ratio,

        -- CET1 Ratio (approximated as Tier 1 for community banks)
        CASE WHEN risk_weighted_assets > 0
             THEN tier1_capital / risk_weighted_assets::DECIMAL
        END AS cet1_ratio,

        -- ─── ASSET QUALITY ───
        -- NPL Ratio: (Nonaccrual + 90+ DPD still accruing) / Total Loans
        CASE WHEN total_loans_gross > 0
             THEN (nonaccrual_loans + loans_90dpd_still_accruing) / total_loans_gross::DECIMAL
        END AS npl_ratio,

        -- Net Charge-off Ratio
        CASE WHEN avg_total_loans > 0
             THEN net_charge_offs_ytd / avg_total_loans::DECIMAL
        END AS nco_ratio,

        -- Loan Loss Reserve Coverage
        CASE WHEN (nonaccrual_loans + loans_90dpd_still_accruing) > 0
             THEN allowance_loan_losses / (nonaccrual_loans + loans_90dpd_still_accruing)::DECIMAL
        END AS loan_loss_reserve_coverage,

        -- CRE Concentration: CRE Loans / Tier 1 Capital
        CASE WHEN tier1_capital > 0
             THEN commercial_real_estate / tier1_capital::DECIMAL
        END AS cre_concentration_ratio,

        -- ─── MANAGEMENT ───
        -- Efficiency Ratio: Noninterest Expense / (Net Interest Income + Noninterest Income)
        -- Using YTD for stability
        CASE WHEN (net_interest_income_ytd + total_noninterest_income_ytd) > 0
             THEN total_noninterest_expense_ytd / (net_interest_income_ytd + total_noninterest_income_ytd)::DECIMAL
        END AS efficiency_ratio,

        -- Expense Ratio
        CASE WHEN avg_total_assets > 0
             THEN total_noninterest_expense_ytd / avg_total_assets::DECIMAL
        END AS expense_ratio,

        -- ─── EARNINGS ───
        -- Return on Assets (YTD annualized for Q2-Q4)
        CASE WHEN avg_total_assets > 0
             THEN (net_income_ytd * (4.0 / quarter_num)) / avg_total_assets::DECIMAL
        END AS roa,

        -- Return on Equity
        CASE WHEN avg_total_equity > 0
             THEN (net_income_ytd * (4.0 / quarter_num)) / avg_total_equity::DECIMAL
        END AS roe,

        -- Net Interest Margin
        CASE WHEN earning_assets > 0
             THEN (net_interest_income_ytd * (4.0 / quarter_num)) / earning_assets::DECIMAL
        END AS net_interest_margin,

        -- Return on RWA
        CASE WHEN risk_weighted_assets > 0
             THEN (net_income_ytd * (4.0 / quarter_num)) / risk_weighted_assets::DECIMAL
        END AS return_on_rwa,

        -- ─── LIQUIDITY ───
        -- Loan to Deposit
        CASE WHEN total_deposits > 0
             THEN total_loans_gross / total_deposits::DECIMAL
        END AS loan_to_deposit_ratio,

        -- Liquid Assets Ratio
        CASE WHEN total_assets > 0
             THEN (cash_due_from_banks + securities_afs + federal_funds_sold) / total_assets::DECIMAL
        END AS liquid_assets_ratio,

        -- Wholesale Funding Ratio
        CASE WHEN total_assets > 0
             THEN total_wholesale_funding / total_assets::DECIMAL
        END AS wholesale_funding_ratio,

        -- Brokered Deposit Ratio
        CASE WHEN total_deposits > 0
             THEN brokered_deposits / total_deposits::DECIMAL
        END AS brokered_deposit_ratio,

        -- ─── SENSITIVITY ───
        -- Repricing Gap (1 year) / Total Assets
        CASE WHEN total_assets > 0
             THEN repricing_gap_1yr / total_assets::DECIMAL
        END AS repricing_gap_1yr_ratio,

        -- Interest Rate Risk Score Proxy (1-5)
        CASE
            WHEN ABS(repricing_gap_1yr) / NULLIF(total_assets, 0) < 0.05 THEN 1
            WHEN ABS(repricing_gap_1yr) / NULLIF(total_assets, 0) < 0.10 THEN 2
            WHEN ABS(repricing_gap_1yr) / NULLIF(total_assets, 0) < 0.20 THEN 3
            WHEN ABS(repricing_gap_1yr) / NULLIF(total_assets, 0) < 0.35 THEN 4
            ELSE 5
        END AS interest_rate_risk_score,

        -- Raw values for peer percentile calc
        tier1_capital,
        total_capital,
        risk_weighted_assets,
        total_assets,
        total_loans_gross,
        total_equity,
        net_income_ytd,
        quarter_num

    FROM computed
),

-- ─── CTE: Component Scores (1-5 scale, 1=best) ──────────────────
scored AS (
    SELECT
        *,

        -- Capital Score (1-5)
        CASE
            WHEN tier1_risk_based_ratio >= 0.12 THEN 1
            WHEN tier1_risk_based_ratio >= 0.10 THEN 2
            WHEN tier1_risk_based_ratio >= 0.08 THEN 3
            WHEN tier1_risk_based_ratio >= 0.06 THEN 4
            ELSE 5
        END AS camels_c_score,

        -- Asset Quality Score (1-5) - lower NPL is better
        CASE
            WHEN npl_ratio <= 0.01 THEN 1
            WHEN npl_ratio <= 0.02 THEN 2
            WHEN npl_ratio <= 0.04 THEN 3
            WHEN npl_ratio <= 0.07 THEN 4
            ELSE 5
        END AS camels_a_score,

        -- Management Score (1-5) - lower efficiency is better
        CASE
            WHEN efficiency_ratio <= 0.50 THEN 1
            WHEN efficiency_ratio <= 0.60 THEN 2
            WHEN efficiency_ratio <= 0.70 THEN 3
            WHEN efficiency_ratio <= 0.85 THEN 4
            ELSE 5
        END AS camels_m_score,

        -- Earnings Score (1-5) - higher ROA is better
        CASE
            WHEN roa >= 0.015 THEN 1
            WHEN roa >= 0.010 THEN 2
            WHEN roa >= 0.005 THEN 3
            WHEN roa >= 0.000 THEN 4
            ELSE 5
        END AS camels_e_score,

        -- Liquidity Score (1-5) - lower loan/deposit, higher liquid is better
        CASE
            WHEN loan_to_deposit_ratio <= 0.70 AND liquid_assets_ratio >= 0.20 THEN 1
            WHEN loan_to_deposit_ratio <= 0.85 AND liquid_assets_ratio >= 0.15 THEN 2
            WHEN loan_to_deposit_ratio <= 1.00 AND liquid_assets_ratio >= 0.10 THEN 3
            WHEN loan_to_deposit_ratio <= 1.20 AND liquid_assets_ratio >= 0.05 THEN 4
            ELSE 5
        END AS camels_l_score,

        -- Sensitivity Score (1-5)
        interest_rate_risk_score AS camels_s_score

    FROM ratios
),

-- ─── CTE: Peer percentiles ──────────────────────────────────────
percentiled AS (
    SELECT
        *,
        -- Composite (simple average, rounded)
        ROUND((camels_c_score + camels_a_score + camels_m_score +
               camels_e_score + camels_l_score + camels_s_score) / 6.0) AS camels_composite,

        -- Peer percentiles (using window functions)
        PERCENT_RANK() OVER (PARTITION BY peer_group_key, date_key ORDER BY tier1_risk_based_ratio DESC) * 100 AS pct_tier1_ratio_peer,
        PERCENT_RANK() OVER (PARTITION BY peer_group_key, date_key ORDER BY npl_ratio ASC) * 100 AS pct_npl_ratio_peer,
        PERCENT_RANK() OVER (PARTITION BY peer_group_key, date_key ORDER BY roa DESC) * 100 AS pct_roa_peer,
        PERCENT_RANK() OVER (PARTITION BY peer_group_key, date_key ORDER BY efficiency_ratio ASC) * 100 AS pct_efficiency_peer,
        PERCENT_RANK() OVER (PARTITION BY peer_group_key, date_key ORDER BY loan_to_deposit_ratio ASC) * 100 AS pct_loan_deposit_peer

    FROM scored
)

-- ─── Final Insert ───────────────────────────────────────────────
INSERT INTO fact_camels_ratios (
    bank_key, date_key, regulator_key, peer_group_key,

    -- Capital
    tier1_risk_based_ratio,
    total_risk_based_ratio,
    tier1_leverage_ratio,
    cet1_ratio,

    -- Asset Quality
    npl_ratio,
    nco_ratio,
    loan_loss_reserve_coverage,
    cre_concentration_ratio,

    -- Management
    efficiency_ratio,
    expense_ratio,

    -- Earnings
    roa,
    roe,
    net_interest_margin,
    return_on_rwa,

    -- Liquidity
    loan_to_deposit_ratio,
    liquid_assets_ratio,
    wholesale_funding_ratio,
    brokered_deposit_ratio,

    -- Sensitivity
    repricing_gap_1yr_ratio,
    interest_rate_risk_score,

    -- Component Scores
    camels_c_score,
    camels_a_score,
    camels_m_score,
    camels_e_score,
    camels_l_score,
    camels_s_score,
    camels_composite,

    -- Peer Percentiles
    pct_tier1_ratio_peer,
    pct_npl_ratio_peer,
    pct_roa_peer,
    pct_efficiency_peer,
    pct_loan_deposit_peer,

    -- Metadata
    load_batch_id
)
SELECT
    bank_key, date_key, regulator_key, peer_group_key,
    tier1_risk_based_ratio, total_risk_based_ratio, tier1_leverage_ratio, cet1_ratio,
    npl_ratio, nco_ratio, loan_loss_reserve_coverage, cre_concentration_ratio,
    efficiency_ratio, expense_ratio,
    roa, roe, net_interest_margin, return_on_rwa,
    loan_to_deposit_ratio, liquid_assets_ratio, wholesale_funding_ratio, brokered_deposit_ratio,
    repricing_gap_1yr_ratio, interest_rate_risk_score,
    camels_c_score, camels_a_score, camels_m_score, camels_e_score, camels_l_score, camels_s_score,
    camels_composite,
    pct_tier1_ratio_peer, pct_npl_ratio_peer, pct_roa_peer, pct_efficiency_peer, pct_loan_deposit_peer,
    'manual_run_' || strftime('%Y%m%d_%H%M%S', 'now')
FROM percentiled
ON CONFLICT (bank_key, date_key) DO UPDATE SET
    tier1_risk_based_ratio = EXCLUDED.tier1_risk_based_ratio,
    total_risk_based_ratio = EXCLUDED.total_risk_based_ratio,
    tier1_leverage_ratio = EXCLUDED.tier1_leverage_ratio,
    cet1_ratio = EXCLUDED.cet1_ratio,
    npl_ratio = EXCLUDED.npl_ratio,
    nco_ratio = EXCLUDED.nco_ratio,
    loan_loss_reserve_coverage = EXCLUDED.loan_loss_reserve_coverage,
    cre_concentration_ratio = EXCLUDED.cre_concentration_ratio,
    efficiency_ratio = EXCLUDED.efficiency_ratio,
    expense_ratio = EXCLUDED.expense_ratio,
    roa = EXCLUDED.roa,
    roe = EXCLUDED.roe,
    net_interest_margin = EXCLUDED.net_interest_margin,
    return_on_rwa = EXCLUDED.return_on_rwa,
    loan_to_deposit_ratio = EXCLUDED.loan_to_deposit_ratio,
    liquid_assets_ratio = EXCLUDED.liquid_assets_ratio,
    wholesale_funding_ratio = EXCLUDED.wholesale_funding_ratio,
    brokered_deposit_ratio = EXCLUDED.brokered_deposit_ratio,
    repricing_gap_1yr_ratio = EXCLUDED.repricing_gap_1yr_ratio,
    interest_rate_risk_score = EXCLUDED.interest_rate_risk_score,
    camels_c_score = EXCLUDED.camels_c_score,
    camels_a_score = EXCLUDED.camels_a_score,
    camels_m_score = EXCLUDED.camels_m_score,
    camels_e_score = EXCLUDED.camels_e_score,
    camels_l_score = EXCLUDED.camels_l_score,
    camels_s_score = EXCLUDED.camels_s_score,
    camels_composite = EXCLUDED.camels_composite,
    pct_tier1_ratio_peer = EXCLUDED.pct_tier1_ratio_peer,
    pct_npl_ratio_peer = EXCLUDED.pct_npl_ratio_peer,
    pct_roa_peer = EXCLUDED.pct_roa_peer,
    pct_efficiency_peer = EXCLUDED.pct_efficiency_peer,
    pct_loan_deposit_peer = EXCLUDED.pct_loan_deposit_peer,
    calculated_at = CURRENT_TIMESTAMP,
    load_batch_id = EXCLUDED.load_batch_id;