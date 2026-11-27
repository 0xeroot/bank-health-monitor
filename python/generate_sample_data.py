"""
Generate Sample FFIEC Data for Development
Creates synthetic test data matching the FFIEC schema structure.
Use for dashboard development and pipeline testing without downloading
actual FFIEC call reports (~200MB per quarter).

Run: python python/generate_sample_data.py
"""

import logging
from pathlib import Path
from typing import List, Tuple

import duckdb
import pandas as pd
import numpy as np
from datetime import date, timedelta

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent.parent / "data" / "processed"
STAGING_DB = DATA_DIR / "staging.duckdb"
CORE_DB = DATA_DIR / "core.duckdb"


# ─── Sample Bank Generation ─────────────────────────────────────
def generate_sample_banks(n_banks: int = 100) -> pd.DataFrame:
    """Generate synthetic bank metadata."""
    states = ["CA", "TX", "NY", "FL", "IL", "PA", "OH", "GA", "NC", "MI"]
    regulators = ["OCC", "Federal Reserve", "FDIC"]
    size_classes = ["<$100M", "$100M-$1B", "$1B-$10B", "$10B-$50B", ">$50B"]

    names = [
        "First National Bank", "Community Trust", "Regional Commercial",
        "Pacific Coast Bank", "Midwest Financial", "Atlantic State Bank",
        "Sunrise Bancorp", "Valley Federal", "Metro Credit", "Heritage Savings",
        "Liberty Financial", "Pioneer Bank", "Summit Trust", "Crestline Bank",
        "Granite State Bank", "Blue Ridge Savings", "Golden Gate Federal",
        "Prairie Commercial", "Bayou National", "Sierra Financial"
    ]

    banks = []
    for i in range(n_banks):
        rssd_id = 10000 + i
        name = f"{names[i % len(names)]} #{i}"
        state = states[i % len(states)]
        regulator = regulators[i % len(regulators)]

        # Assign size class (skewed toward smaller banks)
        size_idx = np.random.choice(
            [0, 1, 2, 3, 4],
            size=1,
            p=[0.4, 0.3, 0.15, 0.1, 0.05]
        )[0]
        asset_class = size_classes[size_idx]

        banks.append({
            "rssd_id": rssd_id,
            "institution_name": name,
            "charter_type": "1" if regulator == "OCC" else ("2" if regulator == "Federal Reserve" else "3"),
            "charter_number": f"{rssd_id:06d}",
            "fdic_cert_number": f"{rssd_id:05d}",
            "primary_regulator": "1" if regulator == "OCC" else ("2" if regulator == "Federal Reserve" else "3"),
            "city": "Sample City",
            "state": state,
            "zip_code": f"9{state}000",
            "county": "Sample County",
            "cbsa_code": "00000",
            "asset_size_class": asset_class,
            "is_active": True,
            "first_report_date": "2020-03-31",
            "last_report_date": "2024-06-30",
            "source_file": "sample_data.csv"
        })

    return pd.DataFrame(banks)


