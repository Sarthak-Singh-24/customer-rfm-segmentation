# Customer Segmentation Using RFM

End-to-end retail customer analytics pipeline built with **Python**, **Oracle SQL**, and **Power BI**. Segments **4,334 online retail customers** across **391,153 completed purchase line items** (`18,402` distinct orders; `GBP 8,737,227.64` purchase revenue) from **541,909 raw transactions** (UCI Online Retail, `2010-12-01` to `2011-12-09`), with deterministic `NTILE(5)` scoring parity across Python, Oracle SQL, and SQLite and a formula-driven 20-customer manual audit.

https://github.com/user-attachments/assets/9319591c-54a9-470c-80a2-f185954fcc6b

---

## Business Problem & Objectives

A UK-based non-store online giftware retailer relies on a mix of repeat B2B/wholesale buyers and one-time seasonal shoppers across 37 markets. Treating all buyers identically leads to margin leakage on high-frequency accounts and missed reactivation of lapsed repeat buyers.

This project delivers:
1. A reproducible **star-schema data warehouse** (`DIM_CUSTOMER`, `DIM_PRODUCT`, `DIM_DATE`, `DIM_COUNTRY`, `DIM_RFM_SEGMENT`, `FACT_SALES_TRANSACTIONS`, `FACT_CUSTOMER_RFM`).
2. Strict pre-aggregation **bad-row and non-merchandise quarantine** (`NULL`/blank `CustomerID`, duplicates, `'C'` cancellations, `Quantity <= 0`, `UnitPrice <= 0`, and non-merchandise codes) paired with separate return-rate diagnostics.
3. Exact **`NTILE(5)` quintile scoring** anchored to `MAX(InvoiceDate) + 1 day` (`2011-12-10`) across Python (`pandas`/`numpy`), Oracle SQL, and SQLite (`NTILE(5) OVER (...)`) with tie-boundary diagnostics.
4. Slicer-ready **Power BI semantic model & DAX measures** alongside a standalone interactive HTML dashboard and Streamlit app resilient to empty segments.

---

## Architecture & Repository Layout

```text
customer-rfm-segmentation/
├── data/
│   ├── raw/                     # Raw dataset & cached CSV (via scripts/download_data.py)
│   ├── processed/star_schema/   # Normalized CSV exports for Power BI & SQL verification
│   └── quarantine/              # Quarantined records tagged by failure reason
├── docs/
│   ├── 01_problem_statement_and_kpis.md
│   ├── 02_star_schema_design.md
│   ├── 03_data_quality_report.md
│   ├── 04_insights_and_recommendations.md
│   ├── 05_manual_verification_20_customers.md
│   └── diagrams/                # Star-schema diagram (.png, .svg, .mmd)
├── notebooks/
│   ├── 01_eda_and_data_quality.ipynb
│   └── 02_rfm_segmentation_analysis.ipynb
├── powerbi/
│   ├── README.md                # Windows Power BI Desktop .pbix build instructions
│   ├── power_query_m.m          # Portable Power Query M ingestion (DataFolderPath)
│   ├── dax_measures.dax         # Zero-safe DAX KPIs & segment measures
│   ├── theme_retail_rfm.json    # Custom JSON report theme
│   └── dashboard_spec.md        # Slicers, hierarchies, and drill-through layout
├── dashboard/
│   ├── index.html               # Standalone interactive Plotly dashboard preview
│   └── app.py                   # Interactive Streamlit slicer & drill-down app
├── reports/
│   ├── figures/                 # Executive matplotlib visualizations
│   ├── demo/rfm_segmentation_demo.mp4
│   ├── manual_verification_20_customers.xlsx
│   ├── manual_verification_20_customers.csv
│   ├── rfm_segment_summary.csv
│   ├── sql_segment_summary.csv
│   └── pipeline_metrics.json
├── sql/
│   ├── oracle/                  # Oracle 19c+ DDL, SQL*Loader .ctl, ETL, NTILE scoring, views
│   └── sqlite_verify/           # Standalone SQLite verification & scoring script
├── src/rfm/                     # Modular Python package (cleaning, scoring, audit, visuals)
├── scripts/                     # CLI entrypoints
└── tests/                       # Pytest edge-case & parity test suite
```

