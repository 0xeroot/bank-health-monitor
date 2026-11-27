"""
Bank Health Monitor - Streamlit Dashboard
Connects to core.duckdb and displays CAMELS ratios, peer benchmarks, and alerts.

Run: streamlit run dashboard/app.py
"""

import os
import sys
from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ─── Database Path ──────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).parent.parent
CORE_DB = PROJECT_ROOT / "data" / "processed" / "core.duckdb"


# ─── Data Connection ────────────────────────────────────────────
@st.cache_resource
def get_conn():
    """Get DuckDB connection to core database."""
    if not CORE_DB.exists():
        st.error(f"Core database not found at {CORE_DB}. Run the ETL pipeline first.")
        st.stop()
    return duckdb.connect(str(CORE_DB), read_only=True)


@st.cache_data(ttl=300)
def load_latest_quarter() -> pd.DataFrame:
    """Load latest quarter CAMELS snapshot."""
    conn = get_conn()
    df = conn.execute("""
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
            c.total_risk_based_ratio,
            c.npl_ratio,
            c.nco_ratio,
            c.loan_loss_reserve_coverage,
            c.cre_concentration_ratio,
            c.efficiency_ratio,
            c.roa,
            c.roe,
            c.net_interest_margin,
            c.loan_to_deposit_ratio,
            c.liquid_assets_ratio,
            c.wholesale_funding_ratio,
            c.brokered_deposit_ratio,
            c.repricing_gap_1yr_ratio,
            c.pct_tier1_ratio_peer,
            c.pct_npl_ratio_peer,
            c.pct_roa_peer,
            c.pct_efficiency_peer,
            c.pct_loan_deposit_peer,
            d.year_quarter
        FROM fact_camels_ratios c
        JOIN fact_bank_quarterly f ON c.bank_key = f.bank_key AND c.date_key = f.date_key
        JOIN dim_bank b ON f.bank_key = b.bank_key
        JOIN dim_date d ON f.date_key = d.date_key
        WHERE b.is_current = TRUE
          AND b.is_active = TRUE
          AND f.date_key = (SELECT MAX(date_key) FROM fact_bank_quarterly)
        ORDER BY f.total_assets DESC
    """).fetchdf()
    return df


@st.cache_data(ttl=300)
def load_peer_benchmarks() -> pd.DataFrame:
    """Load peer group benchmarks."""
    conn = get_conn()
    df = conn.execute("""
        SELECT
            pg.peer_group_name,
            COUNT(*) AS bank_count,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY c.tier1_risk_based_ratio) AS median_tier1,
            PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY c.tier1_risk_based_ratio) AS p25_tier1,
            PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY c.tier1_risk_based_ratio) AS p75_tier1,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY c.npl_ratio) AS median_npl,
            PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY c.npl_ratio) AS p25_npl,
            PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY c.npl_ratio) AS p75_npl,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY c.roa) AS median_roa,
            PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY c.roa) AS p25_roa,
            PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY c.roa) AS p75_roa,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY c.efficiency_ratio) AS median_efficiency,
            PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY c.efficiency_ratio) AS p25_efficiency,
            PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY c.efficiency_ratio) AS p75_efficiency,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY c.loan_to_deposit_ratio) AS median_loan_deposit,
            PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY c.loan_to_deposit_ratio) AS p25_loan_deposit,
            PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY c.loan_to_deposit_ratio) AS p75_loan_deposit,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY c.liquid_assets_ratio) AS median_liquid,
            PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY c.liquid_assets_ratio) AS p25_liquid,
            PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY c.liquid_assets_ratio) AS p75_liquid
        FROM fact_camels_ratios c
        JOIN dim_bank b ON c.bank_key = b.bank_key
        JOIN dim_peer_group pg ON c.peer_group_key = pg.peer_group_key
        WHERE b.is_current = TRUE
          AND b.is_active = TRUE
          AND c.date_key = (SELECT MAX(date_key) FROM fact_camels_ratios)
        GROUP BY pg.peer_group_name, pg.peer_group_key
        ORDER BY pg.peer_group_key
    """).fetchdf()
    return df


@st.cache_data(ttl=300)
def load_trends(bank_name: str, quarters: int = 8) -> pd.DataFrame:
    """Load CAMELS trends for a specific bank."""
    conn = get_conn()
    df = conn.execute("""
        SELECT
            d.year_quarter,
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
            f.total_assets
        FROM fact_camels_ratios c
        JOIN fact_bank_quarterly f ON c.bank_key = f.bank_key AND c.date_key = f.date_key
        JOIN dim_bank b ON f.bank_key = b.bank_key
        JOIN dim_date d ON c.date_key = d.date_key
        WHERE b.institution_name ILIKE ?
          AND b.is_current = TRUE
        ORDER BY d.date_key DESC
        LIMIT ?
    """, [f"%{bank_name}%", quarters]).fetchdf()
    return df


