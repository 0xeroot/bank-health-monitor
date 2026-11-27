# Architecture Documentation

System design, data flow, and scaling considerations for the Bank Health Monitor.

---

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        BANK HEALTH MONITOR PIPELINE                         │
└─────────────────────────────────────────────────────────────────────────────┘

┌──────────────┐     ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│   SOURCE     │────▶│   STAGING    │────▶│    CORE      │────▶│     MART     │
│   (FFIEC)    │     │  (DuckDB)    │     │  (DuckDB)    │     │  (DuckDB)    │
└──────────────┘     └──────────────┘     └──────────────┘     └──────────────┘
      │                    │                    │                    │
      ▼                    ▼                    ▼                    ▼
  Quarterly ZIPs     Raw tables per      Star schema:        CAMELS ratios,
  (200+ MB each)     schedule (RC, RI,   dim_bank,           peer pctls,
                       RCR, RCC, RCE,    dim_date,           alerts
                       RCO)              dim_regulator,
                                        dim_peer_group,
                                        fact_bank_quarterly
```

---

## Layer Details

### 1. Source Layer (External)

**FFIEC Central Data Repository (CDR)**
- URL: `https://cdr.ffiec.gov/public/PWS/DownloadBulkData.aspx`
- Frequency: Quarterly (~45 days after quarter-end)
- Formats: ZIP containing CSV/TXT per schedule
- Schedules: RC, RI, RCR, RCC (1&2), RCE, RCO, RCF, RCG, RCH, RCI, RCK, RCL, RCM, RCN, RCO, RCP, RCQ, RCR, RCS, RCT, RCV, RCW, RCX, RCY, RCZ
- We use: RC, RI, RCR, RCC, RCE, RCO + Institution Structure

**Data Characteristics:**
- ~4,500 banks per quarter
- ~200 fields per schedule
- 20+ years history available
- All amounts in thousands ($000s)
- Date format: YYYYMMDD

### 2. Staging Layer (`data/processed/staging.duckdb`)

**Purpose:** Immutable raw landing zone — exact FFIEC schema preserved.

**Tables:**
| Table | Schedule | Rows/Quarter | Key |
|-------|----------|--------------|-----|
| stg_rc_balance_sheet | RC | ~4,500 | (rssd_id, report_date) |
| stg_ri_income | RI | ~4,500 | (rssd_id, report_date) |
| stg_rc_capital | RCR | ~4,500 | (rssd_id, report_date) |
| stg_rc_loans | RCC | ~4,500 | (rssd_id, report_date) |
| stg_rc_deposits | RCE | ~4,500 | (rssd_id, report_date) |
| stg_rc_other | RCO | ~4,500 | (rssd_id, report_date) |
| stg_dim_bank | Structure | ~4,500 (slowly changing) | (rssd_id) |
| stg_load_batches | Meta | 1 per run | (batch_id) |

**Design Principles:**
- No transformations — exact column names from FFIEC (RCON/RIAD codes)
- All numeric as BIGINT (thousands of dollars)
- Dates as DATE
- Metadata columns: source_file, load_timestamp, load_batch_id
- Primary keys enforced
- Append-only (new quarters add partitions)

### 3. Core Layer (`data/processed/core.duckdb`)

**Purpose:** Clean, conformed, business-ready dimensional model.

**Dimensions:**
| Dimension | Surrogate Key | Natural Key | SCD Type |
|-----------|---------------|-------------|----------|
| dim_bank | bank_key | rssd_id | Type 2 (history) |
| dim_date | date_key | YYYYMMDD | Static |
| dim_regulator | regulator_key | code (1/2/3) | Static |
| dim_peer_group | peer_group_key | code | Static |

**Facts:**
| Fact Table | Grain | Key Metrics |
|------------|-------|-------------|
| fact_bank_quarterly | (bank_key, date_key) | All balance sheet, income, capital, loan composition, liquidity, IRR |

**ETL Logic (`sql/02_core/02_staging_to_core.sql`):**
1. **dim_bank**: Upsert from stg_dim_bank with SCD Type 2 (track name/regulator changes)
2. **dim_date**: Pre-populated 2010-present, quarter-end flags
3. **fact_bank_quarterly**: Join all staging schedules on (rssd_id, report_date)
   - Left joins (some schedules not filed by all banks)
   - Derive quarterly from YTD using window functions
   - Peer group assignment by latest total_assets

### 4. Mart Layer (same `core.duckdb`)

**Purpose:** Pre-computed analytics for BI consumption.

**Tables:**
| Table | Grain | Purpose |
|-------|-------|---------|
| fact_camels_ratios | (bank_key, date_key) | All CAMELS ratios, component scores, composite, peer percentiles |

**Views:**
| View | Purpose |
|------|---------|
| v_latest_quarter | Single-row-per-bank snapshot for dashboard landing page |
| v_peer_benchmarks | Peer group median/P25/P75 for benchmarking panels |

---

## Data Flow Details

### Quarterly Incremental Load

