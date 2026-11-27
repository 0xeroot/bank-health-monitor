-- ─────────────────────────────────────────────────────────────────
-- FFIEC Call Reports - Staging Layer
-- Raw tables matching FFIEC schedule structures exactly
-- Loaded directly from extracted CSV/TXT files
-- ─────────────────────────────────────────────────────────────────

-- ─── Schedule RC: Balance Sheet ─────────────────────────────────
CREATE TABLE IF NOT EXISTS stg_rc_balance_sheet (
    -- Keys
    rssd_id              INTEGER NOT NULL,           -- Bank identifier
    report_date          DATE NOT NULL,              -- Quarter end date
    schedule_ri          VARCHAR(4) DEFAULT 'RC',    -- Schedule identifier

    -- Assets (RCON codes per FFIEC)
    cash_balances_due_from         BIGINT,  -- RCON0010
    securities_held_to_maturity    BIGINT,  -- RCON1754
    securities_available_for_sale  BIGINT,  -- RCON1773
    federal_funds_sold             BIGINT,  -- RCON1350
    loans_leases_net               BIGINT,  -- RCON2122
    loans_leases_gross             BIGINT,  -- RCON2123
    allowance_loan_losses          BIGINT,  -- RCON3123
    trading_assets                 BIGINT,  -- RCON3545
    premises_fixed_assets          BIGINT,  -- RCON2145
    other_real_estate_owned        BIGINT,  -- RCON2150
    intangible_assets              BIGINT,  -- RCON2143
    other_assets                   BIGINT,  -- RCON2160
    total_assets                   BIGINT,  -- RCON2170

    -- Liabilities
    total_deposits                 BIGINT,  -- RCON2200
    federal_funds_purchased        BIGINT,  -- RCON1351
    trading_liabilities            BIGINT,  -- RCON3548
    other_borrowed_money           BIGINT,  -- RCON3190
    subordinated_notes             BIGINT,  -- RCON3200
    other_liabilities              BIGINT,  -- RCON2930
    total_liabilities              BIGINT,  -- RCON2948

    -- Equity
    perpetual_preferred_stock      BIGINT,  -- RCON3283
    common_stock                   BIGINT,  -- RCON3230
    surplus                        BIGINT,  -- RCON3240
    retained_earnings              BIGINT,  -- RCON3247
    accumulated_other_comprehensive_income BIGINT,  -- RCONB530
    other_equity_components        BIGINT,  -- RCON3250
    total_equity                   BIGINT,  -- RCON3300

    -- Memo items
    total_loans_leases             BIGINT,  -- RCON2122 (gross)
    construction_land_dev          BIGINT,  -- RCON1410
    commercial_real_estate         BIGINT,  -- RCON1415
    commercial_industrial          BIGINT,  -- RCON1766
    loans_to_individuals           BIGINT,  -- RCON1975
    agricultural_loans             BIGINT,  -- RCON1590

    -- Metadata
    source_file            VARCHAR(255),
    load_timestamp         TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    load_batch_id          VARCHAR(64),

    PRIMARY KEY (rssd_id, report_date)
);

CREATE INDEX IF NOT EXISTS idx_stg_rc_date ON stg_rc_balance_sheet(report_date);


