# Dimensional Model & Star-Schema Architecture

## Visual Diagram

![Star Schema Diagram](diagrams/star_schema.png)

*(Source definitions: [`diagrams/star_schema.mmd`](diagrams/star_schema.mmd) and [`diagrams/star_schema.svg`](diagrams/star_schema.svg))*

---

## Design Decisions & Grain Specification

1. **Transaction Fact (`FACT_SALES_TRANSACTIONS`)**
   - **Grain:** One row per cleaned positive merchandise invoice line item (`391,153` rows across `18,402` distinct completed orders, `305` dates, and `37` countries).
   - **Filtering & Reconciliation:** Prior to load, Python, Oracle SQL, and SQLite all exclude `NULL`/blank `CustomerID`, exact duplicates, cancelled `'C'` invoices, `Quantity <= 0`, `UnitPrice <= 0`, and the 10 non-merchandise `StockCode` values (`POST`, `DOT`, `M`, `C2`, `D`, `S`, `BANK CHARGES`, `AMAZONFEE`, `CRUK`, `B`). Consequently, `is_cancellation = 0` for all loaded rows and `SUM(line_amount)` reconciles **1:1 to the exact penny (`GBP 8,737,227.64`)** with `SUM(FACT_CUSTOMER_RFM.net_monetary)`.

2. **Customer RFM Snapshot Mart (`FACT_CUSTOMER_RFM`)**
   - **Grain:** One row per `(snapshot_date, customer_sk)` (`4,334` rows anchored to fixed snapshot date `MAX(InvoiceDate) + 1 day` = `2011-12-10`).
   - Stores pre-computed `recency_days`, `frequency_orders`, `gross_revenue`, `net_monetary` (retained schema column equal to completed positive purchase revenue), quintile scores (`r_score`, `f_score`, `m_score`), `segment_code`, and cohort flags (`is_single_order`).

3. **Slowly Changing / Multi-Country Customer Resolution (`DIM_CUSTOMER`)**
   - Profiling revealed **8 customers** placed orders from two distinct countries (`12370`, `12394`, `12417`, `12422`, `12429`, `12431`, `12455`, `12457`).
   - To enforce strict `1:N` cardinality without join fan-out or circular Power BI filter paths, transaction-level shipping geography is stored on `FACT_SALES_TRANSACTIONS.country_sk`, while `DIM_CUSTOMER.primary_country_sk` resolves deterministically by modal invoice count (tie-broken by latest invoice timestamp, then alphabetically).

4. **Canonical Product Descriptions (`DIM_PRODUCT`)**
   - Multiple minor spelling or casing variants appear in raw `Description`. `DIM_PRODUCT` collapses to one canonical row per `StockCode` (`3,660` clean merchandise SKUs) using the most frequent description.

5. **Empty-Segment Resilience (`DIM_RFM_SEGMENT`)**
   - `DIM_RFM_SEGMENT` acts as a master lookup of all 6 segments (`segment_priority` 1..6, `strategy_action`, `target_channel`, `color_hex`). Analytical SQL views (`LEFT OUTER JOIN`) and Power BI DAX (`COALESCE(..., 0)`) guarantee empty segments under country or date filters still render cleanly with `0` values.