# ─── Generate Quarterly Data ────────────────────────────────────
def generate_quarter_data(banks: pd.DataFrame, quarter_end: date, rng: np.random.Generator) -> dict:
    """Generate one quarter's data for all banks."""
    q = quarter_end.month // 3 + 1
    prev_q_end = quarter_end - timedelta(days=90)

    rc_rows = []
    ri_rows = []
    rcr_rows = []
    rcc_rows = []
    rce_rows = []
    rco_rows = []

    for _, bank in banks.iterrows():
        rssd = bank["rssd_id"]

        # Base size based on asset class
        size_map = {
            "<$100M": (50000, 90000),      # 50M-90M
            "$100M-$1B": (150000, 900000),  # 150M-900M
            "$1B-$10B": (1500000, 8000000), # 1.5B-8B
            "$10B-$50B": (12000000, 45000000),
            ">$50B": (60000000, 300000000)
        }
        size_range = size_map[bank["asset_size_class"]]
        # size_map values are already in thousands (FFIEC unit); do NOT rescale
        total_assets = int(rng.uniform(*size_range))

        # Balance sheet (RC)
        loans_gross = int(total_assets * rng.uniform(0.55, 0.70))
        loans_net = int(loans_gross * rng.uniform(0.97, 0.99))
        allowance = int(loans_gross - loans_net)
        total_deposits = int(total_assets * rng.uniform(0.55, 0.75))
        total_equity = int(total_assets * rng.uniform(0.05, 0.12))

        rc_rows.append({
            "rssd_id": rssd,
            "report_date": quarter_end,
            "schedule_ri": "RC",
            "cash_balances_due_from": int(total_assets * 0.02),
            "securities_held_to_maturity": int(total_assets * 0.08),
            "securities_available_for_sale": int(total_assets * 0.12),
            "federal_funds_sold": int(total_assets * 0.03),
            "loans_leases_net": loans_net,
            "loans_leases_gross": loans_gross,
            "allowance_loan_losses": allowance,
            "trading_assets": int(total_assets * 0.01),
            "premises_fixed_assets": int(total_assets * 0.03),
            "other_real_estate_owned": int(loans_gross * 0.005),
            "intangible_assets": int(total_assets * 0.005),
            "other_assets": int(total_assets * 0.10),
            "total_assets": total_assets,
            "total_deposits": total_deposits,
            "federal_funds_purchased": int(total_assets * 0.02),
            "trading_liabilities": int(total_assets * 0.01),
            "other_borrowed_money": int(total_assets * 0.05),
            "subordinated_notes": int(total_assets * 0.02),
            "other_liabilities": int(total_assets * 0.08),
            "total_liabilities": int(total_assets - total_equity),
            "perpetual_preferred_stock": int(total_equity * 0.1),
            "common_stock": int(total_equity * 0.3),
            "surplus": int(total_equity * 0.2),
            "retained_earnings": int(total_equity * 0.35),
            "accumulated_other_comprehensive_income": int(total_equity * 0.02),
            "other_equity_components": int(total_equity * 0.03),
            "total_equity": total_equity,
            "total_loans_leases": loans_gross,
            "construction_land_dev": int(loans_gross * 0.08),
            "commercial_real_estate": int(loans_gross * 0.25),
            "commercial_industrial": int(loans_gross * 0.35),
            "loans_to_individuals": int(loans_gross * 0.20),
            "agricultural_loans": int(loans_gross * 0.12),
            "source_file": "sample_data.csv",
            "load_batch_id": "sample_batch",
            "load_timestamp": pd.Timestamp.now()
        })

        # Income statement (RI)
        interest_loans = int(loans_gross * 0.045)
        interest_securities = int(total_assets * 0.025)
        interest_fed_funds = int(total_assets * 0.015)
        total_interest_income = interest_loans + interest_securities + interest_fed_funds

        interest_deposits = int(total_deposits * 0.025)
        interest_fed_purchased = int(total_assets * 0.02)
        total_interest_expense = interest_deposits + interest_fed_purchased

        nii = total_interest_income - total_interest_expense

        nonint_income = int(total_assets * rng.uniform(0.005, 0.02))
        nonint_expense = int(total_assets * rng.uniform(0.02, 0.05))
        provision = int(loans_gross * rng.uniform(0.001, 0.01))
        pre_tax = nii + nonint_income - nonint_expense - provision
        tax = int(pre_tax * 0.21) if pre_tax > 0 else 0
        net_income = pre_tax - tax

        nonaccrual = int(loans_gross * rng.uniform(0.005, 0.03))
        loans_90dpd = int(loans_gross * rng.uniform(0.002, 0.01))

        ri_rows.append({
            "rssd_id": rssd,
            "report_date": quarter_end,
            "schedule_ri": "RI",
            "interest_loans": interest_loans,
            "interest_investment_securities": interest_securities,
            "interest_fed_funds_sold": interest_fed_funds,
            "interest_trading_assets": 0,
            "total_interest_income": total_interest_income,
            "interest_deposits": interest_deposits,
            "interest_fed_funds_purchased": interest_fed_purchased,
            "interest_other_borrowed": 0,
            "total_interest_expense": total_interest_expense,
            "net_interest_income": nii,
            "service_charges_deposits": int(nonint_income * 0.3),
            "fiduciary_income": int(nonint_income * 0.1),
            "trading_revenue": int(nonint_income * 0.1),
            "investment_banking_fees": int(nonint_income * 0.05),
            "other_noninterest_income": int(nonint_income * 0.45),
            "total_noninterest_income": nonint_income,
            "salaries_employee_benefits": int(nonint_expense * 0.5),
            "premises_equipment": int(nonint_expense * 0.25),
            "other_noninterest_expense": int(nonint_expense * 0.25),
            "total_noninterest_expense": nonint_expense,
            "provision_loan_losses": provision,
            "realized_gains_securities": 0,
            "income_before_tax": pre_tax,
            "income_tax_expense": tax,
            "net_income": net_income,
            "nonaccrual_loans": nonaccrual,
            "loans_90dpd_still_accruing": loans_90dpd,
            "total_loans": loans_gross,
            "source_file": "sample_data.csv",
            "load_batch_id": "sample_batch",
            "load_timestamp": pd.Timestamp.now()
        })

        # Regulatory capital (RCR)
        rwa = int(total_assets * 0.7)
        tier1_capital = int(total_equity * 0.85)
        total_capital = int(total_equity * 1.0)

        rcr_rows.append({
            "rssd_id": rssd,
            "report_date": quarter_end,
            "schedule_ri": "RCR",
            "common_equity_tier1_capital": int(tier1_capital * 0.8),
            "tier1_capital": tier1_capital,
            "total_capital": total_capital,
            "risk_weighted_assets": rwa,
            "cet1_ratio_bps": int((tier1_capital * 0.8 / rwa) * 10000) if rwa > 0 else 0,
            "tier1_ratio_bps": int((tier1_capital / rwa) * 10000) if rwa > 0 else 0,
            "total_capital_ratio_bps": int((total_capital / rwa) * 10000) if rwa > 0 else 0,
            "tier1_leverage_ratio_bps": int((tier1_capital / total_assets) * 10000),
            "capital_conservation_buffer": int(rwa * 0.25),
            "countercyclical_buffer": 0,
            "source_file": "sample_data.csv",
            "load_batch_id": "sample_batch",
            "load_timestamp": pd.Timestamp.now()
        })

        # Loans (RCC)
        rcc_rows.append({
            "rssd_id": rssd,
            "report_date": quarter_end,
            "schedule_ri": "RCC",
            "construction_land_dev": int(loans_gross * 0.08),
            "commercial_real_estate": int(loans_gross * 0.25),
            "commercial_industrial": int(loans_gross * 0.35),
            "loans_to_individuals": int(loans_gross * 0.20),
            "agricultural_loans": int(loans_gross * 0.12),
            "loans_to_foreign_govts": 0,
            "other_loans": int(loans_gross * 0.08),
            "past_due_30_89": int(loans_gross * 0.005),
            "past_due_90_plus": int(loans_gross * 0.003),
            "nonaccrual": nonaccrual,
            "allowance_loan_losses": allowance,
            "source_file": "sample_data.csv",
            "load_batch_id": "sample_batch",
            "load_timestamp": pd.Timestamp.now()
        })

        # Deposits (RCE)
        rce_rows.append({
            "rssd_id": rssd,
            "report_date": quarter_end,
            "schedule_ri": "RCE",
            "noninterest_demand": int(total_deposits * 0.35),
            "interest_checking": int(total_deposits * 0.15),
            "money_market": int(total_deposits * 0.20),
            "savings": int(total_deposits * 0.15),
            "time_deposits_under_250k": int(total_deposits * 0.10),
            "time_deposits_over_250k": int(total_deposits * 0.05),
            "total_deposits": total_deposits,
            "brokered_deposits": int(total_deposits * rng.uniform(0.0, 0.05)),
            "fully_insured_brokered": 0,
            "source_file": "sample_data.csv",
            "load_batch_id": "sample_batch",
            "load_timestamp": pd.Timestamp.now()
        })

        # Other (RCO)
        wholesale = int(total_assets * rng.uniform(0.03, 0.15))
        rco_rows.append({
            "rssd_id": rssd,
            "report_date": quarter_end,
            "schedule_ri": "RCO",
            "cash_due_from_banks": int(total_assets * 0.02),
            "securities_afs": int(total_assets * 0.12),
            "federal_funds_sold": int(total_assets * 0.03),
            "total_liquid_assets": int(total_assets * 0.17),
            "fed_funds_purchased": int(total_assets * 0.02),
            "repo_agreements": int(wholesale * 0.4),
            "fhlb_advances": int(wholesale * 0.3),
            "other_borrowed": int(wholesale * 0.3),
            "total_wholesale_funding": wholesale,
            "repricing_gap_1yr": int(total_assets * rng.uniform(-0.05, 0.05)),
            "repricing_gap_1_5yr": int(total_assets * rng.uniform(-0.10, 0.10)),
            "source_file": "sample_data.csv",
            "load_batch_id": "sample_batch",
            "load_timestamp": pd.Timestamp.now()
        })

    return {
        "rc": pd.DataFrame(rc_rows),
        "ri": pd.DataFrame(ri_rows),
        "rcr": pd.DataFrame(rcr_rows),
        "rcc": pd.DataFrame(rcc_rows),
        "rce": pd.DataFrame(rce_rows),
        "rco": pd.DataFrame(rco_rows)
    }