# ─── App State ───────────────────────────────────────────────────
st.set_page_config(
    page_title="Bank Health Monitor",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("🏦 Bank Health Monitor")
st.caption("CAMELS ratings dashboard for US banks from FFIEC Call Reports")

# Load data
df = load_latest_quarter()
benchmarks = load_peer_benchmarks()

if df.empty:
    st.warning("No data loaded. Run the pipeline first.")
    st.stop()

# ─── Sidebar Filters ────────────────────────────────────────────
st.sidebar.header("Filters")

# Peer group filter
peer_groups = sorted(df["asset_size_class"].unique().tolist())
selected_peer = st.sidebar.multiselect("Peer Group", peer_groups, default=peer_groups)

# State filter
states = sorted(df["state"].dropna().unique().tolist())
selected_states = st.sidebar.multiselect("State", states, default=[])

# Regulator filter
regulators = sorted(df["primary_regulator"].dropna().unique().tolist())
selected_reg = st.sidebar.multiselect("Regulator", regulators, default=regulators)

# Composite score filter
score_options = ["All", "1 - Strong", "2 - Satisfactory", "3 - Less Than Satisfactory", "4 - Deficient", "5 - Critical"]
selected_score = st.sidebar.radio("CAMELS Composite", score_options, index=0)

# Apply filters
filtered = df

if selected_peer:
    peer_map = {
        "<$100M": "Community Banks (<$1B)",
        "$100M-$1B": "Community Banks (<$1B)",
        "$1B-$10B": "Regional Banks ($1B-$10B)",
        "$10B-$50B": "Large Regional ($10B-$50B)",
        ">$50B": "Money Center (>$250B)"
    }
    # Simple mapping - filter by asset_size_class directly
    filtered = filtered[filtered["asset_size_class"].isin(selected_peer)]

if selected_states:
    filtered = filtered[filtered["state"].isin(selected_states)]

if selected_reg:
    filtered = filtered[filtered["primary_regulator"].isin(selected_reg)]

if selected_score != "All":
    score_num = selected_score.split(" ")[0]
    filtered = filtered[filtered["camels_composite"].astype(str) == score_num]

st.sidebar.info(f"Showing {len(filtered)} of {len(df)} banks")

# ─── KPI Row ────────────────────────────────────────────────────
col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Total Banks", f"{len(filtered):,}")
col2.metric("Avg Composite", f"{filtered['camels_composite'].mean():.2f}")
col3.metric("Critical Banks (≥4)", f"{(filtered['camels_composite'] >= 4).sum():,}")
col4.metric("Avg Tier 1 RBC", f"{(filtered['tier1_risk_based_ratio'] * 100).mean():.1f}%")
col5.metric("Avg NPL Ratio", f"{(filtered['npl_ratio'] * 100).mean():.2f}%")

st.divider()

# ─── Page Tabs ──────────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Executive Summary",
    "Capital Adequacy",
    "Asset Quality",
    "Earnings & Efficiency",
    "Liquidity & Risk"
])

# ─── Tab 1: Executive Summary ───────────────────────────────────
with tab1:
    st.subheader("Composite CAMELS Distribution")

    # Distribution histogram
    fig = px.histogram(
        filtered,
        x="camels_composite",
        nbins=5,
        text_auto="count",
        labels={"camels_composite": "CAMELS Composite Score (1=Strong, 5=Critical)"},
        color_discrete_sequence=["#2ecc71", "#27ae60", "#f39c12", "#e74c3c", "#c0392b"]
    )
    fig.update_layout(
        height=400,
        template="plotly_white",
        title="Distribution of CAMELS Composite Ratings",
        xaxis=dict(tickvals=[1, 2, 3, 4, 5],
                   ticktext=["1 - Strong", "2 - Satisfactory", "3 - Less Sat.", "4 - Deficient", "5 - Critical"])
    )
    st.plotly_chart(fig, use_container_width=True)

    col_a, col_b = st.columns(2)

    with col_a:
        st.subheader("Top 20 Largest Banks")
        top_banks = filtered.nlargest(20, "total_assets")
        st.dataframe(
            top_banks[["institution_name", "state", "total_assets", "camels_composite",
                        "tier1_risk_based_ratio", "npl_ratio", "roa"]].style
            .format({
                "total_assets": lambda x: f"${x:,.0f}K",
                "tier1_risk_based_ratio": "{:.2%}",
                "npl_ratio": "{:.2%}",
                "roa": "{:.2%}"
            }),
            use_container_width=True,
            height=400
        )

    with col_b:
        st.subheader("Watchlist - Critical Banks (Composite ≥ 4)")
        critical = filtered[filtered["camels_composite"] >= 4].nlargest(50, "total_assets")
        if not critical.empty:
            st.dataframe(
                critical[["institution_name", "state", "total_assets", "camels_composite",
                            "tier1_risk_based_ratio", "npl_ratio", "roa"]].style
                .format({
                    "total_assets": lambda x: f"${x:,.0f}K",
                    "tier1_risk_based_ratio": "{:.2%}",
                    "npl_ratio": "{:.2%}",
                    "roa": "{:.2%}"
                }),
                use_container_width=True,
                height=400
            )
        else:
            st.success("No banks with composite score ≥ 4 in current filter")