-- ─── Schedule RI: Income Statement ──────────────────────────────
CREATE TABLE IF NOT EXISTS stg_ri_income (
    rssd_id              INTEGER NOT NULL,
    report_date          DATE NOT NULL,
    schedule_ri          VARCHAR(4) DEFAULT 'RI',

    -- Interest Income
    interest_loans                   BIGINT,  -- RIAD4010
    interest_investment_securities   BIGINT,  -- RIAD4065
    interest_fed_funds_sold          BIGINT,  -- RIAD4020
    interest_trading_assets          BIGINT,  -- RIAD4060
    total_interest_income            BIGINT,  -- RIAD4107

    -- Interest Expense
    interest_deposits                BIGINT,  -- RIAD4073
    interest_fed_funds_purchased     BIGINT,  -- RIAD4180
    interest_other_borrowed          BIGINT,  -- RIAD4185
    total_interest_expense           BIGINT,  -- RIAD4079

    -- Net Interest Income
    net_interest_income              BIGINT,  -- RIAD4074

    -- Noninterest Income
    service_charges_deposits         BIGINT,  -- RIAD4080
    fiduciary_income                 BIGINT,  -- RIAD4070
    trading_revenue                  BIGINT,  -- RIADA220
    investment_banking_fees          BIGINT,  -- RIADB490
    other_noninterest_income         BIGINT,  -- RIAD4079
    total_noninterest_income         BIGINT,  -- RIAD4079

    -- Noninterest Expense
    salaries_employee_benefits       BIGINT,  -- RIAD4135
    premises_equipment               BIGINT,  -- RIAD4217
    other_noninterest_expense        BIGINT,  -- RIAD4093
    total_noninterest_expense        BIGINT,  -- RIAD4093

    -- Key P&L
    provision_loan_losses            BIGINT,  -- RIAD4230
    realized_gains_securities        BIGINT,  -- RIAD4180
    income_before_tax                BIGINT,  -- RIAD4301
    income_tax_expense               BIGINT,  -- RIAD4302
    net_income                       BIGINT,  -- RIAD4340

    -- Memo
    nonaccrual_loans                 BIGINT,  -- RIAD1403
    loans_90dpd_still_accruing       BIGINT,  -- RIAD1407
    total_loans                      BIGINT,  -- RIAD2122

    source_file            VARCHAR(255),
    load_timestamp         TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    load_batch_id          VARCHAR(64),

    PRIMARY KEY (rssd_id, report_date)
);

CREATE INDEX IF NOT EXISTS idx_stg_ri_date ON stg_ri_income(report_date);


-- ─── Schedule RC-R: Regulatory Capital ──────────────────────────
CREATE TABLE IF NOT EXISTS stg_rc_capital (
    rssd_id              INTEGER NOT NULL,
    report_date          DATE NOT NULL,
    schedule_ri          VARCHAR(4) DEFAULT 'RCR',

    -- Capital Components
    common_equity_tier1_capital    BIGINT,  -- RCONP859
    tier1_capital                  BIGINT,  -- RCON8274
    total_capital                  BIGINT,  -- RCON3792

    -- Risk-Weighted Assets
    risk_weighted_assets           BIGINT,  -- RCONA223

    -- Ratios (as reported, basis points)
    cet1_ratio_bps                 INTEGER,  -- RCONP860 * 10000
    tier1_ratio_bps                INTEGER,  -- RCON7206 * 10000
    total_capital_ratio_bps        INTEGER,  -- RCON7205 * 10000
    tier1_leverage_ratio_bps       INTEGER,  -- RCON7204 * 10000

    -- Buffers
    capital_conservation_buffer    BIGINT,  -- RCONH311
    countercyclical_buffer         BIGINT,  -- RCONH312

    source_file            VARCHAR(255),
    load_timestamp         TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    load_batch_id          VARCHAR(64),

    PRIMARY KEY (rssd_id, report_date)
);

CREATE INDEX IF NOT EXISTS idx_stg_rcr_date ON stg_rc_capital(report_date);


-- ─── Schedule RC-C: Loans (Part 1) ──────────────────────────────
CREATE TABLE IF NOT EXISTS stg_rc_loans (
    rssd_id              INTEGER NOT NULL,
    report_date          DATE NOT NULL,
    schedule_ri          VARCHAR(4) DEFAULT 'RCC',

    -- Loan Categories (gross)
    construction_land_dev          BIGINT,  -- RCON1410
    commercial_real_estate         BIGINT,  -- RCON1415
    commercial_industrial          BIGINT,  -- RCON1766
    loans_to_individuals           BIGINT,  -- RCON1975
    agricultural_loans             BIGINT,  -- RCON1590
    loans_to_foreign_govts         BIGINT,  -- RCON2081
    other_loans                    BIGINT,  -- RCON1563

    -- Past Due / Nonaccrual
    past_due_30_89                 BIGINT,  -- RCON1406
    past_due_90_plus               BIGINT,  -- RCON1407
    nonaccrual                     BIGINT,  -- RCON1403

    -- Allowance
    allowance_loan_losses          BIGINT,  -- RCON3123

    source_file            VARCHAR(255),
    load_timestamp         TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    load_batch_id          VARCHAR(64),

    PRIMARY KEY (rssd_id, report_date)
);

CREATE INDEX IF NOT EXISTS idx_stg_rcc_date ON stg_rc_loans(report_date);


