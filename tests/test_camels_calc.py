"""
CAMELS Calculation Tests
Verifies ratio formulas against known values and regulatory benchmarks.
"""

import duckdb
import pytest
from pathlib import Path

CORE_DB = Path(__file__).parent.parent / "data" / "processed" / "core.duckdb"


@pytest.fixture(scope="session")
def conn():
    if not CORE_DB.exists():
        pytest.skip("Core database not found. Run ETL first.")
    conn = duckdb.connect(str(CORE_DB), read_only=True)
    yield conn
    conn.close()


# ─── Known Value Tests (from FDIC Quarterly Banking Profile) ─────

def test_tier1_ratio_calculation(conn):
    """Tier 1 RBC = Tier 1 Capital / Risk-Weighted Assets"""
    result = conn.execute("""
        SELECT
            b.institution_name,
            c.tier1_risk_based_ratio,
            f.tier1_capital,
            f.risk_weighted_assets,
            (f.tier1_capital * 1.0 / f.risk_weighted_assets) AS manual_calc
        FROM fact_camels_ratios c
        JOIN fact_bank_quarterly f ON c.bank_key = f.bank_key AND c.date_key = f.date_key
        JOIN dim_bank b ON f.bank_key = b.bank_key
        WHERE f.risk_weighted_assets > 0
        ORDER BY c.date_key DESC
        LIMIT 10
    """).fetchall()

    for row in result:
        name, stored, tier1, rwa, manual = row
        if tier1 and rwa and rwa > 0:
            expected = tier1 / rwa
            assert abs(float(stored) - float(expected)) < 0.0001, \
                f"{name}: stored={float(stored):.4f}, calc={float(expected):.4f}"


def test_npl_ratio_calculation(conn):
    """NPL Ratio = (Nonaccrual + 90+ DPD) / Total Loans"""
    result = conn.execute("""
        SELECT
            b.institution_name,
            c.npl_ratio,
            f.nonaccrual_loans,
            f.loans_90dpd_still_accruing,
            f.total_loans_gross,
            ((f.nonaccrual_loans + f.loans_90dpd_still_accruing) * 1.0 / f.total_loans_gross) AS manual_calc
        FROM fact_camels_ratios c
        JOIN fact_bank_quarterly f ON c.bank_key = f.bank_key AND c.date_key = f.date_key
        JOIN dim_bank b ON f.bank_key = b.bank_key
        WHERE f.total_loans_gross > 0
        ORDER BY c.date_key DESC
        LIMIT 10
    """).fetchall()

    for row in result:
        name, stored, nonaccrual, dpd90, loans, manual = row
        if loans and loans > 0:
            expected = (nonaccrual + dpd90) / loans
            assert abs(float(stored) - float(expected)) < 0.0001, \
                f"{name}: stored={float(stored):.4f}, calc={float(expected):.4f}"


def test_loan_to_deposit_calculation(conn):
    """Loan/Deposit = Total Loans / Total Deposits"""
    result = conn.execute("""
        SELECT
            c.loan_to_deposit_ratio,
            f.total_loans_gross,
            f.total_deposits,
            (f.total_loans_gross * 1.0 / f.total_deposits) AS manual_calc
        FROM fact_camels_ratios c
        JOIN fact_bank_quarterly f ON c.bank_key = f.bank_key AND c.date_key = f.date_key
        WHERE f.total_deposits > 0
        ORDER BY c.date_key DESC
        LIMIT 10
    """).fetchall()

    for row in result:
        stored, loans, deposits, manual = row
        if deposits and deposits > 0:
            expected = loans / deposits
            assert abs(float(stored) - float(expected)) < 0.0001


def test_efficiency_ratio_calculation(conn):
    """Efficiency = Nonint Expense / (NII + Nonint Income)"""
    result = conn.execute("""
        SELECT
            c.efficiency_ratio,
            f.total_noninterest_expense_ytd,
            f.net_interest_income_ytd,
            f.total_noninterest_income_ytd,
            (f.total_noninterest_expense_ytd * 1.0 / (f.net_interest_income_ytd + f.total_noninterest_income_ytd)) AS manual_calc
        FROM fact_camels_ratios c
        JOIN fact_bank_quarterly f ON c.bank_key = f.bank_key AND c.date_key = f.date_key
        WHERE (f.net_interest_income_ytd + f.total_noninterest_income_ytd) > 0
        ORDER BY c.date_key DESC
        LIMIT 10
    """).fetchall()

    for row in result:
        stored, nonint_exp, nii, nonint_inc, manual = row
        denom = nii + nonint_inc
        if denom > 0:
            expected = nonint_exp / denom
            assert abs(float(stored) - float(expected)) < 0.0001