# ─── Tab 2: Capital Adequacy ────────────────────────────────────
with tab2:
    st.subheader("Capital Adequacy Analysis")

    col_a, col_b = st.columns(2)

    with col_a:
        # Tier 1 distribution
        fig = px.histogram(
            filtered,
            x="tier1_risk_based_ratio",
            nbins=50,
            labels={"tier1_risk_based_ratio": "Tier 1 Risk-Based Capital Ratio"},
            marginal_box=True
        )
        fig.add_vline(x=0.10, line_dash="dash", line_color="red",
                      annotation_text="Well-Capitalized 10%", annotation_position="top right")
        fig.add_vline(x=0.08, line_dash="dot", line_color="orange",
                      annotation_text="Adequate 8%", annotation_position="top right")
        fig.update_layout(height=400, template="plotly_white")
        st.plotly_chart(fig, use_container_width=True)

    with col_b:
        # Capital component scatter
        fig = px.scatter(
            filtered,
            x="tier1_risk_based_ratio",
            y="total_risk_based_ratio",
            color="asset_size_class",
            hover_data=["institution_name", "state"],
            labels={
                "tier1_risk_based_ratio": "Tier 1 RBC",
                "total_risk_based_ratio": "Total RBC"
            },
            opacity=0.6
        )
        fig.update_layout(height=400, template="plotly_white",
                          title="Tier 1 vs Total Risk-Based Capital")
        st.plotly_chart(fig, use_container_width=True)

    # Peer benchmarks table
    st.subheader("Peer Group Capital Benchmarks")
    bench_display = benchmarks[["peer_group_name", "bank_count",
                                   "median_tier1", "p25_tier1", "p75_tier1"]].copy()
    bench_display.columns = ["Peer Group", "Banks", "Median Tier 1", "P25", "P75"]
    st.dataframe(
        bench_display.style.format({
            "Median Tier 1": "{:.1%}",
            "P25": "{:.1%}",
            "P75": "{:.1%}"
        }),
        use_container_width=True
    )

# ─── Tab 3: Asset Quality ──────────────────────────────────────
with tab3:
    st.subheader("Asset Quality Analysis")

    col_a, col_b = st.columns(2)

    with col_a:
        # NPL distribution
        fig = px.histogram(
            filtered,
            x="npl_ratio",
            nbins=50,
            labels={"npl_ratio": "Non-Performing Loan Ratio"},
            marginal_box=True
        )
        fig.add_vline(x=0.04, line_dash="dash", line_color="red",
                      annotation_text="Critical 4%", annotation_position="top right")
        fig.add_vline(x=0.07, line_dash="dash", line_color="darkred",
                      annotation_text="Critical 7%", annotation_position="top right")
        fig.update_layout(height=400, template="plotly_white")
        st.plotly_chart(fig, use_container_width=True)

    with col_b:
        # NPL vs Reserve Coverage
        fig = px.scatter(
            filtered,
            x="npl_ratio",
            y="loan_loss_reserve_coverage",
            color="asset_size_class",
            hover_data=["institution_name", "state"],
            labels={
                "npl_ratio": "NPL Ratio",
                "loan_loss_reserve_coverage": "Reserve Coverage (ALLL / NPLs)"
            },
            opacity=0.6
        )
        fig.add_hline(y=1.0, line_dash="dash", line_color="green",
                      annotation_text="100% Coverage")
        fig.update_layout(height=400, template="plotly_white",
                          title="NPL vs Reserve Coverage")
        st.plotly_chart(fig, use_container_width=True)

    # CRE concentration
    st.subheader("CRE Concentration (CRE Loans / Tier 1 Capital)")
    fig = px.histogram(
        filtered,
        x="cre_concentration_ratio",
        nbins=50,
        labels={"cre_concentration_ratio": "CRE Concentration Ratio"},
        marginal_box=True
    )
    fig.add_vline(x=2.0, line_dash="dash", line_color="orange",
                  annotation_text="Watch 200%", annotation_position="top right")
    fig.add_vline(x=3.0, line_dash="dash", line_color="red",
                  annotation_text="Critical 300%", annotation_position="top right")
    fig.update_layout(height=300, template="plotly_white")
    st.plotly_chart(fig, use_container_width=True)

    # Peer benchmarks
    st.subheader("Peer Group Asset Quality Benchmarks")
    bench_npl = benchmarks[["peer_group_name", "bank_count",
                               "median_npl", "p25_npl", "p75_npl"]].copy()
    bench_npl.columns = ["Peer Group", "Banks", "Median NPL", "P25", "P75"]
    st.dataframe(
        bench_npl.style.format({
            "Median NPL": "{:.2%}",
            "P25": "{:.2%}",
            "P75": "{:.2%}"
        }),
        use_container_width=True
    )