# ─── Main Pipeline ──────────────────────────────────────────────
def create_sample_databases(n_banks: int = 100, n_quarters: int = 8):
    """
    Create both staging and core databases with sample data.
    """
    logger.info(f"Generating sample data: {n_banks} banks x {n_quarters} quarters")

    # Create data directories
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Generate bank metadata
    rng = np.random.default_rng(42)
    banks = generate_sample_banks(n_banks)
    logger.info(f"Generated {len(banks)} sample banks")

    # Generate quarterly data (last N quarters, actual FFIEC quarter-ends)
    qmd = {1: (3, 31), 2: (6, 30), 3: (9, 30), 4: (12, 31)}
    quarter_ends = []
    year, q = 2024, 2
    for _ in range(n_quarters):
        m, dd = qmd[q]
        quarter_ends.append(date(year, m, dd))
        q -= 1
        if q == 0:
            q = 4
            year -= 1
    quarter_ends.reverse()  # oldest first

    all_quarter_data = []
    for q_end in quarter_ends:
        qdata = generate_quarter_data(banks, q_end, rng)
        all_quarter_data.append(qdata)
        logger.info(f"Generated data for quarter ending {q_end}")

    # ─── Build Staging DB ────────────────────────────────────────
    logger.info("Building staging database...")
    if STAGING_DB.exists():
        STAGING_DB.unlink()

    staging_conn = duckdb.connect(str(STAGING_DB))

    # Execute staging DDL
    ddl = (Path(__file__).parent.parent / "sql" / "01_staging" /
           "01_create_staging_tables.sql").read_text()
    for stmt in ddl.split(";"):
        stmt = stmt.strip()
        if stmt:
            staging_conn.execute(stmt)

    # Load dimension
    dim_df = banks.copy()
    dim_df["load_timestamp"] = pd.Timestamp.now()
    staging_conn.register("tmp_dim", dim_df)
    staging_conn.execute("""
        INSERT INTO stg_dim_bank (
            rssd_id, institution_name, charter_type, charter_number,
            fdic_cert_number, primary_regulator, city, state, zip_code,
            county, cbsa_code, asset_size_class, is_active,
            first_report_date, last_report_date, source_file, load_timestamp
        )
        SELECT
            rssd_id, institution_name, charter_type, charter_number,
            fdic_cert_number, primary_regulator, city, state, zip_code,
            county, cbsa_code, asset_size_class, is_active,
            first_report_date, last_report_date, source_file, load_timestamp
        FROM tmp_dim
    """)
    staging_conn.unregister("tmp_dim")
    logger.info(f"Loaded {len(banks)} banks into stg_dim_bank")

    # Load fact tables
    for qdata in all_quarter_data:
        for table, df in [
            ("stg_rc_balance_sheet", qdata["rc"]),
            ("stg_ri_income", qdata["ri"]),
            ("stg_rc_capital", qdata["rcr"]),
            ("stg_rc_loans", qdata["rcc"]),
            ("stg_rc_deposits", qdata["rce"]),
            ("stg_rc_other", qdata["rco"])
        ]:
            if df.empty:
                continue
            staging_conn.register("tmp_df", df)
            cols = ", ".join(df.columns)
            staging_conn.execute(f"""
                INSERT INTO {table} ({cols})
                SELECT {cols} FROM tmp_df
            """)
            staging_conn.unregister("tmp_df")
        logger.info(f"Loaded quarter data into staging")

    # Record batch
    staging_conn.execute("""
        INSERT INTO stg_load_batches
        VALUES ('sample_batch', '2024Q2', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 'completed', 6, 0, NULL)
    """)

    staging_conn.close()
    logger.info(f"Staging database created: {STAGING_DB}")

    # ─── Build Core DB ──────────────────────────────────────────
    logger.info("Building core database...")
    if CORE_DB.exists():
        CORE_DB.unlink()

    core_conn = duckdb.connect(str(CORE_DB))

    # Execute core DDL
    core_ddl = (Path(__file__).parent.parent / "sql" / "02_core" /
                "01_create_core_schema.sql").read_text()
    for stmt in core_ddl.split(";"):
        stmt = stmt.strip()
        if stmt:
            core_conn.execute(stmt)
    logger.info("Core schema created")

    # Attach staging for cross-DB operations
    core_conn.execute(f"ATTACH '{STAGING_DB}' AS staging (READ_ONLY)")

    # Load dim_bank from staging
    core_conn.execute("""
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
            END,
            s.charter_number,
            s.fdic_cert_number,
            CASE s.primary_regulator
                WHEN '1' THEN 'OCC'
                WHEN '2' THEN 'Federal Reserve'
                WHEN '3' THEN 'FDIC'
                ELSE 'Unknown'
            END,
            s.city, s.state, s.zip_code,
            s.county, s.cbsa_code,
            s.asset_size_class,
            s.is_active,
            s.first_report_date,
            s.last_report_date,
            s.first_report_date,
            NULL,
            TRUE,
            CURRENT_TIMESTAMP,
            CURRENT_TIMESTAMP
        FROM staging.stg_dim_bank s
    """)
    logger.info("Loaded dim_bank")

    # Load facts
    for qdata in all_quarter_data:
        q_end = qdata["rc"]["report_date"].iloc[0] if not qdata["rc"].empty else None
        if q_end is None:
            continue

        date_key = int(q_end.strftime("%Y%m%d"))

        # Insert fact rows
        rc = qdata["rc"]
        ri = qdata["ri"]
        rcr = qdata["rcr"]

        if rc.empty:
            continue

        # Merge data
        merged = rc.merge(
            ri[["rssd_id", "report_date", "nonaccrual_loans", "loans_90dpd_still_accruing",
                "net_interest_income", "total_noninterest_income", "total_noninterest_expense",
                "provision_loan_losses", "net_income"]],
            on=["rssd_id", "report_date"], how="left"
        ).merge(
            rcr[["rssd_id", "report_date", "tier1_capital", "total_capital",
                "risk_weighted_assets"]],
            on=["rssd_id", "report_date"], how="left"
        )

        core_conn.register("tmp_fact", merged)

        # Get bank keys
        core_conn.execute(f"""
            INSERT INTO fact_bank_quarterly (
                bank_key, date_key, regulator_key, peer_group_key,
                total_assets, total_loans_gross, total_loans_net, allowance_loan_losses,
                total_deposits, total_equity, tier1_capital, total_capital, risk_weighted_assets,
                construction_land_dev, commercial_real_estate, commercial_industrial,
                loans_to_individuals, agricultural_loans,
                nonaccrual_loans, loans_90dpd_still_accruing,
                net_charge_offs_ytd,
                net_interest_income_ytd, total_noninterest_income_ytd,
                total_noninterest_expense_ytd, provision_loan_losses_ytd, net_income_ytd,
                net_interest_income_qtr, net_income_qtr, provision_loan_losses_qtr,
                cash_due_from_banks, securities_afs, federal_funds_sold,
                fed_funds_purchased, repo_agreements, fhlb_advances,
                brokered_deposits, total_wholesale_funding,
                repricing_gap_1yr, repricing_gap_1_5yr,
                load_batch_id
            )
            SELECT
                b.bank_key,
                {date_key},
                CASE
                    WHEN b.primary_regulator = 'OCC' THEN 1
                    WHEN b.primary_regulator = 'Federal Reserve' THEN 2
                    WHEN b.primary_regulator = 'FDIC' THEN 3
                    ELSE NULL
                END,
                -- Peer group (thousands of dollars; matches dim_peer_group)
                CASE
                    WHEN tmp.total_assets < 1000000 THEN 1
                    WHEN tmp.total_assets < 10000000 THEN 2
                    WHEN tmp.total_assets < 50000000 THEN 3
                    WHEN tmp.total_assets < 250000000 THEN 4
                    ELSE 5
                END,
                tmp.total_assets,
                tmp.loans_leases_gross,
                tmp.loans_leases_net,
                tmp.allowance_loan_losses,
                tmp.total_deposits,
                tmp.total_equity,
                tmp.tier1_capital,
                tmp.total_capital,
                tmp.risk_weighted_assets,
                tmp.construction_land_dev,
                tmp.commercial_real_estate,
                tmp.commercial_industrial,
                tmp.loans_to_individuals,
                tmp.agricultural_loans,
                COALESCE(tmp.nonaccrual_loans, 0),
                COALESCE(tmp.loans_90dpd_still_accruing, 0),
                COALESCE(tmp.provision_loan_losses, 0),
                COALESCE(tmp.net_interest_income, 0),
                COALESCE(tmp.total_noninterest_income, 0),
                COALESCE(tmp.total_noninterest_expense, 0),
                COALESCE(tmp.provision_loan_losses, 0),
                COALESCE(tmp.net_income, 0),
                0, 0, 0,
                tmp.cash_balances_due_from,
                tmp.securities_available_for_sale,
                tmp.federal_funds_sold,
                tmp.federal_funds_purchased,
                0, 0, 0, 0,
                0, 0,
                'sample_batch'
            FROM tmp_fact tmp
            JOIN dim_bank b ON tmp.rssd_id = b.rssd_id
            WHERE b.is_current = TRUE
            ON CONFLICT (bank_key, date_key) DO NOTHING
        """)
        core_conn.unregister("tmp_fact")
        logger.info(f"Loaded {len(rc)} bank-quarter rows for {q_end}")

    core_conn.execute("DETACH staging")

    # Run CAMELS calculation
    # camels_ratios.sql is a single WITH...INSERT statement — execute it as-is.
    # Failure here is a real defect; do not swallow it.
    camels_sql = (Path(__file__).parent.parent / "sql" / "03_marts" /
                  "camels_ratios.sql").read_text()
    core_conn.execute(camels_sql)
    logger.info("CAMELS ratios calculated")

    core_conn.close()
    logger.info(f"Core database created: {CORE_DB}")

    # Summary
    verify_conn = duckdb.connect(str(CORE_DB), read_only=True)
    n_banks = verify_conn.execute("SELECT COUNT(*) FROM dim_bank").fetchone()[0]
    n_facts = verify_conn.execute("SELECT COUNT(*) FROM fact_bank_quarterly").fetchone()[0]
    n_camels = verify_conn.execute("SELECT COUNT(*) FROM fact_camels_ratios").fetchone()[0]
    verify_conn.close()

    logger.info("=" * 50)
    logger.info("Sample data generation complete!")
    logger.info(f"  Banks: {n_banks}")
    logger.info(f"  Fact rows: {n_facts}")
    logger.info(f"  CAMELS rows: {n_camels}")
    logger.info("=" * 50)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Generate sample FFIEC data for development")
    parser.add_argument("--banks", type=int, default=100, help="Number of banks (default: 100)")
    parser.add_argument("--quarters", type=int, default=8, help="Number of quarters (default: 8)")
    args = parser.parse_args()

    create_sample_databases(args.banks, args.quarters)