-- ─── Schedule RC-E: Deposits ────────────────────────────────────
CREATE TABLE IF NOT EXISTS stg_rc_deposits (
    rssd_id              INTEGER NOT NULL,
    report_date          DATE NOT NULL,
    schedule_ri          VARCHAR(4) DEFAULT 'RCE',

    -- Deposit Types
    noninterest_demand            BIGINT,  -- RCON2210
    interest_checking             BIGINT,  -- RCON2215
    money_market                  BIGINT,  -- RCON2216
    savings                       BIGINT,  -- RCON2217
    time_deposits_under_250k      BIGINT,  -- RCON2604
    time_deposits_over_250k       BIGINT,  -- RCON2605
    total_deposits                BIGINT,  -- RCON2200

    -- Brokered / Wholesale
    brokered_deposits             BIGINT,  -- RCON2343
    fully_insured_brokered        BIGINT,  -- RCON2344

    source_file            VARCHAR(255),
    load_timestamp         TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    load_batch_id          VARCHAR(64),

    PRIMARY KEY (rssd_id, report_date)
);

CREATE INDEX IF NOT EXISTS idx_stg_rce_date ON stg_rc_deposits(report_date);


-- ─── Schedule RC-O: Other Data ──────────────────────────────────
CREATE TABLE IF NOT EXISTS stg_rc_other (
    rssd_id              INTEGER NOT NULL,
    report_date          DATE NOT NULL,
    schedule_ri          VARCHAR(4) DEFAULT 'RCO',

    -- Liquid Assets
    cash_due_from_banks           BIGINT,  -- RCON0010
    securities_afs                BIGINT,  -- RCON1773
    federal_funds_sold            BIGINT,  -- RCON1350
    total_liquid_assets           BIGINT,  -- Computed

    -- Wholesale Funding
    fed_funds_purchased           BIGINT,  -- RCON1351
    repo_agreements               BIGINT,  -- RCON2245
    fhlb_advances                 BIGINT,  -- RCON2246
    other_borrowed                BIGINT,  -- RCON3190
    total_wholesale_funding       BIGINT,  -- Computed

    -- Interest Rate Risk
    repricing_gap_1yr             BIGINT,  -- RCON4074
    repricing_gap_1_5yr           BIGINT,  -- RCON4075

    source_file            VARCHAR(255),
    load_timestamp         TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    load_batch_id          VARCHAR(64),

    PRIMARY KEY (rssd_id, report_date)
);

CREATE INDEX IF NOT EXISTS idx_stg_rco_date ON stg_rc_other(report_date);


-- ─── Bank Dimension (static metadata) ───────────────────────────
CREATE TABLE IF NOT EXISTS stg_dim_bank (
    rssd_id              INTEGER PRIMARY KEY,
    institution_name     VARCHAR(255),
    charter_type         VARCHAR(2),       -- 1=National, 2=State member, 3=State non-member
    charter_number       VARCHAR(20),
    fdic_cert_number     VARCHAR(10),
    primary_regulator    VARCHAR(2),       -- 1=OCC, 2=Fed, 3=FDIC
    city                 VARCHAR(100),
    state                VARCHAR(2),
    zip_code             VARCHAR(10),
    county               VARCHAR(100),
    cbsa_code            VARCHAR(10),
    asset_size_class     VARCHAR(2),       -- 1=<100M, 2=100M-1B, 3=1B-10B, 4=10B-50B, 5=>50B
    is_active            BOOLEAN DEFAULT TRUE,
    first_report_date    DATE,
    last_report_date     DATE,
    source_file          VARCHAR(255),
    load_timestamp       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_stg_dim_bank_state ON stg_dim_bank(state);
CREATE INDEX IF NOT EXISTS idx_stg_dim_bank_regulator ON stg_dim_bank(primary_regulator);
CREATE INDEX IF NOT EXISTS idx_stg_dim_bank_active ON stg_dim_bank(is_active);


-- ─── Load Batch Tracking ────────────────────────────────────────
CREATE TABLE IF NOT EXISTS stg_load_batches (
    batch_id             VARCHAR(64) PRIMARY KEY,
    quarter              VARCHAR(6),       -- YYYYQQ
    started_at           TIMESTAMP,
    completed_at         TIMESTAMP,
    status               VARCHAR(20),      -- running, completed, failed
    files_processed      INTEGER,
    rows_loaded          BIGINT,
    error_message        TEXT
);