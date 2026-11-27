-- ─────────────────────────────────────────────────────────────────
-- Staging → Core ETL
-- Transforms raw FFIEC staging tables into clean star schema
-- Run after validation passes
-- ─────────────────────────────────────────────────────────────────

-- ─── 1. Update dim_bank (SCD Type 2) ────────────────────────────
-- New banks
INSERT INTO dim_bank (
    rssd_id, institution_name, charter_type, charter_number,
    fdic_cert_number, primary_regulator, city, state, zip_code,
    county, cbsa_code, asset_size_class, is_active,
    first_report_date, last_report_date,
    valid_from, valid_to, is_current,
    created_at, updated_at
)
SELECT
    s.rssd_id,
    s.institution_name,
    CASE s.charter_type
        WHEN '1' THEN 'National'
        WHEN '2' THEN 'State Member'
        WHEN '3' THEN 'State Non-Member'
        ELSE 'Unknown'
    END AS charter_type,
    s.charter_number,
    s.fdic_cert_number,
    CASE s.primary_regulator
        WHEN '1' THEN 'OCC'
        WHEN '2' THEN 'Federal Reserve'
        WHEN '3' THEN 'FDIC'
        ELSE 'Unknown'
    END AS primary_regulator,
    s.city, s.state, s.zip_code, s.county, s.cbsa_code,
    CASE
        WHEN s.total_assets < 100000 THEN '<$100M'
        WHEN s.total_assets < 1000000 THEN '$100M-$1B'
        WHEN s.total_assets < 10000000 THEN '$1B-$10B'
        WHEN s.total_assets < 50000000 THEN '$10B-$50B'
        ELSE '>$50B'
    END AS asset_size_class,
    TRUE AS is_active,
    s.report_date AS first_report_date,
    s.report_date AS last_report_date,
    s.report_date AS valid_from,
    NULL AS valid_to,
    TRUE AS is_current,
    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
FROM stg_dim_bank s
LEFT JOIN dim_bank d ON s.rssd_id = d.rssd_id
WHERE d.rssd_id IS NULL
ON CONFLICT (rssd_id) DO NOTHING;

-- Update existing banks (close old record, insert new if changed)
WITH changed AS (
    SELECT
        s.rssd_id,
        s.institution_name,
        s.city, s.state, s.zip_code,
        s.primary_regulator,
        s.report_date,
        d.bank_key,
        d.valid_from,
        d.is_current
    FROM stg_dim_bank s
    JOIN dim_bank d ON s.rssd_id = d.rssd_id
    WHERE d.is_current = TRUE
      AND (s.institution_name != d.institution_name
           OR s.city != d.city
           OR s.state != d.state
           OR s.primary_regulator != d.primary_regulator)
)
UPDATE dim_bank
SET valid_to = c.report_date - INTERVAL '1 day',
    is_current = FALSE,
    updated_at = CURRENT_TIMESTAMP
FROM changed c
WHERE dim_bank.bank_key = c.bank_key;

INSERT INTO dim_bank (
    rssd_id, institution_name, charter_type, charter_number,
    fdic_cert_number, primary_regulator, city, state, zip_code,
    county, cbsa_code, asset_size_class, is_active,
    first_report_date, last_report_date,
    valid_from, valid_to, is_current
)
SELECT
    c.rssd_id,
    c.institution_name,
    d.charter_type,
    d.charter_number,
    d.fdic_cert_number,
    c.primary_regulator,
    c.city, c.state, c.zip_code,
    d.county, d.cbsa_code, d.asset_size_class, TRUE,
    d.first_report_date,
    c.report_date,
    c.report_date, NULL, TRUE
FROM changed c
JOIN dim_bank d ON c.rssd_id = d.rssd_id AND d.is_current = FALSE
WHERE d.valid_to = c.report_date - INTERVAL '1 day';


-- ─── 2. Update peer group assignments ───────────────────────────
-- (Run after dim_bank updates)
UPDATE dim_bank
SET asset_size_class = CASE
    WHEN total_assets < 100000 THEN '<$100M'
    WHEN total_assets < 1000000 THEN '$100M-$1B'
    WHEN total_assets < 10000000 THEN '$1B-$10B'
    WHEN total_assets < 50000000 THEN '$10B-$50B'
    ELSE '>$50B'