def test_roa_calculation(conn):
    """ROA = Annualized Net Income / Average Assets (using same LAG logic as CAMELS SQL)"""
    result = conn.execute("""
        WITH f_lag AS (
            SELECT
                f.bank_key,
                f.date_key,
                f.net_income_ytd,
                f.total_assets,
                LAG(f.total_assets) OVER (PARTITION BY f.bank_key ORDER BY f.date_key) AS prev_total_assets,
                d.quarter
            FROM fact_bank_quarterly f
            JOIN dim_date d ON f.date_key = d.date_key
            WHERE f.total_assets > 0
        )
        SELECT
            c.roa,
            fl.net_income_ytd,
            fl.total_assets,
            fl.prev_total_assets,
            fl.quarter,
            (fl.net_income_ytd * (4.0 / fl.quarter)) / ((fl.total_assets + COALESCE(fl.prev_total_assets, fl.total_assets)) / 2.0) AS manual_calc
        FROM fact_camels_ratios c
        JOIN f_lag fl ON c.bank_key = fl.bank_key AND c.date_key = fl.date_key
        ORDER BY c.date_key DESC
        LIMIT 10
    """).fetchall()

    for row in result:
        stored, ni_ytd, assets, prev_assets, quarter, manual = row
        avg_assets = (assets + (prev_assets or assets)) / 2.0
        if avg_assets > 0:
            expected = (ni_ytd * (4.0 / quarter)) / avg_assets
            # Allow slightly more tolerance for ROA due to annualization
            assert abs(float(stored) - float(expected)) < 0.001


# ─── Component Score Boundaries ─────────────────────────────────

def test_camels_c_score_boundaries(conn):
    """Capital score 1-5 based on Tier 1 RBC thresholds."""
    result = conn.execute("""
        SELECT camels_c_score, tier1_risk_based_ratio, COUNT(*) as cnt
        FROM fact_camels_ratios
        WHERE tier1_risk_based_ratio IS NOT NULL
        GROUP BY camels_c_score, tier1_risk_based_ratio
        ORDER BY camels_c_score
    """).fetchall()

    # Verify score 1 corresponds to >= 12%
    score1 = [r for r in result if r[0] == 1]
    for r in score1:
        assert r[1] >= 0.12, f"Score 1 but Tier 1 ratio {r[1]:.2%} < 12%"

    # Verify score 5 corresponds to < 6%
    score5 = [r for r in result if r[0] == 5]
    for r in score5:
        assert r[1] < 0.06, f"Score 5 but Tier 1 ratio {r[1]:.2%} >= 6%"


def test_camels_a_score_boundaries(conn):
    """Asset quality score 1-5 based on NPL ratio thresholds."""
    result = conn.execute("""
        SELECT camels_a_score, npl_ratio, COUNT(*) as cnt
        FROM fact_camels_ratios
        WHERE npl_ratio IS NOT NULL
        GROUP BY camels_a_score, npl_ratio
        ORDER BY camels_a_score
    """).fetchall()

    # Score 1: NPL <= 1%
    score1 = [r for r in result if r[0] == 1]
    for r in score1:
        assert r[1] <= 0.01, f"Score 1 but NPL {r[1]:.2%} > 1%"

    # Score 5: NPL > 7%
    score5 = [r for r in result if r[0] == 5]
    for r in score5:
        assert r[1] > 0.07, f"Score 5 but NPL {r[1]:.2%} <= 7%"


def test_camels_composite_range(conn):
    """Composite should be 1-5."""
    result = conn.execute("""
        SELECT MIN(camels_composite), MAX(camels_composite)
        FROM fact_camels_ratios
    """).fetchone()
    assert result[0] >= 1, f"Min composite {result[0]} < 1"
    assert result[1] <= 5, f"Max composite {result[1]} > 5"


# ─── Peer Percentile Validation ─────────────────────────────────

def test_peer_percentiles_range(conn):
    """All peer percentiles should be 0-100."""
    for col in [
        "pct_tier1_ratio_peer", "pct_npl_ratio_peer", "pct_roa_peer",
        "pct_efficiency_peer", "pct_loan_deposit_peer"
    ]:
        result = conn.execute(f"""
            SELECT MIN({col}), MAX({col})
            FROM fact_camels_ratios
            WHERE {col} IS NOT NULL
        """).fetchone()
        assert result[0] >= 0, f"{col} min {result[0]} < 0"
        assert result[1] <= 100, f"{col} max {result[1]} > 100"


