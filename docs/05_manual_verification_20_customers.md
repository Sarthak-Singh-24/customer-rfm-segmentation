# 20-Customer Manual Verification Audit

To satisfy end-to-end auditability without relying solely on bulk pipeline outputs, **20 customers** were selected across all key test profiles (single-order buyers, high-frequency accounts, minimum/maximum purchase spend, `NTILE(5)` tie-boundary splits, international accounts, and all 6 segments) and independently recomputed from raw cleaned purchase invoice lines.

- **Formula-Driven Workbook:** [`reports/manual_verification_20_customers.xlsx`](../reports/manual_verification_20_customers.xlsx) (`Audit_Reconciliation` sheet uses live Excel `MAXIFS`, `SUMIFS`, `ROUND`, and `AND` formulas referencing positive purchase lines in `Audit_Raw_Lines`).
- **CSV Summary:** [`reports/manual_verification_20_customers.csv`](../reports/manual_verification_20_customers.csv)
- **Result:** **20 / 20 exact matches** across Recency, Frequency, Purchase Revenue (`net_monetary`), R/F/M `NTILE(5)` scores, and Segment assignment.

## Audit Reconciliation Table (`Snapshot Date = 2011-12-10`)

| CustomerID | Test Profile / Audit Case | Country | Last Purchase | Recency (d) | Freq | Purchase Revenue (GBP) | RFM | Segment | Match |
| ---: | :--- | :--- | :---: | ---: | ---: | ---: | :---: | :--- | :---: |
| 14646 | Champion (top net revenue) | Netherlands | 2011-12-08 | 2 | 72 | 279,138.02 | 555 | `CHAMPIONS` | MATCH |
| 12748 | Champion (highest order count) | United Kingdom | 2011-12-09 | 1 | 206 | 31,650.78 | 555 | `CHAMPIONS` | MATCH |
| 12791 | Single-order (`F=1`, `NTILE f_score=1`) | Netherlands | 2010-12-01 | 374 | 1 | 177.60 | 111 | `HIBERNATING` | MATCH |
| 15992 | Single-order (`F=1`, `NTILE f_score=2` tie split) | United Kingdom | 2011-12-06 | 4 | 1 | 41.99 | 521 | `POTENTIAL_LOYALIST` | MATCH |
| 15749 | At-Risk (top lapsed spend) | United Kingdom | 2011-04-18 | 236 | 3 | 44,534.30 | 145 | `AT_RISK` | MATCH |
| 16738 | Minimum positive spend (`M=1`) | United Kingdom | 2011-02-15 | 298 | 1 | 3.75 | 121 | `HIBERNATING` | MATCH |
| 16029 | Loyal Customers (high frequency) | United Kingdom | 2011-11-01 | 39 | 62 | 72,708.09 | 355 | `LOYAL` | MATCH |
| 12435 | `Frequency=2` tie boundary (`f_score=2`) | Denmark | 2011-09-21 | 80 | 2 | 7,829.89 | 225 | `HIBERNATING` | MATCH |
| 14682 | `Frequency=2` tie boundary (`f_score=3`) | United Kingdom | 2011-06-05 | 188 | 2 | 52.00 | 131 | `HIBERNATING` | MATCH |
| 12438 | `Recency=15d` tie boundary (`r_score=4`) | Norway | 2011-11-25 | 15 | 2 | 2,466.85 | 425 | `POTENTIAL_LOYALIST` | MATCH |
| 18172 | `Recency=15d` tie boundary (`r_score=5`) | United Kingdom | 2011-11-25 | 15 | 20 | 7,561.68 | 555 | `CHAMPIONS` | MATCH |
| 16446 | Loyal Customers representative | United Kingdom | 2011-12-09 | 1 | 2 | 168,472.50 | 535 | `LOYAL` | MATCH |
| 15195 | Potential Loyalists (recent low-freq) | United Kingdom | 2011-12-07 | 3 | 1 | 3,861.00 | 515 | `POTENTIAL_LOYALIST` | MATCH |
| 12357 | Needs Attention representative | Switzerland | 2011-11-06 | 34 | 1 | 6,207.67 | 315 | `NEEDS_ATTENTION` | MATCH |
| 12346 | Hibernating representative | United Kingdom | 2011-01-18 | 326 | 1 | 77,183.60 | 115 | `HIBERNATING` | MATCH |
| 12347 | International Champion | Iceland | 2011-12-07 | 3 | 7 | 4,310.00 | 555 | `CHAMPIONS` | MATCH |
| 12349 | International single-order | Italy | 2011-11-21 | 19 | 1 | 1,457.55 | 414 | `POTENTIAL_LOYALIST` | MATCH |
| 12348 | At-Risk (repeat lapsed buyer) | Finland | 2011-09-25 | 76 | 4 | 1,437.24 | 244 | `AT_RISK` | MATCH |
| 12367 | Recent single-order Potential Loyalist | Denmark | 2011-12-05 | 5 | 1 | 150.90 | 511 | `POTENTIAL_LOYALIST` | MATCH |
| 12350 | Lapsed single-order Hibernating | Norway | 2011-02-02 | 311 | 1 | 294.40 | 112 | `HIBERNATING` | MATCH |
