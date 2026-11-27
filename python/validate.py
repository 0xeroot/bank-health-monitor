"""
Data Validation for FFIEC Call Reports
Runs quality checks on staging tables before promoting to core.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from datetime import datetime

import duckdb
import pandas as pd

# ─── Configuration ──────────────────────────────────────────────
DATA_DIR = Path(__file__).parent.parent / "data"
STAGING_DB = DATA_DIR / "processed" / "staging.duckdb"
CORE_DB = DATA_DIR / "processed" / "core.duckdb"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)
logger = logging.getLogger(__name__)


# ─── Validation Rules ───────────────────────────────────────────
@dataclass
class ValidationRule:
    name: str
    sql: str
    severity: str  # "error" | "warn"
    description: str


# Core validation rules for call report data
VALIDATION_RULES: List[ValidationRule] = [
    # Referential integrity
    ValidationRule(
        name="bank_exists_in_dim",
        sql="""
            SELECT COUNT(*) AS cnt
            FROM stg_ri_loans l
            LEFT JOIN dim_bank b ON l.rssd_id = b.rssd_id
            WHERE b.rssd_id IS NULL
        """,
        severity="error",
        description="All RSSD IDs in loan data must exist in dim_bank"
    ),

    # Data completeness - critical fields
    ValidationRule(
        name="total_assets_not_null",
        sql="""
            SELECT COUNT(*) AS cnt
            FROM stg_rc_balance_sheet
            WHERE total_assets IS NULL OR total_assets <= 0
        """,
        severity="error",
        description="Total assets must be positive and non-null"
    ),

    ValidationRule(
        name="tier1_capital_not_null",
        sql="""
            SELECT COUNT(*) AS cnt
            FROM stg_rc_capital
            WHERE tier1_capital IS NULL
        """,
        severity="warn",
        description="Tier 1 capital should be reported"
    ),

    # Reasonableness bounds
    ValidationRule(
        name="npl_ratio_bounds",
        sql="""
            SELECT COUNT(*) AS cnt
            FROM stg_ri_income
            WHERE (nonaccrual_loans / NULLIF(total_loans, 0)) > 1.0
        """,
        severity="warn",
        description="NPL ratio should not exceed 100%"
    ),

    ValidationRule(
        name="roa_bounds",
        sql="""
            SELECT COUNT(*) AS cnt
            FROM stg_ri_income
            WHERE (net_income / NULLIF(total_assets, 0)) < -0.5
               OR (net_income / NULLIF(total_assets, 0)) > 0.5
        """,
        severity="warn",
        description="ROA outside [-50%, 50%] is suspicious"
    ),

    # Duplicate detection
    ValidationRule(
        name="duplicate_rssd_quarter",
        sql="""
            SELECT rssd_id, report_date, COUNT(*) AS cnt
            FROM stg_rc_balance_sheet
            GROUP BY rssd_id, report_date
            HAVING COUNT(*) > 1
        """,
        severity="error",
        description="Each bank-quarter should appear once in balance sheet"
    ),

    # Completeness thresholds
    ValidationRule(
        name="schedule_completeness",
        sql="""
            SELECT
                'RC' AS schedule,
                COUNT(DISTINCT rssd_id) AS banks_reporting,
                (SELECT COUNT(*) FROM dim_bank WHERE active = true) AS banks_expected
            FROM stg_rc_balance_sheet
            WHERE report_date = (SELECT MAX(report_date) FROM stg_rc_balance_sheet)
        """,
        severity="warn",
        description="Track reporting completeness per quarter"
    ),

    # Quarter-over-quarter sanity
    ValidationRule(
        name="assets_qoq_change",
        sql="""
            WITH ranked AS (
                SELECT
                    rssd_id,
                    report_date,
                    total_assets,
                    LAG(total_assets) OVER (PARTITION BY rssd_id ORDER BY report_date) AS prev_assets
                FROM stg_rc_balance_sheet
            )
            SELECT COUNT(*) AS cnt
            FROM ranked
            WHERE prev_assets > 0
              AND ABS(total_assets - prev_assets) / prev_assets > 2.0
        """,
        severity="warn",
        description="Flag assets changing >200% QoQ (likely merger/data error)"
    ),
]


# ─── Validation Engine ──────────────────────────────────────────
class DataValidator:
    def __init__(self, db_path: Path = STAGING_DB):
        self.db_path = db_path
        self.conn = None
        self.results: List[Dict[str, Any]] = []

    def connect(self):
        self.conn = duckdb.connect(str(self.db_path), read_only=True)

    def close(self):
        if self.conn:
            self.conn.close()

    def run_rule(self, rule: ValidationRule) -> Dict[str, Any]:
        """Execute a single validation rule."""
        try:
            result = self.conn.execute(rule.sql).fetchdf()
            passed = True
            details = ""

            if len(result) == 1 and "cnt" in result.columns:
                count = int(result["cnt"].iloc[0])
                passed = count == 0
                details = f"Violations: {count}"
            elif len(result) > 0:
                passed = False
                details = f"Rows returned: {len(result)}"
            else:
                details = "No data returned"

            return {
                "rule": rule.name,
                "severity": rule.severity,
                "description": rule.description,
                "passed": passed,
                "details": details,
                "timestamp": datetime.now().isoformat()
            }

        except Exception as e:
            return {
                "rule": rule.name,
                "severity": "error",
                "description": rule.description,
                "passed": False,
                "details": f"SQL Error: {e}",
                "timestamp": datetime.now().isoformat()
            }

    def run_all(self) -> Dict[str, Any]:
        """Run all validation rules."""
        self.connect()
        self.results = []

        logger.info(f"Running {len(VALIDATION_RULES)} validation rules...")

        for rule in VALIDATION_RULES:
            result = self.run_rule(rule)
            self.results.append(result)

            status = "✓" if result["passed"] else ("⚠" if result["severity"] == "warn" else "✗")
            logger.info(f"  {status} {rule.name}: {result['details']}")

        self.close()

        # Summary
        errors = [r for r in self.results if not r["passed"] and r["severity"] == "error"]
        warnings = [r for r in self.results if not r["passed"] and r["severity"] == "warn"]

        summary = {
            "total_rules": len(VALIDATION_RULES),
            "passed": len([r for r in self.results if r["passed"]]),
            "errors": len(errors),
            "warnings": len(warnings),
            "results": self.results,
            "overall_pass": len(errors) == 0
        }

        logger.info(f"Validation complete: {summary['passed']}/{summary['total_rules']} passed, "
                    f"{summary['errors']} errors, {summary['warnings']} warnings")

        return summary


# ─── Data Quality Metrics ───────────────────────────────────────
def compute_quality_metrics(db_path: Path = STAGING_DB) -> Dict[str, Any]:
    """Compute data quality metrics for reporting."""
    conn = duckdb.connect(str(db_path), read_only=True)

    metrics = {}

    # Reporting completeness by schedule
    schedules = ["RC", "RI", "RCC1", "RCC2"]
    for sched in schedules:
        try:
            table = f"stg_{sched.lower()}_balance_sheet" if sched == "RC" else f"stg_{sched.lower()}_income"
            result = conn.execute(f"""
                SELECT
                    report_date,
                    COUNT(DISTINCT rssd_id) AS reporting_banks
                FROM {table}
                GROUP BY report_date
                ORDER BY report_date DESC
                LIMIT 8
            """).fetchdf()
            metrics[f"{sched}_completeness"] = result.to_dict("records")
        except:
            pass

    # Null rates for key fields
    key_fields = [
        ("stg_rc_balance_sheet", ["total_assets", "total_loans", "total_deposits", "tier1_capital"]),
        ("stg_ri_income", ["net_income", "interest_income", "noninterest_income", "provision_loan_losses"]),
    ]

    null_rates = {}
    for table, fields in key_fields:
        for field in fields:
            try:
                result = conn.execute(f"""
                    SELECT
                        COUNT(*) AS total,
                        SUM(CASE WHEN {field} IS NULL THEN 1 ELSE 0 END) AS nulls
                    FROM {table}
                    WHERE report_date = (SELECT MAX(report_date) FROM {table})
                """).fetchone()
                if result and result[0] > 0:
                    null_rates[f"{table}.{field}"] = result[1] / result[0]
            except:
                pass

    metrics["null_rates_latest_quarter"] = null_rates
    conn.close()
    return metrics


# ─── CLI ────────────────────────────────────────────────────────
if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Validate FFIEC staging data")
    parser.add_argument("--db", default=str(STAGING_DB), help="Path to staging DuckDB")
    parser.add_argument("--output", help="Output JSON file for results")
    parser.add_argument("--metrics", action="store_true", help="Also compute quality metrics")
    args = parser.parse_args()

    validator = DataValidator(Path(args.db))
    summary = validator.run_all()

    if args.metrics:
        summary["quality_metrics"] = compute_quality_metrics(Path(args.db))

    if args.output:
        with open(args.output, "w") as f:
            json.dump(summary, f, indent=2)
        logger.info(f"Results written to {args.output}")

    if not summary["overall_pass"]:
        logger.error("Validation FAILED - errors detected")
        exit(1)
    else:
        logger.info("Validation PASSED")