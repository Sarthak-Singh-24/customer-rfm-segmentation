# Power BI Report Layout, Relationships, Slicers, and Drill-Down Specification

## 1. Two-Fact-Table Star Schema & Filter Propagation

All relationships are strictly **1-to-Many (`1:*`)** with **Single-direction cross-filtering** (no bidirectional cross-filtering, no `1:1` joins, and no circular filter paths):

| From (1 Side) | To (Many `*` Side) | Active | Cross-Filter | Purpose |
| :--- | :--- | :---: | :--- | :--- |
| `DIM_COUNTRY[country_sk]` | `DIM_CUSTOMER[primary_country_sk]` | Yes | Single | Geographic slicers filter `DIM_CUSTOMER`, which flows cleanly to both fact tables |
| `DIM_CUSTOMER[customer_sk]` | `FACT_SALES_TRANSACTIONS[customer_sk]` | Yes | Single | Links customer attributes to invoice line items |
| `DIM_CUSTOMER[customer_sk]` | `FACT_CUSTOMER_RFM[customer_sk]` | Yes | Single | Links customer attributes to RFM snapshot scores |
| `DIM_RFM_SEGMENT[segment_code]` | `FACT_CUSTOMER_RFM[segment_code]` | Yes | Single | Segments slice RFM cohort KPIs; `TREATAS` measures bridge segments into transactional trends |
| `DIM_DATE[date_sk]` | `FACT_SALES_TRANSACTIONS[date_sk]` | Yes | Single | Filters transactional sales visuals only |
| `DIM_PRODUCT[product_sk]` | `FACT_SALES_TRANSACTIONS[product_sk]` | Yes | Single | Filters transactional sales visuals only |
| `DIM_COUNTRY[country_sk]` | `FACT_SALES_TRANSACTIONS[country_sk]` | No | Single | Inactive shipping-country override (`USERELATIONSHIP`) to avoid circular path through `DIM_CUSTOMER` |

> **Important Behavioral Contract:** `DIM_DATE` and `DIM_PRODUCT` slicers filter **transactional sales measures** (`Total Purchase Revenue`, `Completed Orders`, `Avg Order Value`) on `FACT_SALES_TRANSACTIONS`. Static snapshot RFM scores (`r_score`, `f_score`, `m_score`, `segment_code`) in `FACT_CUSTOMER_RFM` are anchored to snapshot date `2011-12-10` and are not dynamically recomputed by Date or Product filters.
>
> **Scope Note on Returns:** Cancelled `'C'` invoices are quarantined prior to loading the star schema (zeroed-out refund KPIs are intentionally omitted from the main RFM canvas; pre-filter cancellation return rates by segment, e.g., `16.75%` for `Loyal Customers`, are tracked in `reports/figures/05_international_markets_and_returns.png`).

---

## 2. Visual Sort Order & Number Formatting

- **Segment Sort Order:** In Model/Data view, select `DIM_RFM_SEGMENT[segment_name]` -> **Column tools -> Sort by column -> `DIM_RFM_SEGMENT[segment_priority]`**. This enforces strategic order (`Champions` -> `Loyal Customers` -> `Potential Loyalists` -> `At Risk` -> `Needs Attention` -> `Hibernating`) across every slicer, chart, and matrix rather than A-Z sorting.
- **Formatting Standards:**
  - Currency measures (`Total Purchase Revenue`, `RFM Total Revenue`, `Avg Order Value`, `Avg Customer Spend`): **`£#,##0.00`** (use **`£#,##0`** on top KPI cards).
  - Percentage measures (`Segment Customer Share %`, `Segment Revenue Share %`, `Single-Order Share %`): **`0.0%`**.
  - Integer counts (`RFM Customer Count`, `Completed Orders`, `Single-Order Customers`): **`#,##0`**.

---

## 3. Report Pages

### Page 1 — Executive Segment Overview
- **Top KPI Cards (6) — Unfiltered Baseline:**
  1. `RFM Customer Count` (`4,334`)
  2. `RFM Total Revenue` (`£8,737,228`)
  3. `Completed Orders` (`18,402`)
  4. `Avg Order Value` (`£474.80`)
  5. `Avg Recency Days` (`93.2`)
  6. `Single-Order Share %` (`34.7%`)
- **Global Slicer Panel (Top / Left):**
  - `DIM_COUNTRY[region_group]` -> `DIM_COUNTRY[country_name]` (Hierarchical dropdown slicer)
  - `DIM_RFM_SEGMENT[segment_name]` (Multi-select list slicer sorted by `segment_priority`; enable *Show items with no data*)
  - `FACT_CUSTOMER_RFM[is_single_order]` (Single-Order vs Repeat toggle)
  - `DIM_DATE[year_num]` -> `quarter_num` -> `month_name` (Filters transactional visuals only)
- **Primary Visuals:**
  - **Clustered Bar Chart:** `DIM_RFM_SEGMENT[segment_name]` (sorted by `segment_priority`) vs `RFM Customer Count` and `RFM Total Revenue` (*Show items with no data* enabled so filtered empty segments display `0`).
  - **Treemap:** `DIM_RFM_SEGMENT[segment_name]` sized by `RFM Total Revenue`, color-coded via `Segment Hex Color`.
  - **Stacked Column Chart (Transactional):** `DIM_DATE[year_month]` axis with `[Segment Transactional Revenue]` (`TREATAS`-bridged) and legend `DIM_RFM_SEGMENT[segment_name]`.

### Page 2 — RFM Matrix & Drill-Down Analysis
- **Drill-Down Hierarchy 1 (Geographic -> Customer):**
  - Axis hierarchy: `DIM_COUNTRY[region_group]` -> `DIM_COUNTRY[country_name]` -> `DIM_CUSTOMER[customer_id]` with `[RFM Customer Count]`, `[RFM Total Revenue]`, `[RFM Total Orders]`, and `[Avg Recency Days]`.
- **Drill-Down Hierarchy 2 (Date -> Invoice -> SKU):**
  - Matrix visual on `DIM_DATE[year_month]` -> `FACT_SALES_TRANSACTIONS[invoice_no]` -> `DIM_PRODUCT[stock_code]`, displaying `[Units Sold]`, `[Completed Orders]`, and `[Total Purchase Revenue]`.
- **R x F Score Matrix:**
  - Rows: `FACT_CUSTOMER_RFM[r_score]` (sorted `5` down to `1`)
  - Columns: `FACT_CUSTOMER_RFM[f_score]` (`1` to `5`)
  - Values: `[RFM Customer Count]` (background gradient) + tooltip showing `[Avg Customer Spend]` (`£#,##0.00`).

### Page 3 — Cohort Composition & Customer Detail Drill-Through
- **Cohort Scatter Plot:** `Avg Recency Days` (X) vs `Avg Customer Spend` (Y, `£#,##0.00`), legend `DIM_RFM_SEGMENT[segment_name]`, details `DIM_CUSTOMER[customer_id]`.
- **Order-Tier Breakdown Bar:** `FACT_CUSTOMER_RFM[is_single_order]` vs `[RFM Customer Count]` and `[RFM Total Revenue]`.
- **Customer Drill-Through Page (`Customer Detail`):**
  - Drill-through field: `DIM_CUSTOMER[customer_id]`
  - Displays customer KPI cards (`RFM Code`, `Segment Name`, `Recency`, `Completed Orders`, `RFM Total Revenue`) and line-item purchase history (`InvoiceNo`, `Full Date`, `StockCode`, `Product Description`, `Quantity`, `Unit Price`, `Line Amount`).
