# Data Quality Report

**Source Dataset:** UCI Machine Learning Repository — Online Retail (`541,909` raw records, `2010-12-01 08:26:00` to `2011-12-09 12:50:00`)

---

## 1. Sequential Cleaning Waterfall

Each raw line item passes through a strict, non-overlapping validation funnel enforced identically across Python, SQLite, and Oracle SQL. Rejected rows are quarantined with a reason tag (`data/quarantine/quarantined_transactions.csv` in Python; `ERR_DATA_QUALITY_QUARANTINE` in Oracle SQL).

![Data Quality Funnel](../reports/figures/01_data_quality_waterfall.png)

| Stage | Rule Applied | Rows Removed | Remaining Rows | Monetary Impact (GBP) | Rationale |
| :---: | :--- | ---: | ---: | ---: | :--- |
| 0 | Raw Input (`online_retail.xlsx`) | - | **541,909** | - | Raw extract (Gross `+10,666,684.54`, Neg `-918,936.61`) |
| 1 | `CustomerID` NULL or blank | 135,080 | 406,829 | 1,447,682.12 | Unattributed guest/POS transactions cannot be scored by customer |
| 2 | Exact Duplicate Rows | 5,225 | 401,604 | 21,546.39 | Identical export duplicates inflate frequency and spend |
| 3 | Cancelled (`C%`) or `Quantity <= 0` | 8,872 | 392,732 | -608,689.47 | Quarantined prior to R, F, M scoring; `'C'` lines tracked separately in return diagnostics |
| 4 | `UnitPrice <= 0` | 40 | 392,692 | 0.00 | Free promotional giveaways / zero-price adjustments |
| 5 | Non-Merchandise `StockCode` | 1,539 | **391,153** | 149,981.25 | Excluded codes (`POST`, `DOT`, `M`, `C2`, `D`, `S`, `BANK CHARGES`, `AMAZONFEE`, `CRUK`, `B`) |

- **Final Clean Row Retention:** `391,153 / 541,909` (**72.18%**)
- **Quarantined Total:** `150,756` rows
- **Final Clean Population:** `4,334` active purchasing customers, `18,402` distinct positive purchase orders, `3,660` unique merchandise SKUs, `37` countries, `305` transaction dates (`snapshot_date = MAX(InvoiceDate) + 1 day = 2011-12-10`).

---

## 2. Revenue & Integrity Reconciliation

| Source / Layer | Unique Customers | Distinct Orders | Completed Revenue (GBP) |
| :--- | ---: | ---: | ---: |
| Raw Filtered Data (`data/raw/online_retail_raw.csv`) | 4,334 | 18,402 | **8,737,227.64** |
| Python RFM Output (`reports/rfm_segment_summary.csv`) | 4,334 | 18,402 | **8,737,227.64** |
| SQLite Verification (`data/processed/rfm_verify.sqlite`) | 4,334 | 18,402 | **8,737,227.64** |
| Star Schema CSVs (`fact_sales_transactions.csv` & `fact_customer_rfm.csv`) | 4,334 | 18,402 | **8,737,227.64** |
| **Reconciliation Discrepancy** | **0** | **0** | **0.00** |

*(Schema note: column `net_monetary` in `FACT_CUSTOMER_RFM` is retained for downstream compatibility and equals completed positive purchase revenue with `'C'` cancellations excluded prior to aggregation.)*

---

## 3. Cancellation Scope & Edge-Case Diagnostics

1. **Quarantined Cancellations & Gross-Purchase Edge Cases:**
   - All `8,872` lines with `InvoiceNo` starting with `'C'` (`3,654` distinct cancellation invoices across `1,589` raw customer accounts, `-GBP 608,689.47`) are quarantined during Step 3 before RFM calculation and analyzed separately in [`reports/figures/05_international_markets_and_returns.png`](../reports/figures/05_international_markets_and_returns.png).
   - Because RFM Monetary scores completed positive purchase lines, customers whose gross purchases had offsetting cancellations retain their positive purchase metrics in `FACT_CUSTOMER_RFM` (e.g., `CustomerID 12346`: `GBP 77,183.60` purchase on `2011-01-18`, `R=326d, F=1, M=5 -> HIBERNATING`; `CustomerID 16446`: `GBP 168,472.50` across 2 orders -> `LOYAL`), while cancellation-only accounts (`0` positive purchases) are excluded completely.
2. **Customers with One Order (`frequency_orders = 1`):**
   - `1,505` customers (`34.73%` of cohort) placed exactly 1 purchase invoice.
   - Because `1,505` exceeds one quintile (`867` rows), `NTILE(5)` splits `F = 1` across `f_score = 1` (`867` customers) and `f_score = 2` (`638` customers).
   - Segment rules prevent any `F = 1` account from entering repeat segments (`Champions`: 0, `Loyal Customers`: 0, `At Risk`: 0).
3. **NTILE(5) Tie-Boundary Spread:**
   - **Frequency:** `4` distinct frequency values span >1 `NTILE(5)` bin (`F = 1` -> `[1, 2]`, `F = 2` -> `[2, 3]`, `F = 3` -> `[3, 4]`, `F = 5` -> `[4, 5]`).
   - **Recency:** `4` recency day counts span bin boundaries.
   - **Monetary:** `0` exact monetary values span bin boundaries.
   - Python `sql_ntile`, SQLite, and Oracle `NTILE(5) OVER (ORDER BY ..., customer_id ASC)` match across **4,334 / 4,334** customers (`0` mismatches).
4. **Empty Segments Under Slicing:**
   - Across `37` countries, **31 countries** have between 1 and 5 empty segments (e.g., `Iceland`: 1 `Champions`, 5 empty; `Finland`: `Loyal Customers` empty; `Lebanon`: 1 `Hibernating`, 5 empty). SQL views and Power BI DAX preserve all 6 segments with `0` totals.