END,
peer_group_key = CASE
    WHEN total_assets < 1000000000 THEN 1
    WHEN total_assets < 10000000000 THEN 2
    WHEN total_assets < 50000000000 THEN 3
    WHEN total_assets < 250000000000 THEN 4
    ELSE 5
END
FROM (
    SELECT rssd_id, total_assets
    FROM fact_bank_quarterly f
    JOIN dim_date d ON f.date_key = d.date_key
    WHERE d.is_quarter_end = 1
      AND f.date_key = (SELECT MAX(date_key) FROM dim_date WHERE is_quarter_end = 1)
) latest
WHERE dim_bank.rssd_id = latest.rssd_id
  AND dim_bank.is_current = TRUE;


-- ─── 3. Load fact_bank_quarterly ────────────────────────────────
-- Aggregate from staging schedules into single fact row per bank-quarter
INSERT INTO fact_bank_quarterly (
    bank_key, date_key, regulator_key, peer_group_key,

    -- Balance Sheet
    total_assets, total_loans_gross, total_loans_net, allowance_loan_losses,
    total_deposits, total_equity, tier1_capital, total_capital, risk_weighted_assets,

    -- Loan Composition
    construction_land_dev, commercial_real_estate, commercial_industrial,
    loans_to_individuals, agricultural_loans,

    -- Asset Quality
    nonaccrual_loans, loans_90dpd_still_accruing, past_due_30_89, past_due_90_plus,
    net_charge_offs_ytd,

    -- Income Statement (YTD)
    net_interest_income_ytd, total_noninterest_income_ytd,
    total_noninterest_expense_ytd, provision_loan_losses_ytd, net_income_ytd,

    -- Quarterly (from YTD deltas)
    net_interest_income_qtr, net_income_qtr, provision_loan_losses_qtr,

    -- Liquidity / Funding
    cash_due_from_banks, securities_afs, federal_funds_sold,
    fed_funds_purchased, repo_agreements, fhlb_advances,
    brokered_deposits, total_wholesale_funding,

    -- Interest Rate Risk
    repricing_gap_1yr, repricing_gap_1_5yr,

    load_batch_id
)
SELECT
    b.bank_key,
    d.date_key,
    dr.regulator_key,
    b.peer_group_key,

    -- Balance Sheet (from RC)
    rc.total_assets,
    rc.total_loans_leases AS total_loans_gross,
    rc.loans_leases_net AS total_loans_net,
    rc.allowance_loan_losses,
    rc.total_deposits,
    rc.total_equity,
    rcr.tier1_capital,
    rcr.total_capital,
    rcr.risk_weighted_assets,

    -- Loan Composition (from RCC)
    rcc.construction_land_dev,
    rcc.commercial_real_estate,
    rcc.commercial_industrial,
    rcc.loans_to_individuals,
    rcc.agricultural_loans,

    -- Asset Quality (from RI + RCC)
    ri.nonaccrual_loans,
    ri.loans_90dpd_still_accruing,
    rcc.past_due_30_89,
    rcc.past_due_90_plus,
    ri.provision_loan_losses AS net_charge_offs_ytd,  -- approximation

    -- Income Statement YTD (from RI)
    ri.net_interest_income,
    ri.total_noninterest_income,
    ri.total_noninterest_expense,
    ri.provision_loan_losses,
    ri.net_income,

    -- Quarterly (derived in CAMELS calc)
    0, 0, 0,

    -- Liquidity (from RC + RCO)
    rco.cash_due_from_banks,
    rco.securities_afs,
    rco.federal_funds_sold,
    rco.fed_funds_purchased,
    rco.repo_agreements,
    rco.fhlb_advances,
    rce.brokered_deposits,
    rco.total_wholesale_funding,

    -- Interest Rate Risk (from RCO)
    rco.repricing_gap_1yr,
    rco.repricing_gap_1_5yr,

    'etl_run_' || strftime('%Y%m%d_%H%M%S', 'now')

