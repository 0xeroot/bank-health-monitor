# Bank Health Monitor

**Production-grade CAMELS dashboard for 4,000+ US banks from FFIEC Call Reports.**

[![CI](https://github.com/0xeroot/bank-health-monitor/actions/workflows/ci.yml/badge.svg)](https://github.com/0xeroot/bank-health-monitor/actions/workflows/ci.yml)
[![Quarterly Update](https://github.com/0xeroot/bank-health-monitor/actions/workflows/quarterly-update.yml/badge.svg)](https://github.com/0xeroot/bank-health-monitor/actions/workflows/quarterly-update.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 🎯 What This Does

Downloads quarterly **FFIEC 031/041 Call Reports** (official regulatory filings for all US banks), computes **CAMELS ratios** — the same supervisory framework used by FDIC/OCC/Fed examiners — and serves them via a **Power BI / Tableau dashboard** with peer benchmarks, trend analysis, and alerting.

**Built for:** Credit risk analysts, fintech BaaS partnerships, bank M&A screening, regulatory compliance teams.

---

## 📊 Dashboard Preview

| View | Description |
|------|-------------|
| **Executive Summary** | Top-line health: composite CAMELS, asset trends, peer ranking |
| **Capital Adequacy** | Tier 1 / Total RBC ratios, leverage, CET1 trends vs. peer |
| **Asset Quality** | NPL ratio, charge-offs, reserve coverage, CRE concentration |
| **Earnings** | ROA, ROE, NIM, efficiency ratio, quarterly P&L bridges |
| **Liquidity** | Loan/deposit, liquid assets, wholesale funding, brokered deposits |
| **Sensitivity** | Repricing gap, IRR score, rate shock scenarios |
| **Peer Benchmarks** | Percentile rankings within asset-size peer groups |
| **Watchlist** | Custom bank list with threshold alerts |

> **Dashboard Screenshots**: After first run (`streamlit run dashboard/app.py`), capture screenshots and save to `docs/screenshots/`. See [dashboard/README.md](dashboard/README.md#screenshots) for the full list.

---

## 📸 Screenshots (add after first run)

| Tab | Preview |
|-----|---------|
| Executive Summary | ![Executive](docs/screenshots/executive.png) |
| Capital Adequacy | ![Capital](docs/screenshots/capital.png) |
| Asset Quality | ![Asset Quality](docs/screenshots/asset-quality.png) |
| Earnings & Efficiency | ![Earnings](docs/screenshots/earnings.png) |
| Liquidity & Risk | ![Liquidity](docs/screenshots/liquidity.png) |
| Bank Detail | ![Bank Detail](docs/screenshots/bank-detail.png) |

*Run `python python/generate_sample_data.py && streamlit run dashboard/app.py` to generate the dashboard, then add screenshots to `docs/screenshots/`.*

## 🏗 Architecture

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│  Download   │───▶│  Staging    │───▶│  Core       │───▶│  BI Layer   │
│  (Python)   │    │  (DuckDB)   │    │  (Star      │    │  (Power BI  │
│  Quarterly  │    │  Raw FFIEC  │    │  Schema)    │    │  / Power BI │
└─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘
       │                  │                  │                  │
  - requests/         - schema           - fact_bank_      - CAMELS
    zipfile           validation         quarterly         trend lines
  - checksum          - dedup            - dim_bank        - Peer
  - resume on         - type coercion    - dim_regulator   benchmarks
    failure                                 - dim_date        - Alert
                                                           thresholds
```

**Data Flow:**
1. **Download** → `python/download.py` pulls quarterly ZIPs from FFIEC CDR (resumable, checksummed)
2. **Staging** → Raw CSVs loaded to DuckDB with exact FFIEC schema (`sql/01_staging/`)
3. **Core** → Cleaned star schema with conformed dimensions (`sql/02_core/`)
4. **Marts** → CAMELS ratios + peer percentiles (`sql/03_marts/camels_ratios.sql`)
5. **BI** → Streamlit dashboard (`dashboard/app.py`) or Power BI `.pbix` connects to `core.duckdb`

---

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- DuckDB (embedded, no server needed)

### Install
```bash
git clone https://github.com/0xeroot/bank-health-monitor.git
cd bank-health-monitor
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### Option A: Sample Data (Instant, No Download)
Generates 100 synthetic banks × 8 quarters with realistic FFIEC-shaped data.
```bash
# 1. Generate sample data & build core.duckdb
python python/generate_sample_data.py

# 2. Launch Streamlit dashboard
streamlit run dashboard/app.py
# Opens at http://localhost:8501
```

### Option B: Full FFIEC Pipeline (Production)
Downloads ~200 MB/quarter from FFIEC CDR.
```bash
# 1. Download & extract (specify quarter range)
python python/download.py --start-year 2022 --start-quarter 1 --extract

# 2. Load staging (run SQL in DuckDB CLI or use python/load_staging.py)
duckdb data/processed/staging.duckdb < sql/01_staging/01_create_staging_tables.sql
# ... load CSVs into staging tables ...

# 3. Validate
python python/validate.py --db data/processed/staging.duckdb

# 4. Build core + CAMELS
duckdb data/processed/core.duckdb < sql/02_core/01_create_core_schema.sql
duckdb data/processed/core.duckdb < sql/02_core/02_staging_to_core.sql
duckdb data/processed/core.duckdb < sql/03_marts/camels_ratios.sql

# 5. Open dashboard
# Streamlit: streamlit run dashboard/app.py
# Power BI: File → Open → dashboard/bank_health.pbix
# Tableau: Open dashboard/bank_health.twbx
```

### Incremental Quarterly Update
```bash
# Runs automatically via GitHub Actions 45 days after quarter-end
# Or manually:
python python/download.py --quarter 2024Q2 --extract
# ... then re-run steps 2-4 above ...
```

---

## 📁 Project Structure

```
bank-health-monitor/
├── .github/workflows/          # CI/CD
│   ├── ci.yml                  # Lint, test, validate on PR
│   └── quarterly-update.yml    # Scheduled: download → build → deploy
├── data/
│   ├── raw/                    # .gitignore'd - downloaded ZIPs + extracted CSVs
│   └── processed/              # DuckDB files (staging.duckdb, core.duckdb)
├── sql/
│   ├── 01_staging/             # Raw FFIEC schema (exact field mapping)
│   ├── 02_core/                # Star schema + staging→core ETL
│   └── 03_marts/               # CAMELS calculations + peer benchmarks
├── python/
│   ├── download.py             # Resumable FFIEC downloader
│   ├── validate.py             # Great Expectations-style validation
│   └── load_staging.py         # CSV → DuckDB loader (TODO)
├── dashboard/                  # Power BI .pbix / Tableau .twbx
├── docs/
│   ├── data_dictionary.md      # Every field documented with RCON/RIAD codes
│   ├── camels_methodology.md   # Calculation logic + regulatory citations
│   └── architecture.md
├── tests/
│   ├── test_data_quality.py    # Row counts, null rates, referential integrity
│   └── test_camels_calc.py     # Known values from Fed supervisory highlights
├── requirements.txt
├── pyproject.toml
└── README.md
```

---

## 📈 CAMELS Methodology

| Component | Ratios Computed | Scoring (1=Best) |
|-----------|-----------------|------------------|
| **C**apital | Tier 1 RBC, Total RBC, Leverage, CET1 | ≥12% / ≥10% / ≥8% / ≥6% / <6% |
| **A**sset Quality | NPL Ratio, NCO Ratio, Reserve Coverage, CRE Conc. | ≤1% / ≤2% / ≤4% / ≤7% / >7% |
| **M**anagement | Efficiency Ratio, Expense Ratio | ≤50% / ≤60% / ≤70% / ≤85% / >85% |
| **E**arnings | ROA, ROE, NIM, Return on RWA | ≥1.5% / ≥1.0% / ≥0.5% / ≥0% / <0% |
| **L**iquidity | Loan/Deposit, Liquid Assets, Wholesale Funding | Conservative / Adequate / Stretched / High / Critical |
| **S**ensitivity | Repricing Gap (1yr), IRR Score | <5% / 5-10% / 10-20% / 20-35% / >35% |

**Composite** = Average of 6 component scores, rounded.

> **Sources:** FDIC CAMELS Rating System, FFIEC 031/041 Instructions, OCC Comptroller's Handbook "Bank Rating System", Federal Reserve SR 13-1.

---

## 🔧 Configuration

Environment variables (`.env`):
```bash
FFIEC_BASE_URL=https://cdr.ffiec.gov/public/PWS/DownloadBulkData.aspx
DATA_DIR=./data
DUCKDB_STAGING=./data/processed/staging.duckdb
DUCKDB_CORE=./data/processed/core.duckdb
LOG_LEVEL=INFO
```

---

## 🧪 Testing

```bash
# Unit tests
pytest tests/ -v

# Data quality checks (run after pipeline)
python python/validate.py --db data/processed/staging.duckdb --metrics

# CAMELS calculation verification
pytest tests/test_camels_calc.py -v
```

---

## 📅 Automation

| Workflow | Trigger | Action |
|----------|---------|--------|
| `ci.yml` | PR / Push | Lint (ruff), type-check (mypy), test, validate |
| `quarterly-update.yml` | Schedule (45 days post-quarter) | Download → Build → Validate → Release assets |

**Quarterly Schedule:**
- Q1 (Mar 31) → Runs ~May 15
- Q2 (Jun 30) → Runs ~Aug 15
- Q3 (Sep 30) → Runs ~Nov 15
- Q4 (Dec 31) → Runs ~Feb 15

---

## 📚 Documentation

- [Data Dictionary](docs/data_dictionary.md) — Every field with FFIEC code, description, type
- [CAMELS Methodology](docs/camels_methodology.md) — Formulas, thresholds, regulatory basis
- [Architecture](docs/architecture.md) — Pipeline design, schema diagrams, scaling notes

---

## ⚠️ Limitations & Disclaimers

- **Not supervisory guidance** — This is an analytical tool. Official CAMELS ratings are confidential.
- **Data lag** — Call reports available ~45 days after quarter-end.
- **Scope** — Covers FFIEC 031 (large) and 041 (small) filers. Excludes credit unions, thrifts (separate forms).
- **Estimations** — Some ratios use proxies (e.g., CET1 ≈ Tier 1 for community banks).
- **No PII** — All data is public regulatory filings.

---

## 🤝 Contributing

1. Fork → Branch → PR
2. Run `pre-commit install` (ruff, black, mypy)
3. Add tests for new ratios or schedules
4. Update `docs/data_dictionary.md` for new fields

---

## 📄 License

MIT License — see [LICENSE](LICENSE).

---

## 👤 Author

**0xeroot** — Data Analyst / Credit Risk Analytics
- GitHub: [@0xeroot](https://github.com/0xeroot)
- LinkedIn: 0xeroot
- Portfolio: https://0xeroot.github.io

*Built to demonstrate production-grade risk analytics engineering.*
