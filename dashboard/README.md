# Bank Health Monitor Dashboard

Interactive CAMELS dashboard for US banks built with Streamlit and Plotly.

## Quick Start

```bash
# From repo root
pip install -r requirements.txt

# Generate sample data (creates core.duckdb)
python python/generate_sample_data.py

# Launch dashboard
streamlit run dashboard/app.py
```

The dashboard opens at `http://localhost:8501`.

## Features

| Tab | Description |
|-----|-------------|
| **Executive Summary** | Composite CAMELS distribution, top 20 banks, watchlist (composite ≥ 4) |
| **Capital Adequacy** | Tier 1 RBC histogram, Tier 1 vs Total Capital scatter, peer benchmarks |
| **Asset Quality** | NPL ratio distribution, NPL vs reserve coverage, CRE concentration, peer NPL benchmarks |
| **Earnings & Efficiency** | ROA & efficiency ratio distributions, ROA vs efficiency scatter, peer earnings benchmarks |
| **Liquidity & Risk** | Loan/Deposit ratio, liquid assets ratio, L/D vs liquidity scatter, interest rate risk (repricing gap) |
| **Bank Detail** | Search any bank by name for 8-quarter trends on composite, key ratios, and component scores |

## Data Source

- Core data: `data/processed/core.duckdb` (star schema with `fact_camels_ratios`, `fact_bank_quarterly`, `dim_bank`, `dim_peer_group`, `dim_date`)
- Sample data generator: `python/generate_sample_data.py` (100 banks × 8 quarters)
- Production pipeline: Quarterly FFIEC Call Reports → Staging → Core → CAMELS marts

## Peer Groups (FFIEC asset sizes in $000s)

| Code | Name | Asset Range |
|------|------|-------------|
| 1 | Community Banks | <$1B |
| 2 | Regional Banks | $1B–$10B |
| 3 | Large Regional | $10B–$50B |
| 4 | Super Regional | $50B–$250B |
| 5 | Money Center | >$250B |

## CAMELS Methodology

**Analytical approximation** — not official supervisory ratings. Components scored 1–5 (1=strongest):

- **C** Capital: Tier 1 RBC ≥12% → 1; <6% → 5
- **A** Asset Quality: NPL ≤1% → 1; >7% → 5
- **M** Management: Efficiency ≤50% → 1; >85% → 5
- **E** Earnings: ROA ≥1.5% → 1; <0% → 5
- **L** Liquidity: L/D ≤70% & liquid ≥20% → 1; L/D >120% & liquid <5% → 5
- **S** Sensitivity: Repricing gap/TA <5% → 1; ≥35% → 5

Composite = average of 6 component scores, rounded.

## Screenshots

After running `streamlit run dashboard/app.py`, you'll see these tabs:

### Executive Summary
- Composite CAMELS distribution (histogram 1–5)
- Top 20 banks by assets with color-coded composite scores
- Watchlist: banks with composite ≥ 4

### Capital Adequacy
- Tier 1 Risk-Based Capital histogram
- Tier 1 vs Total Capital scatter (peer-colored)
- Peer benchmark table (median Tier 1, Total Capital, Leverage)

### Asset Quality
- NPL Ratio distribution
- NPL vs Reserve Coverage scatter
- CRE Concentration vs NPL scatter
- Peer NPL benchmarks

### Earnings & Efficiency
- ROA & Efficiency Ratio distributions
- ROA vs Efficiency scatter
- Peer earnings benchmarks (median ROA, ROE, Efficiency)

### Liquidity & Risk
- Loan/Deposit ratio distribution
- Liquid Assets ratio distribution
- L/D vs Liquidity scatter
- Interest Rate Risk (repricing gap / total assets)

### Bank Detail
- Search any bank by name
- 8-quarter trend charts: Composite, Tier 1, NPL, ROA, Efficiency, L/D
- Component score breakdown

**To add real screenshots:** Run the dashboard, press `PrtSc` or use a tool like ShareX, save as `docs/screenshots/executive.png`, `docs/screenshots/capital.png`, etc., then update the markdown below.

```markdown
<!-- Replace these placeholder lines with actual images -->
![Executive Summary](docs/screenshots/executive.png)
![Capital Adequacy](docs/screenshots/capital.png)
![Asset Quality](docs/screenshots/asset-quality.png)
![Earnings & Efficiency](docs/screenshots/earnings.png)
![Liquidity & Risk](docs/screenshots/liquidity.png)
![Bank Detail](docs/screenshots/bank-detail.png)
```

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `core.duckdb not found` | Run `python python/generate_sample_data.py` first |
| `ModuleNotFoundError: streamlit` | `pip install -r requirements.txt` |
| Empty charts / no data | Verify `core.duckdb` exists and has tables |