---

## Star Schema & Dimensional Design

![Star Schema Diagram](docs/diagrams/star_schema.png)

- **Transaction Grain (`FACT_SALES_TRANSACTIONS`):** `391,153` cleaned completed purchase line items across `18,402` distinct orders (`3,660` SKUs, `37` countries, `305` dates).
- **RFM Snapshot Grain (`FACT_CUSTOMER_RFM`):** `4,334` customers evaluated at fixed snapshot date `2011-12-10` (`MAX(InvoiceDate) + 1 day`). Column `net_monetary` is retained for downstream schema compatibility and holds completed positive purchase revenue (`GBP 8,737,227.64`).
- **Multi-Country Resolution (`DIM_CUSTOMER`):** **8 customers** transacted across two countries; `DIM_CUSTOMER` resolves a deterministic primary market to preserve strict `1:N` cardinality while transaction-level geography remains on `FACT_SALES_TRANSACTIONS`.
- **Empty-Segment Safety (`DIM_RFM_SEGMENT`):** Analytical SQL views (`LEFT OUTER JOIN`) and DAX measures (`COALESCE(..., 0)`) preserve zero-count segments when filtering smaller countries or synthetic cohorts.

Full design notes: [`docs/02_star_schema_design.md`](docs/02_star_schema_design.md).

---

## Data Quality & Key Edge Cases

Sequential non-overlapping cleaning funnel (`541,909` -> `391,153` rows, `72.18%` retention):

| Stage | Records Removed | Remaining | Notes |
| :--- | ---: | ---: | :--- |
| Missing / Blank `CustomerID` | 135,080 | 406,829 | Guest / unattributed lines quarantined |
| Exact Duplicates | 5,225 | 401,604 | Deduplicated identically in Python & Oracle `ROW_NUMBER()` |
| Cancelled (`C%`) / `Quantity <= 0` | 8,872 | 392,732 | Quarantined prior to R, F, M calculation (`-GBP 608,689.47`) |
| `UnitPrice <= 0` | 40 | 392,692 | Free/zero-price lines |
| Non-Merchandise Codes | 1,539 | **391,153** | `POST`, `DOT`, `M`, `C2`, `D`, `S`, `BANK CHARGES`, `AMAZONFEE`, `CRUK`, `B` |

**Verified Edge Cases:**
- **Single-Order Buyers:** `1,505` customers (`34.73%`) placed 1 order. Because `1,505` exceeds one quintile (`867`), `NTILE(5)` splits `F = 1` across `f_score = 1` and `f_score = 2`. Segment rules require `F >= 3` and `M >= 3` for `Champions`, `Loyal Customers`, and `At Risk`, keeping 100% of single-order buyers out of high-loyalty tiers.
- **Quarantined Cancellations & Gross-Purchase Edge Cases:** Cancelled `'C'` invoices (`8,872` lines across `3,654` invoices) are excluded before RFM aggregation and analyzed separately for return exposure (`reports/figures/05_international_markets_and_returns.png`). Completed positive purchases include high-gross reversed orders such as `CustomerID 12346` (`GBP 77,183.60` purchase, `R=326d, F=1, M=5 -> Hibernating`) and `CustomerID 16446` (`GBP 168,472.50` across 2 orders -> `Loyal Customers`).
- **Empty Segments:** **31 of 37 countries** contain 1 to 5 empty segments (e.g., `Iceland`, `Finland`, `Lebanon`), all returning explicit `0` totals in SQL views and Power BI DAX.

Full audit: [`docs/03_data_quality_report.md`](docs/03_data_quality_report.md).

---

## Segment Results & Insights

![Segment Size and Revenue](reports/figures/02_segment_size_and_revenue.png)

