-- ─────────────────────────────────────────────────────────────────
-- FFIEC Call Reports - Core Star Schema
-- Cleaned, conformed, business-ready dimensional model
-- ─────────────────────────────────────────────────────────────────

-- ─── Dimension: Date ────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS dim_date (
    date_key              INTEGER PRIMARY KEY,     -- YYYYMMDD
    full_date             DATE NOT NULL,
    year                  SMALLINT NOT NULL,
    quarter               SMALLINT NOT NULL,       -- 1-4
    year_quarter          VARCHAR(6) NOT NULL,     -- YYYYQQ
    quarter_start         DATE NOT NULL,
    quarter_end           DATE NOT NULL,
    is_quarter_end        BOOLEAN NOT NULL,
    fiscal_year           SMALLINT NOT NULL,
    fiscal_quarter        SMALLINT NOT NULL
);

-- Populate date dimension (quarter-end dates only, run once)
INSERT INTO dim_date
SELECT
    CAST(strftime('%Y%m%d', d) AS INTEGER) AS date_key,
    d AS full_date,
    CAST(strftime('%Y', d) AS SMALLINT) AS year,
    ((CAST(strftime('%m', d) AS INTEGER) - 1) // 3 + 1)::SMALLINT AS quarter,
    strftime('%Y', d) || 'Q' || ((CAST(strftime('%m', d) AS INTEGER) - 1) // 3 + 1)::VARCHAR AS year_quarter,
    date_trunc('quarter', d) AS quarter_start,
    date_trunc('quarter', d) + interval '3 months' - interval '1 day' AS quarter_end,
    TRUE AS is_quarter_end,
    CAST(strftime('%Y', d) AS SMALLINT) AS fiscal_year,
    ((CAST(strftime('%m', d) AS INTEGER) - 1) // 3 + 1)::SMALLINT AS fiscal_quarter
FROM (
    SELECT CAST(date('2010-01-01') + (n * interval '1 day') AS DATE) AS d
    FROM generate_series(0, 10000) AS n
)
WHERE d <= CURRENT_DATE
  AND d = date_trunc('quarter', d) + interval '3 months' - interval '1 day'
ON CONFLICT DO NOTHING;


-- ─── Dimension: Bank ────────────────────────────────────────────
CREATE SEQUENCE IF NOT EXISTS dim_bank_key_seq START 1;

CREATE TABLE IF NOT EXISTS dim_bank (
    bank_key              BIGINT PRIMARY KEY DEFAULT nextval('dim_bank_key_seq'),
    rssd_id               INTEGER NOT NULL,
    institution_name      VARCHAR(255) NOT NULL,
    charter_type          VARCHAR(50),             -- National, State Member, State Non-Member
    charter_number        VARCHAR(20),
    fdic_cert_number      VARCHAR(10),
    primary_regulator     VARCHAR(50),             -- OCC, Federal Reserve, FDIC
    city                  VARCHAR(100),
    state                 VARCHAR(2),
    zip_code              VARCHAR(10),
    county                VARCHAR(100),
    cbsa_code             VARCHAR(10),
    cbsa_name             VARCHAR(200),
    asset_size_class      VARCHAR(50),             -- <100M, 100M-1B, 1B-10B, 10B-50B, >50B
    is_active             BOOLEAN DEFAULT TRUE,
    first_report_date     DATE,
    last_report_date      DATE,
    -- SCD Type 2 fields
    valid_from            DATE NOT NULL,
    valid_to              DATE,
    is_current            BOOLEAN DEFAULT TRUE,
    -- Metadata
    created_at            TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at            TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_dim_bank_rssd ON dim_bank(rssd_id);
CREATE INDEX IF NOT EXISTS idx_dim_bank_state ON dim_bank(state);
CREATE INDEX IF NOT EXISTS idx_dim_bank_regulator ON dim_bank(primary_regulator);
CREATE INDEX IF NOT EXISTS idx_dim_bank_active ON dim_bank(is_current, is_active);
CREATE INDEX IF NOT EXISTS idx_dim_bank_size ON dim_bank(asset_size_class);


-- ─── Dimension: Regulator ───────────────────────────────────────
CREATE TABLE IF NOT EXISTS dim_regulator (
    regulator_key         SMALLINT PRIMARY KEY,
    regulator_code        VARCHAR(2) NOT NULL UNIQUE,  -- 1, 2, 3
    regulator_name        VARCHAR(100) NOT NULL,       -- OCC, Federal Reserve, FDIC
    regulator_abbrev      VARCHAR(10) NOT NULL
);

-- regulator_name values match dim_bank.primary_regulator labels exactly
INSERT INTO dim_regulator VALUES
    (1, '1', 'OCC', 'OCC'),
    (2, '2', 'Federal Reserve', 'FRB'),
    (3, '3', 'FDIC', 'FDIC')
ON CONFLICT DO NOTHING;


-- ─── Dimension: Peer Group ──────────────────────────────────────
CREATE TABLE IF NOT EXISTS dim_peer_group (
    peer_group_key        SMALLINT PRIMARY KEY,
    peer_group_code       VARCHAR(20) NOT NULL UNIQUE,
    peer_group_name       VARCHAR(100) NOT NULL,
    asset_min             BIGINT,
    asset_max             BIGINT,
    description           TEXT
);

-- asset_min/asset_max in thousands of dollars (FFIEC convention, matches fact tables)
INSERT INTO dim_peer_group VALUES
    (1, 'COMMUNITY', 'Community Banks (<$1B)', 0, 1000000, 'Banks under $1B assets'),
    (2, 'REGIONAL', 'Regional Banks ($1B-$10B)', 1000000, 10000000, 'Banks $1B-$10B assets'),
    (3, 'LARGE_REGIONAL', 'Large Regional ($10B-$50B)', 10000000, 50000000, 'Banks $10B-$50B assets'),
    (4, 'SUPER_REGIONAL', 'Super Regional ($50B-$250B)', 50000000, 250000000, 'Banks $50B-$250B assets'),
    (5, 'MONEY_CENTER', 'Money Center (>$250B)', 250000000, NULL, 'Banks >$250B assets')
ON CONFLICT DO NOTHING;


-- ─── Fact: Bank Quarterly Financials ────────────────────────────
CREATE TABLE IF NOT EXISTS fact_bank_quarterly (
    -- Keys
    bank_key              BIGINT NOT NULL REFERENCES dim_bank(bank_key),
    date_key              INTEGER NOT NULL REFERENCES dim_date(date_key),
    regulator_key         SMALLINT REFERENCES dim_regulator(regulator_key),
    peer_group_key        SMALLINT REFERENCES dim_peer_group(peer_group_key),

    -- Balance Sheet (in thousands per FFIEC convention)
    total_assets                  BIGINT,
    total_loans_gross             BIGINT,
    total_loans_net               BIGINT,
    allowance_loan_losses         BIGINT,
    total_deposits                BIGINT,
    total_equity                  BIGINT,
    tier1_capital                 BIGINT,
    total_capital                 BIGINT,
    risk_weighted_assets          BIGINT,

    -- Loan Composition
    construction_land_dev         BIGINT,
    commercial_real_estate        BIGINT,
    commercial_industrial         BIGINT,
    loans_to_individuals          BIGINT,
    agricultural_loans            BIGINT,

    -- Asset Quality
    nonaccrual_loans              BIGINT,
    loans_90dpd_still_accruing    BIGINT,
    past_due_30_89                BIGINT,
    past_due_90_plus              BIGINT,
    net_charge_offs_ytd           BIGINT,

    -- Income Statement (YTD)
    net_interest_income_ytd       BIGINT,
    total_noninterest_income_ytd  BIGINT,
    total_noninterest_expense_ytd BIGINT,
    provision_loan_losses_ytd     BIGINT,
    net_income_ytd                BIGINT,

    -- Quarterly (derived from YTD deltas)
    net_interest_income_qtr       BIGINT,
    net_income_qtr                BIGINT,
    provision_loan_losses_qtr     BIGINT,

    -- Liquidity / Funding
    cash_due_from_banks           BIGINT,
    securities_afs                BIGINT,
    federal_funds_sold            BIGINT,
    fed_funds_purchased           BIGINT,
    repo_agreements               BIGINT,
    fhlb_advances                 BIGINT,
    brokered_deposits             BIGINT,
    total_wholesale_funding       BIGINT,

    -- Interest Rate Risk
    repricing_gap_1yr             BIGINT,
    repricing_gap_1_5yr           BIGINT,

    -- Metadata
    load_batch_id                 VARCHAR(64),
    created_at                    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (bank_key, date_key)
);

CREATE INDEX IF NOT EXISTS idx_fact_bank_date ON fact_bank_quarterly(date_key);
CREATE INDEX IF NOT EXISTS idx_fact_bank_peer ON fact_bank_quarterly(peer_group_key);
CREATE INDEX IF NOT EXISTS idx_fact_bank_regulator ON fact_bank_quarterly(regulator_key);


-- ─── Fact: CAMELS Ratios (Pre-computed for BI) ──────────────────
CREATE TABLE IF NOT EXISTS fact_camels_ratios (
    -- Keys
    bank_key              BIGINT NOT NULL REFERENCES dim_bank(bank_key),
    date_key              INTEGER NOT NULL REFERENCES dim_date(date_key),
    regulator_key         SMALLINT REFERENCES dim_regulator(regulator_key),
    peer_group_key        SMALLINT REFERENCES dim_peer_group(peer_group_key),

    -- Capital Adequacy
    tier1_risk_based_ratio        DECIMAL(6,4),  -- Tier 1 / RWA
    total_risk_based_ratio        DECIMAL(6,4),  -- Total Capital / RWA
    tier1_leverage_ratio          DECIMAL(6,4),  -- Tier 1 / Avg Assets
    cet1_ratio                    DECIMAL(6,4),  -- CET1 / RWA

    -- Asset Quality
    npl_ratio                     DECIMAL(6,4),  -- Nonaccrual + 90dpd / Total Loans
    nco_ratio                     DECIMAL(6,4),  -- Net Charge-offs / Avg Loans
    loan_loss_reserve_coverage    DECIMAL(6,4),  -- Allowance / (Nonaccrual + 90dpd)
    cre_concentration_ratio       DECIMAL(6,4),  -- CRE Loans / Tier 1 Capital

    -- Management (proxies)
    efficiency_ratio              DECIMAL(6,4),  -- Noninterest Exp / (NII + Nonint Income)
    expense_ratio                 DECIMAL(6,4),  -- Nonint Exp / Avg Assets

    -- Earnings
    roa                           DECIMAL(6,4),  -- Net Income / Avg Assets
    roe                           DECIMAL(6,4),  -- Net Income / Avg Equity
    net_interest_margin           DECIMAL(6,4),  -- NII / Avg Earning Assets
    return_on_rwa                 DECIMAL(6,4),  -- Net Income / RWA

    -- Liquidity
    loan_to_deposit_ratio         DECIMAL(6,4),  -- Total Loans / Total Deposits
    liquid_assets_ratio           DECIMAL(6,4),  -- Liquid Assets / Total Assets
    wholesale_funding_ratio       DECIMAL(6,4),  -- Wholesale Funding / Total Assets
    brokered_deposit_ratio        DECIMAL(6,4),  -- Brokered Deposits / Total Deposits

    -- Sensitivity to Market Risk
    repricing_gap_1yr_ratio       DECIMAL(6,4),  -- 1yr Gap / Total Assets
    interest_rate_risk_score      SMALLINT,      -- 1-5 supervisory score proxy

    -- Composite (1-5 each, 1=best)
    camels_c_score                SMALLINT,
    camels_a_score                SMALLINT,
    camels_m_score                SMALLINT,
    camels_e_score                SMALLINT,
    camels_l_score                SMALLINT,
    camels_s_score                SMALLINT,
    camels_composite              SMALLINT,

    -- Peer Percentiles (0-100)
    pct_tier1_ratio_peer          DECIMAL(5,2),
    pct_npl_ratio_peer            DECIMAL(5,2),
    pct_roa_peer                  DECIMAL(5,2),
    pct_efficiency_peer           DECIMAL(5,2),
    pct_loan_deposit_peer         DECIMAL(5,2),

    -- Metadata
    calculated_at                 TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    load_batch_id                 VARCHAR(64),

    PRIMARY KEY (bank_key, date_key)
);

CREATE INDEX IF NOT EXISTS idx_camels_date ON fact_camels_ratios(date_key);
CREATE INDEX IF NOT EXISTS idx_camels_peer ON fact_camels_ratios(peer_group_key);
CREATE INDEX IF NOT EXISTS idx_camels_composite ON fact_camels_ratios(camels_composite);


-- ─── View: Latest Quarter Snapshot ──────────────────────────────
CREATE OR REPLACE VIEW v_latest_quarter AS
WITH latest_date AS (
    -- Latest quarter actually present in the data (dim_date may extend further)
    SELECT MAX(date_key) AS max_date FROM fact_bank_quarterly
)
SELECT
    b.institution_name,
    b.rssd_id,
    b.state,
    b.primary_regulator,
    b.asset_size_class,
    f.total_assets,
    f.total_loans_net,
    f.total_deposits,
    f.tier1_capital,
    c.camels_composite,
    c.camels_c_score,
    c.camels_a_score,
    c.camels_m_score,
    c.camels_e_score,
    c.camels_l_score,
    c.camels_s_score,
    c.tier1_risk_based_ratio,
    c.npl_ratio,
    c.roa,
    c.efficiency_ratio,
    c.loan_to_deposit_ratio,
    c.liquid_assets_ratio
FROM fact_bank_quarterly f
JOIN dim_bank b ON f.bank_key = b.bank_key
JOIN fact_camels_ratios c ON f.bank_key = c.bank_key AND f.date_key = c.date_key
JOIN latest_date ld ON f.date_key = ld.max_date
WHERE b.is_current = TRUE AND b.is_active = TRUE
ORDER BY f.total_assets DESC;


-- ─── View: Peer Benchmarks ──────────────────────────────────────
CREATE OR REPLACE VIEW v_peer_benchmarks AS
WITH latest_date AS (
    -- Latest quarter actually present in the data (dim_date may extend further)
    SELECT MAX(date_key) AS max_date FROM fact_camels_ratios
)
SELECT
    pg.peer_group_name,
    COUNT(*) AS bank_count,
    -- Capital
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY c.tier1_risk_based_ratio) AS median_tier1_ratio,
    PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY c.tier1_risk_based_ratio) AS p25_tier1_ratio,
    PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY c.tier1_risk_based_ratio) AS p75_tier1_ratio,
    -- Asset Quality
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY c.npl_ratio) AS median_npl_ratio,
    PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY c.npl_ratio) AS p25_npl_ratio,
    PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY c.npl_ratio) AS p75_npl_ratio,
    -- Earnings
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY c.roa) AS median_roa,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY c.efficiency_ratio) AS median_efficiency,
    -- Liquidity
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY c.loan_to_deposit_ratio) AS median_loan_deposit,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY c.liquid_assets_ratio) AS median_liquid_assets
FROM fact_camels_ratios c
JOIN dim_bank b ON c.bank_key = b.bank_key
JOIN dim_peer_group pg ON c.peer_group_key = pg.peer_group_key
JOIN latest_date ld ON c.date_key = ld.max_date
WHERE b.is_current = TRUE AND b.is_active = TRUE
GROUP BY pg.peer_group_name, pg.peer_group_key
ORDER BY pg.peer_group_key;