FROM stg_rc_balance_sheet rc
JOIN dim_bank b ON rc.rssd_id = b.rssd_id AND b.is_current = TRUE
JOIN dim_date d ON rc.report_date = d.full_date AND d.is_quarter_end = 1
JOIN dim_regulator dr ON b.primary_regulator =
    CASE dr.regulator_name
        WHEN 'Office of the Comptroller of the Currency' THEN 'OCC'
        WHEN 'Federal Reserve System' THEN 'FED'
        WHEN 'Federal Deposit Insurance Corporation' THEN 'FDIC'
    END
LEFT JOIN stg_ri_income ri ON rc.rssd_id = ri.rssd_id AND rc.report_date = ri.report_date
LEFT JOIN stg_rc_capital rcr ON rc.rssd_id = rcr.rssd_id AND rc.report_date = rcr.report_date
LEFT JOIN stg_rc_loans rcc ON rc.rssd_id = rcc.rssd_id AND rc.report_date = rcc.report_date
LEFT JOIN stg_rc_deposits rce ON rc.rssd_id = rce.rssd_id AND rc.report_date = rce.report_date
LEFT JOIN stg_rc_other rco ON rc.rssd_id = rco.rssd_id AND rc.report_date = rco.report_date
WHERE NOT EXISTS (
    SELECT 1 FROM fact_bank_quarterly f
    WHERE f.bank_key = b.bank_key AND f.date_key = d.date_key
)
ON CONFLICT (bank_key, date_key) DO UPDATE SET
    total_assets = EXCLUDED.total_assets,
    total_loans_gross = EXCLUDED.total_loans_gross,
    total_loans_net = EXCLUDED.total_loans_net,
    allowance_loan_losses = EXCLUDED.allowance_loan_losses,
    total_deposits = EXCLUDED.total_deposits,
    total_equity = EXCLUDED.total_equity,
    tier1_capital = EXCLUDED.tier1_capital,
    total_capital = EXCLUDED.total_capital,
    risk_weighted_assets = EXCLUDED.risk_weighted_assets,
    construction_land_dev = EXCLUDED.construction_land_dev,
    commercial_real_estate = EXCLUDED.commercial_real_estate,
    commercial_industrial = EXCLUDED.commercial_industrial,
    loans_to_individuals = EXCLUDED.loans_to_individuals,
    agricultural_loans = EXCLUDED.agricultural_loans,
    nonaccrual_loans = EXCLUDED.nonaccrual_loans,
    loans_90dpd_still_accruing = EXCLUDED.loans_90dpd_still_accruing,
    past_due_30_89 = EXCLUDED.past_due_30_89,
    past_due_90_plus = EXCLUDED.past_due_90_plus,
    net_charge_offs_ytd = EXCLUDED.net_charge_offs_ytd,
    net_interest_income_ytd = EXCLUDED.net_interest_income_ytd,
    total_noninterest_income_ytd = EXCLUDED.total_noninterest_income_ytd,
    total_noninterest_expense_ytd = EXCLUDED.total_noninterest_expense_ytd,
    provision_loan_losses_ytd = EXCLUDED.provision_loan_losses_ytd,
    net_income_ytd = EXCLUDED.net_income_ytd,
    cash_due_from_banks = EXCLUDED.cash_due_from_banks,
    securities_afs = EXCLUDED.securities_afs,
    federal_funds_sold = EXCLUDED.federal_funds_sold,
    fed_funds_purchased = EXCLUDED.fed_funds_purchased,
    repo_agreements = EXCLUDED.repo_agreements,
    fhlb_advances = EXCLUDED.fhlb_advances,
    brokered_deposits = EXCLUDED.brokered_deposits,
    total_wholesale_funding = EXCLUDED.total_wholesale_funding,
    repricing_gap_1yr = EXCLUDED.repricing_gap_1yr,
    repricing_gap_1_5yr = EXCLUDED.repricing_gap_1_5yr,
    created_at = CURRENT_TIMESTAMP;