| Segment | Customers | Share % | Total Orders | Purchase Revenue (GBP) | Rev % | Avg Recency (d) | Avg Orders |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Champions** | 941 | 21.71% | 10,469 | 5,648,287.04 | 64.65% | 13.01 | 11.13 |
| **Loyal Customers** | 773 | 17.84% | 3,197 | 1,398,858.31 | 16.01% | 35.74 | 4.14 |
| **Potential Loyalists** | 423 | 9.76% | 623 | 168,246.71 | 1.93% | 17.79 | 1.47 |
| **At Risk** | 464 | 10.71% | 1,749 | 746,729.18 | 8.55% | 140.50 | 3.77 |
| **Needs Attention** | 463 | 10.68% | 712 | 200,574.60 | 2.30% | 49.78 | 1.54 |
| **Hibernating** | 1,270 | 29.30% | 1,652 | 574,531.80 | 6.58% | 211.35 | 1.30 |

- **Pareto Concentration:** Top **10%** (`433` customers) generate **61.37%** of completed purchase revenue; top **20%** (`866` customers) generate **74.58%**.
- **Win-Back Opportunity:** `At Risk` accounts (`464` buyers averaging `3.77` orders) represent **GBP 746,729.18** in historical spend.
- **International Wholesale:** Non-UK B2B concentration is led by **Netherlands** (`9` accounts, `GBP 283,889.34`) and **EIRE** (`3` accounts, `GBP 257,013.12`).

![Monthly Revenue Trend](reports/figures/04_monthly_revenue_by_segment.png)

Full insights and CRM recommendations: [`docs/04_insights_and_recommendations.md`](docs/04_insights_and_recommendations.md).

---

## Verification & Manual Audit

- **20-Customer Hand Verification:** [`reports/manual_verification_20_customers.xlsx`](reports/manual_verification_20_customers.xlsx) recomputes Recency, Frequency, and Purchase Revenue directly from raw lines using Excel `MAXIFS`/`SUMIFS` formulas across 20 edge-case customers (**20 / 20 exact match**). Summary table: [`docs/05_manual_verification_20_customers.md`](docs/05_manual_verification_20_customers.md).
- **Python vs. SQL `NTILE(5)` Parity:** `0` mismatches across all `4,334` customers, `18,402` orders, and `GBP 8,737,227.64` (`max_net_monetary_diff = 0.00`); `rfm_segment_summary.csv` and `sql_segment_summary.csv` are byte-identical.
- **Automated Test Suite:** `pytest -v` passes `3/3` tests covering single-order buyers, bad-row/cancellation exclusions, `NTILE(5)` ties, empty segments, and full-dataset acceptance criteria.

---

## Power BI, Interactive Dashboard & Demo Walkthrough

- **Oracle SQL Scripts:** [`sql/oracle/`](sql/oracle/) contains Oracle 19c+ DDL (`01_ddl_star_schema.sql`), SQL*Loader control file (`02_load_online_retail.ctl`), `MERGE` ETL (`02_etl_load_star_schema.sql`), `NTILE(5)` scoring (`03_rfm_ntile_scoring.sql`), analytical views (`04_analytical_views.sql`), and verification queries (`05_verification_queries.sql`).
- **Power BI Assets:** [`powerbi/`](powerbi/) contains portable Power Query M ingestion (`DataFolderPath`), `DISTINCTCOUNT`-verified DAX measures, custom theme JSON, and slicer/drill-down specs for assembling `customer_rfm_dashboard.pbix` in Power BI Desktop on Windows.
- **Interactive Browser Previews:** Open [`dashboard/index.html`](dashboard/index.html) directly in a browser or launch `streamlit run dashboard/app.py`.
- **Walkthrough Video:** [`reports/demo/rfm_segmentation_demo.mp4`](reports/demo/rfm_segmentation_demo.mp4) provides a 1920x1080 walkthrough of the star schema, data quality funnel, audit results, and segment findings.

---

## Reproducing Locally

```bash
pip install -r requirements.txt
python3 scripts/download_data.py
python3 scripts/run_pipeline.py
python3 scripts/build_visuals_and_demo.py
pytest -v
sqlite3 -header -column data/processed/rfm_verify.sqlite < sql/sqlite_verify/verify_rfm_sqlite.sql
```
