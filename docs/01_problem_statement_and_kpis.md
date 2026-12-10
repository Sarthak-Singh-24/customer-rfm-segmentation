# Problem Statement and KPI Definitions

## 1. Business Context & Problem Statement

A UK-based non-store online giftware retailer recorded **541,909 transactional line items** between **1 December 2010 and 9 December 2011** (`2010-12-01` to `2011-12-09`) across the United Kingdom and 36 international markets (`37` countries in the cleaned population). Management relies heavily on repeat B2B/wholesale buyers alongside seasonal individual shoppers, yet broad batch email campaigns treat one-time seasonal buyers, high-frequency wholesale accounts, and recently lapsed high-value buyers identically.

**Objective:** Build a reproducible, auditable **Recency, Frequency, Monetary (RFM)** customer segmentation framework across Python, Oracle SQL, and Power BI so marketing and account teams can:
1. Measure exact customer concentration and completed purchase revenue contribution across behavioral segments (`4,334` customers, `18,402` distinct orders, `GBP 8,737,227.64`).
2. Separate genuine repeat retention risk (`At Risk`) from low-value churned one-time buyers (`Hibernating`).
3. Quarantine invalid records, cancellations, and non-merchandise fees consistently across all 3 engines prior to RFM scoring while tracking cancellation return rates separately.
4. Provide an interactive slicer and drill-down reporting layer resilient to sparse or empty segments.

---

## 2. Cancellation & Gross-Purchase Scope, Snapshot Date, and KPI Definitions

### Pre-Aggregation Filtering Scope
Before calculating Recency, Frequency, and Monetary in Python, SQLite, or Oracle SQL, all engines apply identical exclusions:
- **NULL / blank `CustomerID`** (`135,080` rows)
- **Exact duplicate line items** across all 8 raw columns (`5,225` rows)
- **Cancelled invoices (`InvoiceNo` starting with `'C'`, case-insensitive) and `Quantity <= 0`** (`8,872` rows, `-GBP 608,689.47`)
- **Non-positive unit prices (`UnitPrice <= 0`)** (`40` rows)
- **10 non-merchandise `StockCode` values** (`UPPER(TRIM(StockCode))` in `POST`, `DOT`, `M`, `C2`, `D`, `S`, `BANK CHARGES`, `AMAZONFEE`, `CRUK`, `B`; `1,539` rows)

Because `'C'` cancellation invoices are quarantined prior to RFM scoring (and analyzed separately in return-rate diagnostics such as [`reports/figures/05_international_markets_and_returns.png`](../reports/figures/05_international_markets_and_returns.png)), **RFM Monetary reflects completed positive purchase lines only** (including high-value gross purchase edge cases whose offsetting cancellations were quarantined, such as `CustomerID 12346` at `GBP 77,183.60` and `CustomerID 16446` at `GBP 168,472.50`). For downstream schema compatibility, `FACT_CUSTOMER_RFM` retains the column name `net_monetary`, which equals completed positive purchase revenue (`gross_revenue == net_monetary`, `refund_amount == 0.0`).

### Fixed Snapshot Date
Let $T_{\text{max}}$ be the maximum purchase date in the cleaned dataset (`2011-12-09`). Recency is always anchored to a fixed snapshot date (never `SYSDATE` or `CURRENT_DATE`):

$$T_{\text{snapshot}} = \text{TRUNC}(T_{\text{max}}) + 1\text{ day} = \text{2011-12-10}$$

| KPI / Metric | Exact Definition | Scope / Rule |
| :--- | :--- | :--- |
| **Recency (`recency_days`)** | Days elapsed between $T_{\text{snapshot}}$ (`2011-12-10`) and the customer's most recent completed purchase date. | Computed on clean positive purchases only (`'C'` rows quarantined prior). |
| **Frequency (`frequency_orders`)** | `COUNT(DISTINCT InvoiceNo)` per `CustomerID`. | Distinct completed purchase orders (never raw line-item count). |
| **Monetary (`net_monetary` / `gross_revenue`)** | `SUM(Quantity * UnitPrice)` across completed positive merchandise line items (in GBP). | Column `net_monetary` kept for schema compatibility; represents completed positive purchase revenue (`refund_amount = 0.0` in `FACT_CUSTOMER_RFM`). |
| **Average Order Value (AOV)** | `gross_revenue / frequency_orders`. | Average completed positive basket value (`DIVIDE(..., 0)` in DAX). |
| **Quarantined Return Rate (%)** | Quarantined `'C'` cancellation amount / segment completed positive revenue * 100. | Computed offline from `data/quarantine/quarantined_transactions.csv` for [`05_international_markets_and_returns.png`](../reports/figures/05_international_markets_and_returns.png). |

---

## 3. Quintile Scoring (`NTILE(5)`) & Tie-Breaking Policy

Each customer receives an integer score from `1` (lowest) to `5` (highest) along each axis using SQL `NTILE(5)` with a deterministic secondary sort key (`customer_id ASC`):

- **R-Score:** `NTILE(5) OVER (ORDER BY recency_days DESC, customer_id ASC)` — lowest `recency_days` (most recent purchase) receives `R = 5`; highest receives `R = 1`.
- **F-Score:** `NTILE(5) OVER (ORDER BY frequency_orders ASC, customer_id ASC)` — highest `frequency_orders` receives `F = 5`.
- **M-Score:** `NTILE(5) OVER (ORDER BY net_monetary ASC, customer_id ASC)` — highest purchase revenue receives `M = 5`.

**Handling Heavy Ties:** Because **34.73% of customers (`1,505 / 4,334`) placed exactly 1 order**, a 5-way equal-count `NTILE(5)` partition (`867` customers in bins 1–4, `866` in bin 5) splits `frequency_orders = 1` across `f_score = 1` and `f_score = 2`, and `frequency_orders = 2` (`831` customers) across `f_score = 2` and `f_score = 3`. To prevent tie-split jitter from misclassifying single-order accounts as loyal buyers, every high-tier segment (`Champions`, `Loyal Customers`, `At Risk`) explicitly requires `f_score >= 3` and `m_score >= 3`, keeping 100% of `F = 1` buyers in `Potential Loyalists`, `Needs Attention`, or `Hibernating`.

---

## 4. Segment Taxonomy (Mutually Exclusive & Collectively Exhaustive)

Rules are evaluated in top-down priority order on `(R, F, M)`:

| Priority | Segment Code | Segment Name | Rule | Strategic Intent |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `CHAMPIONS` | Champions | `R >= 4 AND F >= 4 AND M >= 4` | Protect retention; VIP perks, referral programs |
| 2 | `LOYAL` | Loyal Customers | `R >= 3 AND F >= 3 AND M >= 3` | Cross-sell adjacent categories; tiered loyalty |
| 3 | `POTENTIAL_LOYALIST` | Potential Loyalists | `R >= 4 AND F <= 3` | Second-order onboarding conversion |
| 4 | `AT_RISK` | At Risk | `R <= 2 AND F >= 3 AND M >= 3` | Urgent win-back offers before permanent churn |
| 5 | `NEEDS_ATTENTION` | Needs Attention | `R = 3 OR (R >= 3 AND (F <= 2 OR M <= 2))` | Automated basket nudges and seasonal reminders |
| 6 | `HIBERNATING` | Hibernating | `ELSE` (all remaining `(R <= 2)` profiles) | Low-cost seasonal batch reactivation or suppression |

All 125 possible `(R, F, M)` combinations map deterministically to exactly one segment. Summary views and DAX measures left-join from `DIM_RFM_SEGMENT` so filtered slices with empty segments display `0` customers and `GBP 0.00` revenue instead of omitting categories.
