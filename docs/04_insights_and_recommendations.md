# Insights Summary & CRM Recommendations

## 1. Executive Summary

- **Extreme Pareto Revenue Concentration:** Across `4,334` scored customers completing `18,402` orders worth **GBP 8,737,227.64** in positive purchase revenue, the top **10% (`433` customers)** contribute **61.37%** of revenue and the top **20% (`866` customers)** drive **74.58%**.
- **Champions vs. Hibernating Divergence:** `Champions` represent **21.71%** of accounts (`941` customers) yet produce **64.65%** of completed purchase revenue (**GBP 5,648,287.04** across `10,469` orders). Conversely, `Hibernating` is the largest segment by headcount (**29.30%**, `1,270` customers, including `974` single-order buyers) but generates only **6.58%** (**GBP 574,531.80**).
- **Immediate Retention Priority (`At Risk`):** `464` previously active multi-order customers (averaging **3.77 orders** and **GBP 1,609.33** spend) have lapsed to an average **140.50 days** recency, putting **GBP 746,729.18 (`8.55%`)** of historical run-rate at risk of permanent churn.

---

## 2. Segment Performance Breakdown

![Segment Size and Revenue](../reports/figures/02_segment_size_and_revenue.png)

| Segment | Customers | Cust % | Total Orders | Purchase Revenue (GBP) | Rev % | Avg Recency (d) | Avg Orders | Avg Spend (GBP) | Quarantined Return Rate* |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Champions** | 941 | 21.71% | 10,469 | 5,648,287.04 | 64.65% | 13.01 | 11.13 | 6,002.43 | 3.02% |
| **Loyal Customers** | 773 | 17.84% | 3,197 | 1,398,858.31 | 16.01% | 35.74 | 4.14 | 1,809.65 | 16.75% |
| **Potential Loyalists** | 423 | 9.76% | 623 | 168,246.71 | 1.93% | 17.79 | 1.47 | 397.75 | 1.83% |
| **At Risk** | 464 | 10.71% | 1,749 | 746,729.18 | 8.55% | 140.50 | 3.77 | 1,609.33 | 10.43% |
| **Needs Attention** | 463 | 10.68% | 712 | 200,574.60 | 2.30% | 49.78 | 1.54 | 433.21 | 7.88% |
| **Hibernating** | 1,270 | 29.30% | 1,652 | 574,531.80 | 6.58% | 211.35 | 1.30 | 452.39 | 16.47% |
| **Total** | **4,334** | **100.00%** | **18,402** | **8,737,227.64** | **100.00%** | **93.23** | **4.25** | **2,015.97** | **6.82%** |

*\*Quarantined Return Rate = quarantined `'C'` cancellation value matched by `CustomerID` divided by segment completed positive purchase revenue (`GBP 596,054.73 / GBP 8,737,227.64 = 6.82%` across the 4,334-customer cohort).*

---

## 3. Key Behavioral & Market Findings

![RFM Heatmap and Monthly Trend](../reports/figures/03_rfm_heatmap_and_scatter.png)

![Monthly Revenue Trend](../reports/figures/04_monthly_revenue_by_segment.png)

1. **Q4 Peak Driven by Repeat Segments:** Monthly purchase revenue accelerates sharply from September through November 2011, overwhelmingly driven by `Champions` and `Loyal Customers` restocking ahead of holiday gift demand (note: December 2011 covers partial data through December 9). Together, `Champions` + `Loyal Customers` (`39.55%` of accounts) contribute **80.66%** of revenue.
2. **High-Value B2B Concentration in Non-UK Markets:** While the United Kingdom represents **82.90%** of completed purchase revenue (`GBP 7,242,855.32` across `3,916` customers), small European wholesale cohorts punch far above their headcount: **Netherlands** (`9` customers, **GBP 283,889.34**, `3.25%`) and **EIRE** (`3` customers, **GBP 257,013.12**, `2.94%`), followed by **Germany** (`94` customers, **GBP 205,381.15**), **France** (`87` customers, **GBP 183,801.94**), and **Australia** (`9` customers, **GBP 139,268.95**).
3. **Quarantined Cancellation Exposure by Segment:**
   - Reading `'C'` cancellation lines from quarantine reveals why `Loyal Customers` shows a **16.75%** cancellation rate (`GBP 234,351.62` in cancellations) and `Hibernating` shows **16.47%** (`GBP 94,621.68`): two single bulk-order reversals dominate those figures—`CustomerID 16446` (`GBP 168,469.60` cancelled on `2011-12-09`, assigned `LOYAL`) and `CustomerID 12346` (`GBP 77,183.60` cancelled on `2011-01-18`, assigned `HIBERNATING`).
   - Meanwhile, `Champions` maintain the lowest wholesale cancellation exposure among active repeat tiers (**3.02%**) and `Potential Loyalists` stay at **1.83%**.

![International Markets and Returns](../reports/figures/05_international_markets_and_returns.png)

---

## 4. Actionable Retention & Margin Playbook

| Segment | Recommended Action | Budget / Margin Guardrail | Target Metric |
| :--- | :--- | :--- | :--- |
| **Champions** | Dedicated B2B account check-ins, priority stock allocation in Q4, referral incentives | **No blanket discounting** (protect gross margin on 64.7% of revenue) | Annual retention >= 92% |
| **Loyal Customers** | Category expansion bundles, spend thresholds, and pre-dispatch order confirmation on bulk orders | Screen high-value orders (`> GBP 10k`) to curb wholesale cancellations (`16.75%`) | +1.2 orders/year lift |
| **At Risk** | Automated win-back sequence at day 90–120 with time-bound incentive + churn-reason survey | Target top 2 quartiles (`M >= 4`) first where historical LTV justifies promo cost | Recover 15–20% of GBP 746.7k pool |
| **Potential Loyalists** | 14-day and 30-day post-purchase second-order onboarding drip (`235` single-order buyers) | Low-cost fixed voucher on minimum basket threshold | 2nd-order conversion rate |
| **Needs Attention** | Seasonal restock reminders before crossing the 60-day dormancy mark | Automated lifecycle email only | Prevent slide into `Hibernating` |
| **Hibernating** | Suppress paid retargeting for low-spend one-time accounts; 1–2 low-cost seasonal blasts/year | Cap paid media spend; suppress non-responders after 2 touches | Lower marketing CPA |