# ─── Tab 4: Earnings & Efficiency ──────────────────────────────
with tab4:
    st.subheader("Earnings Analysis")

    col_a, col_b = st.columns(2)

    with col_a:
        # ROA distribution
        fig = px.histogram(
            filtered,
            x="roa",
            nbins=50,
            labels={"roa": "Return on Assets (Annualized)"},
            marginal_box=True
        )
        fig.add_vline(x=0.0, line_dash="dash", line_color="red",
                      annotation_text="Breakeven", annotation_position="top right")
        fig.add_vline(x=0.01, line_dash="dash", line_color="green",
                      annotation_text="Healthy 1%", annotation_position="top right")
        fig.update_layout(height=400, template="plotly_white")
        st.plotly_chart(fig, use_container_width=True)

    with col_b:
        # Efficiency distribution
        fig = px.histogram(
            filtered,
            x="efficiency_ratio",
            nbins=50,
            labels={"efficiency_ratio": "Efficiency Ratio"},
            marginal_box=True
        )
        fig.add_vline(x=0.60, line_dash="dash", line_color="green",
                      annotation_text="Good 60%", annotation_position="top right")
        fig.add_vline(x=0.75, line_dash="dash", line_color="orange",
                      annotation_text="Watch 75%", annotation_position="top right")
        fig.update_layout(height=400, template="plotly_white")
        st.plotly_chart(fig, use_container_width=True)

    # ROA vs Efficiency scatter
    st.subheader("ROA vs Efficiency Ratio")
    fig = px.scatter(
        filtered,
        x="efficiency_ratio",
        y="roa",
        color="asset_size_class",
        hover_data=["institution_name", "state"],
        labels={
            "efficiency_ratio": "Efficiency Ratio",
            "roa": "ROA (Annualized)"
        },
        opacity=0.5
    )
    fig.update_layout(height=400, template="plotly_white")
    st.plotly_chart(fig, use_container_width=True)

    # Peer benchmarks
    st.subheader("Peer Group Earnings Benchmarks")
    bench_earn = benchmarks[["peer_group_name", "bank_count",
                                "median_roa", "p25_roa", "p75_roa",
                                "median_efficiency", "p25_efficiency", "p75_efficiency"]].copy()
    bench_earn.columns = ["Peer Group", "Banks", "Median ROA", "P25 ROA", "P75 ROA",
                           "Median Efficiency", "P25 Eff", "P75 Eff"]
    st.dataframe(
        bench_earn.style.format({
            "Median ROA": "{:.2%}", "P25 ROA": "{:.2%}", "P75 ROA": "{:.2%}",
            "Median Efficiency": "{:.1%}", "P25 Eff": "{:.1%}", "P75 Eff": "{:.1%}"
        }),
        use_container_width=True
    )

