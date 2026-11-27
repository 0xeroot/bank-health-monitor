"""
Load Staging Tables from Extracted FFIEC CSVs
Maps FFIEC schedule CSV files to staging tables with type coercion.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass

import duckdb
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent.parent / "data"
STAGING_DB = DATA_DIR / "processed" / "staging.duckdb"

# ─── FFIEC Schedule to Table Mapping ────────────────────────────
SCHEDULE_MAPPING = {
    "RC": {
        "table": "stg_rc_balance_sheet",
        "key_cols": ["rssd_id", "report_date"],
        "columns": {
            "RSSDID": "rssd_id",
            "REPDTE": "report_date",
            "RCON0010": "cash_balances_due_from",
            "RCON1754": "securities_held_to_maturity",
            "RCON1773": "securities_available_for_sale",
            "RCON1350": "federal_funds_sold",
            "RCON2122": "loans_leases_net",
            "RCON2123": "loans_leases_gross",
            "RCON3123": "allowance_loan_losses",
            "RCON3545": "trading_assets",
            "RCON2145": "premises_fixed_assets",
            "RCON2150": "other_real_estate_owned",
            "RCON2143": "intangible_assets",
            "RCON2160": "other_assets",
            "RCON2170": "total_assets",
            "RCON2200": "total_deposits",
            "RCON1351": "federal_funds_purchased",
            "RCON3548": "trading_liabilities",
            "RCON3190": "other_borrowed_money",
            "RCON3200": "subordinated_notes",
            "RCON2930": "other_liabilities",
            "RCON2948": "total_liabilities",
            "RCON3283": "perpetual_preferred_stock",
            "RCON3230": "common_stock",
            "RCON3240": "surplus",
            "RCON3247": "retained_earnings",
            "RCONB530": "accumulated_other_comprehensive_income",
            "RCON3250": "other_equity_components",
            "RCON3300": "total_equity",
            "RCON1410": "construction_land_dev",
            "RCON1415": "commercial_real_estate",
            "RCON1766": "commercial_industrial",
            "RCON1975": "loans_to_individuals",
            "RCON1590": "agricultural_loans",
        }
    },
    "RI": {
        "table": "stg_ri_income",
        "key_cols": ["rssd_id", "report_date"],
        "columns": {
            "RSSDID": "rssd_id",
            "REPDTE": "report_date",
            "RIAD4010": "interest_loans",
            "RIAD4065": "interest_investment_securities",
            "RIAD4020": "interest_fed_funds_sold",
            "RIAD4060": "interest_trading_assets",
            "RIAD4107": "total_interest_income",
            "RIAD4073": "interest_deposits",
            "RIAD4180": "interest_fed_funds_purchased",
            "RIAD4185": "interest_other_borrowed",
            "RIAD4079": "total_interest_expense",
            "RIAD4074": "net_interest_income",
            "RIAD4080": "service_charges_deposits",
            "RIAD4070": "fiduciary_income",
            "RIADA220": "trading_revenue",
            "RIADB490": "investment_banking_fees",
            "RIAD4079": "other_noninterest_income",
            "RIAD4079": "total_noninterest_income",
            "RIAD4135": "salaries_employee_benefits",
            "RIAD4217": "premises_equipment",
            "RIAD4093": "other_noninterest_expense",
            "RIAD4093": "total_noninterest_expense",
            "RIAD4230": "provision_loan_losses",
            "RIAD4180": "realized_gains_securities",
            "RIAD4301": "income_before_tax",
            "RIAD4302": "income_tax_expense",
            "RIAD4340": "net_income",
            "RIAD1403": "nonaccrual_loans",
            "RIAD1407": "loans_90dpd_still_accruing",
            "RIAD2122": "total_loans",
        }
    },
    "RCR": {
        "table": "stg_rc_capital",
        "key_cols": ["rssd_id", "report_date"],
        "columns": {
            "RSSDID": "rssd_id",
            "REPDTE": "report_date",
            "RCONP859": "common_equity_tier1_capital",
            "RCON8274": "tier1_capital",
            "RCON3792": "total_capital",
            "RCONA223": "risk_weighted_assets",
            "RCONP860": "cet1_ratio_bps",
            "RCON7206": "tier1_ratio_bps",
            "RCON7205": "total_capital_ratio_bps",
            "RCON7204": "tier1_leverage_ratio_bps",
            "RCONH311": "capital_conservation_buffer",
            "RCONH312": "countercyclical_buffer",
        }
    },
    "RCC": {
        "table": "stg_rc_loans",
        "key_cols": ["rssd_id", "report_date"],
        "columns": {
            "RSSDID": "rssd_id",
            "REPDTE": "report_date",
            "RCON1410": "construction_land_dev",
            "RCON1415": "commercial_real_estate",
            "RCON1766": "commercial_industrial",
            "RCON1975": "loans_to_individuals",
            "RCON1590": "agricultural_loans",
            "RCON2081": "loans_to_foreign_govts",
            "RCON1563": "other_loans",
            "RCON1406": "past_due_30_89",
            "RCON1407": "past_due_90_plus",
            "RCON1403": "nonaccrual",
            "RCON3123": "allowance_loan_losses",
        }
    },
    "RCE": {
        "table": "stg_rc_deposits",
        "key_cols": ["rssd_id", "report_date"],
        "columns": {
            "RSSDID": "rssd_id",
            "REPDTE": "report_date",
            "RCON2210": "noninterest_demand",
            "RCON2215": "interest_checking",
            "RCON2216": "money_market",
            "RCON2217": "savings",
            "RCON2604": "time_deposits_under_250k",
            "RCON2605": "time_deposits_over_250k",
            "RCON2200": "total_deposits",
            "RCON2343": "brokered_deposits",
            "RCON2344": "fully_insured_brokered",
        }
    },
    "RCO": {
        "table": "stg_rc_other",
        "key_cols": ["rssd_id", "report_date"],
        "columns": {
            "RSSDID": "rssd_id",
            "REPDTE": "report_date",
            "RCON0010": "cash_due_from_banks",
            "RCON1773": "securities_afs",
            "RCON1350": "federal_funds_sold",
            "RCON1351": "fed_funds_purchased",
            "RCON2245": "repo_agreements",
            "RCON2246": "fhlb_advances",
            "RCON3190": "other_borrowed",
            "RCON4074": "repricing_gap_1yr",
            "RCON4075": "repricing_gap_1_5yr",
        }
    },
}

# ─── Dimension Table ────────────────────────────────────────────
DIM_BANK_MAPPING = {
    "table": "stg_dim_bank",
    "key_cols": ["rssd_id"],
    "columns": {
        "RSSDID": "rssd_id",
        "NAME": "institution_name",
        "CHARTER": "charter_type",
        "CHARTER_NUM": "charter_number",
        "FDIC_CERT": "fdic_cert_number",
        "PRIM_REG": "primary_regulator",
        "CITY": "city",
        "STATE": "state",
        "ZIP": "zip_code",
        "COUNTY": "county",
        "CBSA": "cbsa_code",
    }
}


def find_csv_files(quarter_dir: Path) -> Dict[str, Path]:
    """Find CSV files for each schedule in extracted quarter directory."""
    files = {}
    for schedule in SCHEDULE_MAPPING.keys():
        # FFIEC naming: ALL_<SCHEDULE>_<YYYY>_<Q>.csv or similar
        pattern = f"*{schedule}*.csv"
        matches = list(quarter_dir.rglob(pattern))
        if matches:
            files[schedule] = matches[0]
            logger.info(f"Found {schedule}: {matches[0].name}")
        else:
            logger.warning(f"No CSV found for schedule {schedule} in {quarter_dir}")
    return files


def load_schedule(conn: duckdb.DuckDBPyConnection, schedule: str, csv_path: Path, batch_id: str) -> int:
    """Load a single schedule CSV into staging table."""
    mapping = SCHEDULE_MAPPING[schedule]
    table = mapping["table"]
    col_map = mapping["columns"]

    logger.info(f"Loading {schedule} from {csv_path.name}")

    # Read CSV with pandas for flexible parsing
    df = pd.read_csv(csv_path, dtype=str, low_memory=False)
    logger.info(f"  Raw rows: {len(df)}, columns: {len(df.columns)}")

    # Map columns
    available_cols = {k: v for k, v in col_map.items() if k in df.columns}
    missing = set(col_map.keys()) - set(df.columns)
    if missing:
        logger.warning(f"  Missing columns in {schedule}: {missing}")

    df = df[list(available_cols.keys())].rename(columns=available_cols)

    # Type coercion
    for col in df.columns:
        if col in ["rssd_id"]:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")
        elif col == "report_date":
            # FFIEC format: YYYYMMDD
            df[col] = pd.to_datetime(df[col], format="%Y%m%d", errors="coerce").dt.date
        elif col not in ["source_file", "load_batch_id"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Add metadata
    df["source_file"] = csv_path.name
    df["load_batch_id"] = batch_id

    # Drop rows with null keys
    key_cols = mapping["key_cols"]
    before = len(df)
    df = df.dropna(subset=key_cols)
    if len(df) < before:
        logger.warning(f"  Dropped {before - len(df)} rows with null keys")

    # Upsert into DuckDB
    if len(df) > 0:
        # Register as temp view
        conn.register("temp_df", df)

        # Build upsert
        cols = ", ".join(df.columns)
        placeholders = ", ".join(["?" for _ in df.columns])
        key_cond = " AND ".join([f"t.{k} = s.{k}" for k in key_cols])
        update_cols = [c for c in df.columns if c not in key_cols]
        update_set = ", ".join([f"{c} = EXCLUDED.{c}" for c in update_cols])

        # Insert with ON CONFLICT
        # DuckDB uses: INSERT ... ON CONFLICT DO UPDATE
        col_list = ", ".join(df.columns)
        val_list = ", ".join([f"${i+1}" for i in range(len(df.columns))])

        # Use pandas to_sql equivalent via DuckDB's INSERT FROM
        conn.execute(f"""
            INSERT INTO {table} ({col_list})
            SELECT {col_list} FROM temp_df
            ON CONFLICT ({", ".join(key_cols)}) DO UPDATE SET
            {update_set}
        """)

        logger.info(f"  Upserted {len(df)} rows into {table}")
    else:
        logger.warning(f"  No valid rows to load for {schedule}")

    return len(df)


def load_dim_bank(conn: duckdb.DuckDBPyConnection, quarter_dir: Path, batch_id: str) -> int:
    """Load bank dimension from structure file."""
    # Look for structure file (FFIEC provides institution metadata)
    struct_files = list(quarter_dir.rglob("*STRUCT*.csv")) + list(quarter_dir.rglob("*INST*.csv"))
    if not struct_files:
        logger.warning("No institution structure file found")
        return 0

    struct_file = struct_files[0]
    logger.info(f"Loading dim_bank from {struct_file.name}")

    df = pd.read_csv(struct_file, dtype=str, low_memory=False)
    mapping = DIM_BANK_MAPPING["columns"]
    available = {k: v for k, v in mapping.items() if k in df.columns}

    df = df[list(available.keys())].rename(columns=available)

    for col in ["rssd_id"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    df["is_active"] = True
    df["load_batch_id"] = batch_id

    conn.register("temp_dim", df)
    conn.execute(f"""
        INSERT INTO {mapping["table"]} ({", ".join(df.columns)})
        SELECT {", ".join(df.columns)} FROM temp_dim
        ON CONFLICT (rssd_id) DO UPDATE SET
        institution_name = EXCLUDED.institution_name,
        city = EXCLUDED.city,
        state = EXCLUDED.state,
        primary_regulator = EXCLUDED.primary_regulator,
        last_report_date = EXCLUDED.last_report_date,
        load_batch_id = EXCLUDED.load_batch_id
    """)

    logger.info(f"  Upserted {len(df)} banks")
    return len(df)


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Load FFIEC CSVs to staging")
    parser.add_argument("--quarter", required=True, help="Quarter YYYYQQ (e.g., 2024Q1)")
    parser.add_argument("--db", default=str(STAGING_DB), help="Staging DuckDB path")
    args = parser.parse_args()

    quarter_dir = DATA_DIR / "raw" / args.quarter
    if not quarter_dir.exists():
        logger.error(f"Quarter directory not found: {quarter_dir}")
        return 1

    batch_id = f"load_{args.quarter}_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}"

    conn = duckdb.connect(str(args.db))

    # Record batch start
    conn.execute("""
        INSERT INTO stg_load_batches (batch_id, quarter, started_at, status)
        VALUES (?, ?, CURRENT_TIMESTAMP, 'running')
    """, [batch_id, args.quarter])

    try:
        # Find CSV files
        csv_files = find_csv_files(quarter_dir)
        if not csv_files:
            logger.error("No schedule CSVs found")
            return 1

        # Load each schedule
        total_rows = 0
        for schedule, csv_path in csv_files.items():
            rows = load_schedule(conn, schedule, csv_path, batch_id)
            total_rows += rows

        # Load dimension
        dim_rows = load_dim_bank(conn, quarter_dir, batch_id)

        # Update batch status
        conn.execute("""
            UPDATE stg_load_batches
            SET completed_at = CURRENT_TIMESTAMP, status = 'completed',
                files_processed = ?, rows_loaded = ?
            WHERE batch_id = ?
        """, [len(csv_files) + 1, total_rows + dim_rows, batch_id])

        logger.info(f"Batch {batch_id} completed: {total_rows} fact rows, {dim_rows} dim rows")
        return 0

    except Exception as e:
        logger.error(f"Load failed: {e}")
        conn.execute("""
            UPDATE stg_load_batches
            SET completed_at = CURRENT_TIMESTAMP, status = 'failed', error_message = ?
            WHERE batch_id = ?
        """, [str(e), batch_id])
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    exit(main())