def test_peer_percentile_distribution(conn):
    """Percentiles should be roughly uniform within peer group."""
    result = conn.execute("""
        SELECT
            pg.peer_group_name,
            pg.peer_group_key,
            COUNT(*) as cnt,
            AVG(pct_tier1_ratio_peer) as avg_pct,
            MIN(pct_tier1_ratio_peer) as min_pct,
            MAX(pct_tier1_ratio_peer) as max_pct
        FROM fact_camels_ratios c
        JOIN dim_peer_group pg ON c.peer_group_key = pg.peer_group_key
        WHERE c.pct_tier1_ratio_peer IS NOT NULL
        GROUP BY pg.peer_group_name, pg.peer_group_key
        ORDER BY pg.peer_group_key
    """).fetchall()

    for row in result:
        name, key, cnt, avg_pct, min_pct, max_pct = row
        # With enough banks, avg should be ~50
        if cnt > 50:
            assert 40 <= avg_pct <= 60, f"{name}: avg percentile {avg_pct:.1f} not ~50"


# ─── Regulatory Benchmark Comparison ────────────────────────────

def test_community_bank_npl_benchmark(conn):
    """Community bank median NPL should be near FDIC reported ~0.85% (Q3 2024)."""
    from datetime import date
    latest_date = conn.execute("SELECT MAX(date_key) FROM fact_camels_ratios").fetchone()[0]
    latest_dt = date(int(str(latest_date)[:4]), int(str(latest_date)[4:6]), int(str(latest_date)[6:8]))

    result = conn.execute("""
        SELECT PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY npl_ratio)
        FROM fact_camels_ratios c
        JOIN dim_peer_group pg ON c.peer_group_key = pg.peer_group_key
        WHERE pg.peer_group_code = 'COMMUNITY'
          AND c.date_key = (SELECT MAX(date_key) FROM fact_camels_ratios)
          AND c.npl_ratio IS NOT NULL
    """).fetchone()

    median_npl = result[0]
    if median_npl:
        # FDIC Q3 2024: Community bank NPL ratio 0.85%
        # Allow 0.5-1.5% range for production data; wider for sample data
        if latest_dt >= date(2025, 1, 1):
            assert 0.005 <= median_npl <= 0.015, \
                f"Community bank median NPL {float(median_npl):.2%} outside expected range"
        else:
            # Sample data: wider tolerance
            assert 0.005 <= median_npl <= 0.05, \
                f"Community bank median NPL {float(median_npl):.2%} outside sample range"


def test_tier1_ratio_benchmark(conn):
    """Community bank median Tier 1 should be > 12% (well-capitalized)."""
    from datetime import date
    latest_date = conn.execute("SELECT MAX(date_key) FROM fact_camels_ratios").fetchone()[0]
    latest_dt = date(int(str(latest_date)[:4]), int(str(latest_date)[4:6]), int(str(latest_date)[6:8]))

    result = conn.execute("""
        SELECT PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY tier1_risk_based_ratio)
        FROM fact_camels_ratios c
        JOIN dim_peer_group pg ON c.peer_group_key = pg.peer_group_key
        WHERE pg.peer_group_code = 'COMMUNITY'
          AND c.date_key = (SELECT MAX(date_key) FROM fact_camels_ratios)
          AND c.tier1_risk_based_ratio IS NOT NULL
    """).fetchone()

    median_tier1 = result[0]
    if median_tier1:
        if latest_dt >= date(2025, 1, 1):
            assert median_tier1 >= 0.12, \
                f"Community bank median Tier 1 {float(median_tier1):.2%} below well-capitalized threshold"
        else:
            # Sample data: wider tolerance
            assert median_tier1 >= 0.08, \
                f"Community bank median Tier 1 {float(median_tier1):.2%} below sample threshold"


# ─── Data Consistency ───────────────────────────────────────────

def test_no_null_keys_in_camels(conn):
    result = conn.execute("""
        SELECT COUNT(*) FROM fact_camels_ratios
        WHERE bank_key IS NULL OR date_key IS NULL
    """).fetchone()
    assert result[0] == 0


def test_camels_row_count_matches_fact(conn):
    """Every fact row should have a CAMELS row for same grain."""
    result = conn.execute("""
        SELECT COUNT(*) FROM fact_bank_quarterly f
        LEFT JOIN fact_camels_ratios c ON f.bank_key = c.bank_key AND f.date_key = c.date_key
        WHERE c.bank_key IS NULL
    """).fetchone()
    assert result[0] == 0, f"{result[0]} fact rows missing CAMELS calculation"


# ─── Run as Script ──────────────────────────────────────────────

if __name__ == "__main__":
    pytest.main([__file__, "-v"])