# ─── Tab 5: Liquidity & Risk ───────────────────────────────────
with tab5:
    st.subheader("Liquidity Analysis")

    col_a, col_b = st.columns(2)

    with col_a:
        # Loan/Deposit distribution
        fig = px.histogram(
            filtered,
            x="loan_to_deposit_ratio",
            nbins=50,
            labels={"loan_to_deposit_ratio": "Loan to Deposit Ratio"},
            marginal_box=True
        )
        fig.add_vline(x=1.0, line_dash="dash", line_color="red",
                      annotation_text="100% L/D", annotation_position="top right")
        fig.update_layout(height=400, template="plotly_white")
        st.plotly_chart(fig, use_container_width=True)

    with col_b:
        # Liquid assets distribution
        fig = px.histogram(
            filtered,
            x="liquid_assets_ratio",
            nbins=50,
            labels={"liquid_assets_ratio": "Liquid Assets / Total Assets"},
            marginal_box=True
        )
        fig.add_vline(x=0.10, line_dash="dash", line_color="orange",
                      annotation_text="Watch 10%", annotation_position="top right")
        fig.update_layout(height=400, template="plotly_white")
        st.plotly_chart(fig, use_container_width=True)

    # L/D vs Liquid Assets scatter
    st.subheader("Loan/Deposit vs Liquid Assets")
    fig = px.scatter(
        filtered,
        x="loan_to_deposit_ratio",
        y="liquid_assets_ratio",
        color="asset_size_class",
        hover_data=["institution_name", "state"],
        labels={
            "loan_to_deposit_ratio": "Loan/Deposit Ratio",
            "liquid_assets_ratio": "Liquid Assets / Assets"
        },
        opacity=0.5
    )
    fig.add_vline(x=1.0, line_dash="dash", line_color="red")
    fig.add_hline(y=0.10, line_dash="dash", line_color="orange")
    fig.update_layout(height=400, template="plotly_white",
                      title="Banks in red zone: High L/D AND Low Liquidity")
    st.plotly_chart(fig, use_container_width=True)

    # Interest Rate Risk
    st.subheader("Interest Rate Risk (Repricing Gap)")
    fig = px.histogram(
        filtered,
        x="repricing_gap_1yr_ratio",
        nbins=50,
        labels={"repricing_gap_1yr_ratio": "1-Year Repricing Gap / Total Assets"},
        marginal_box=True
    )
    fig.add_vline(x=0, line_dash="dash", line_color="gray")
    fig.add_vline(x=0.05, line_dash="dash", line_color="green",
                  annotation_text="Safe 5%", annotation_position="top right")
    fig.add_vline(x=-0.05, line_dash="dash", line_color="orange",
                  annotation_text="Watch 5%", annotation_position="top left")
    fig.update_layout(height=300, template="plotly_white")
    st.plotly_chart(fig, use_container_width=True)

# ─── Bank Detail View ──────────────────────────────────────────
st.divider()
st.subheader("Bank Detail - Trends")

bank_search = st.text_input("Search Bank", value="")
if bank_search:
    trends = load_trends(bank_search, quarters=8)
    if trends.empty:
        st.warning(f"No data found for '{bank_search}'")
    else:
        col_a, col_b = st.columns(2)

        with col_a:
            # Composite trend
            fig = px.line(
                trends,
                x="year_quarter",
                y="camels_composite",
                markers=True,
                labels={"camels_composite": "Composite Score", "year_quarter": "Quarter"}
            )
            fig.update_layout(height=300, template="plotly_white",
                              title="CAMELS Composite Trend")
            st.plotly_chart(fig, use_container_width=True)

        with col_b:
            # Key ratios trend
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=trends["year_quarter"],
                y=trends["tier1_risk_based_ratio"] * 100,
                mode="lines+markers",
                name="Tier 1 RBC (%)"
            ))
            fig.add_trace(go.Scatter(
                x=trends["year_quarter"],
                y=trends["npl_ratio"] * 100,
                mode="lines+markers",
                name="NPL Ratio (%)"
            ))
            fig.add_trace(go.Scatter(
                x=trends["year_quarter"],
                y=trends["roa"] * 100,
                mode="lines+markers",
                name="ROA (%)"
            ))
            fig.update_layout(
                height=300, template="plotly_white",
                title="Key Ratios Trend (%)",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
            )
            st.plotly_chart(fig, use_container_width=True)

        # Component scores table
        st.subheader("Component Scores by Quarter")
        st.dataframe(
            trends[["year_quarter", "camels_composite",
                     "camels_c_score", "camels_a_score", "camels_m_score",
                     "camels_e_score", "camels_l_score", "camels_s_score"]],
            use_container_width=True
        )

# ─── Footer ────────────────────────────────────────────────────
st.divider()
st.caption(f"Data as of: {df['year_quarter'].iloc[0] if 'year_quarter' in df.columns else 'N/A'} | "
           f"{len(df):,} banks loaded | CAMELS methodology: analytical approximation, not supervisory ratings")