```
1. DOWNLOAD (python/download.py)
   ├─ Determines missing quarters from manifest
   ├─ Downloads ZIP with resume/checksum
   ├─ Extracts to data/raw/YYYYQQ/
   └─ Updates manifest

2. LOAD STAGING (python/load_staging.py)
   ├─ Reads CSVs from extracted quarter dir
   ├─ Maps FFIEC codes → staging columns
   ├─ Type coercion + null handling
   ├─ Upserts into staging tables (batch_id tracked)
   └─ Records load batch metadata

3. VALIDATE (python/validate.py)
   ├─ Referential integrity (FK checks)
   ├─ Completeness (null rates, schedule coverage)
   ├─ Reasonableness (bounds, QoQ changes)
   └─ Outputs JSON report

4. BUILD CORE (SQL)
   ├─ dim_date: refresh if needed
   ├─ dim_bank: SCD2 merge from staging
   ├─ fact_bank_quarterly: join all schedules → core
   └─ fact_camels_ratios: compute all ratios + scores

5. BI REFRESH
   ├─ Power BI: scheduled refresh on core.duckdb
   └─ Tableau: live connection or extract refresh
```

### Batch ID Traceability

Every row carries `load_batch_id` linking to `stg_load_batches`:
```sql
SELECT * FROM stg_load_batches WHERE batch_id = 'load_2024Q2_20240815_143022';
-- Shows: quarter, started_at, completed_at, status, files, rows, errors
```

---

## Technology Choices

| Layer | Technology | Rationale |
|-------|------------|-----------|
| Orchestration | GitHub Actions | Native CI/CD, scheduled workflows, free for public |
| Download | Python (requests, zipfile) | Simple, resumable, no heavy deps |
| Staging DB | DuckDB | Embedded, columnar, SQL interface, zero-config, fast analytics |
| Core DB | DuckDB | Same engine, seamless staging→core SQL |
| Transform | SQL (DuckDB dialect) | Declarative, version-controlled, testable, BI-friendly |
| Validation | Python (DuckDB + pandas) | Programmable rules, Great Expectations pattern |
| BI | Power BI / Tableau | Industry standard, DuckDB ODBC/JDBC support |
| Testing | pytest + DuckDB | Fast, in-process, no external DB needed |

---

## Scaling Considerations

### Current Scale (Comfortable)
- 4,500 banks × 80 quarters × 6 schedules ≈ 2M fact rows
- DuckDB handles 10M+ rows easily on laptop
- Full rebuild: ~5 minutes

### Growth Path

| Scale | Approach |
|-------|----------|
| 10M rows (more history/schedules) | DuckDB still fine; partition by year |
| 100M rows | DuckDB + Parquet files on S3; use `read_parquet` |
| Multi-user / API | Materialize core/views to PostgreSQL; add Hasura/PostgREST |
| Real-time needs | Add Kafka → Flink → DuckDB/ClickHouse |

### Performance Tuning (DuckDB)
```sql
-- Indexes on fact tables
CREATE INDEX idx_fact_bank_date ON fact_bank_quarterly(date_key);
CREATE INDEX idx_fact_bank_peer ON fact_bank_quarterly(peer_group_key);

-- Partition by year (DuckDB 1.1+)
-- ALTER TABLE fact_bank_quarterly PARTITION BY YEAR(date_key);

-- Presort for compression
-- COPY fact_bank_quarterly TO 'data.parquet' (PARTITION_BY date_key);
```

---

## Security & Compliance

- **No PII** — All data is public regulatory filings
- **No credentials** — FFIEC CDR is public, no API key needed
- **Data integrity** — SHA256 checksums on downloads, PK/FK in DB
- **Audit trail** — `load_batch_id` on every row, `stg_load_batches` log
- **Reproducibility** — All transforms in version-controlled SQL

---

## Disaster Recovery

| Scenario | Recovery |
|----------|----------|
| Corrupted staging DB | Re-run `load_staging.py` from raw CSVs (idempotent) |
| Corrupted core DB | Re-run core SQL from staging (idempotent) |
| Missing quarter raw data | Re-run `download.py --quarter YYYYQQ --force` |
| Schema drift (FFIEC changes) | Add columns to staging; update load_staging mapping; backfill |

---

## Monitoring & Alerting

**GitHub Actions provides:**
- Workflow run history (success/failure)
- Artifact retention (validation reports, core DB)
- Scheduled run logs

**Custom alerts (in dashboard):**
- CAMELS composite ≥ 4 for any bank
- NPL ratio > 7% (5 threshold)
- Tier 1 RBC < 6% (critical)
- Quarter-over-quarter asset change > 200%

---

## Future Enhancements

1. **Schedule Coverage Expansion**
   - RCF (Fiduciary) → Trust revenue analysis
   - RCG (Geographic) → State/Metro concentration
   - RCH (Holding Company) → Consolidated view

2. **Advanced Analytics**
   - Stress testing (CCAR/DFAST scenarios)
   - Peer-adjusted early warning scores
   - Merger/M&A impact simulation

3. **Data Products**
   - API for fintech partner monitoring
   - Automated PDF reports per bank
   - Data exports for credit models

4. **Platform**
   - Multi-tenant (separate workspaces per analyst)
   - Annotation layer (analyst notes on banks)
   - Integration with Bloomberg/S&P data