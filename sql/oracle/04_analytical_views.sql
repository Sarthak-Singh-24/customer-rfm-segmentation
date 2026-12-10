-- =============================================================================
-- File: 04_analytical_views.sql
-- Target: Oracle Database 19c+
-- Purpose: BI-ready analytical views (including empty-segment-safe aggregates)
-- =============================================================================

CREATE OR REPLACE VIEW vw_rfm_customer_detail AS
SELECT
    r.snapshot_date,
    r.customer_sk,
    r.customer_id,
    r.primary_country_name,
    co.region_group,
    r.recency_days,
    r.frequency_orders,
    r.refund_orders,
    r.gross_revenue,
    r.refund_amount,
    r.net_monetary,
    r.avg_order_value,
    r.r_score,
    r.f_score,
    r.m_score,
    r.rfm_code,
    r.rfm_composite,
    r.segment_code,
    s.segment_name,
    s.segment_priority,
    s.strategy_action,
    s.target_channel,
    r.is_single_order,
    r.has_refund,
    r.is_net_nonpositive
FROM fact_customer_rfm r
JOIN dim_rfm_segment s ON r.segment_code = s.segment_code
LEFT JOIN dim_country co ON r.primary_country_name = co.country_name;

-- Empty-segment-safe summary view: LEFT OUTER JOIN from DIM_RFM_SEGMENT
CREATE OR REPLACE VIEW vw_rfm_segment_summary AS
WITH totals AS (
    SELECT
        COUNT(*) AS total_customers,
        NVL(SUM(net_monetary), 0) AS total_net_revenue
    FROM fact_customer_rfm
)
SELECT
    s.segment_code,
    s.segment_name,
    s.segment_priority,
    s.strategy_action,
    s.target_channel,
    COUNT(r.customer_id) AS customer_count,
    NVL(SUM(r.frequency_orders), 0) AS total_orders,
    ROUND(NVL(SUM(r.gross_revenue), 0), 2) AS gross_revenue,
    ROUND(NVL(SUM(r.refund_amount), 0), 2) AS refund_amount,
    ROUND(NVL(SUM(r.net_monetary), 0), 2) AS net_revenue,
    ROUND(AVG(r.recency_days), 2) AS avg_recency_days,
    ROUND(AVG(r.frequency_orders), 2) AS avg_frequency,
    ROUND(AVG(r.net_monetary), 2) AS avg_monetary,
    NVL(SUM(r.is_single_order), 0) AS single_order_customers,
    NVL(SUM(r.has_refund), 0) AS refund_customers,
    ROUND(
        CASE WHEN MAX(t.total_customers) > 0
             THEN COUNT(r.customer_id) * 100 / MAX(t.total_customers)
             ELSE 0 END,
        2
    ) AS customer_share_pct,
    ROUND(
        CASE WHEN ABS(MAX(t.total_net_revenue)) > 1e-9
             THEN NVL(SUM(r.net_monetary), 0) * 100 / MAX(t.total_net_revenue)
             ELSE 0 END,
        2
    ) AS revenue_share_pct,
    ROUND(
        CASE WHEN NVL(SUM(r.gross_revenue), 0) > 0
             THEN NVL(SUM(r.refund_amount), 0) * 100 / NVL(SUM(r.gross_revenue), 0)
             ELSE 0 END,
        2
    ) AS return_rate_pct
FROM dim_rfm_segment s
LEFT OUTER JOIN fact_customer_rfm r
    ON s.segment_code = r.segment_code
CROSS JOIN totals t
GROUP BY
    s.segment_code,
    s.segment_name,
    s.segment_priority,
    s.strategy_action,
    s.target_channel
ORDER BY s.segment_priority;

-- Country x Segment matrix preserving empty segment intersections with 0 counts
CREATE OR REPLACE VIEW vw_country_segment_revenue AS
SELECT
    co.country_name,
    co.region_group,
    s.segment_code,
    s.segment_name,
    s.segment_priority,
    COUNT(r.customer_id) AS customer_count,
    ROUND(NVL(SUM(r.net_monetary), 0), 2) AS net_revenue,
    ROUND(NVL(SUM(r.refund_amount), 0), 2) AS refund_amount
FROM dim_country co
CROSS JOIN dim_rfm_segment s
LEFT OUTER JOIN fact_customer_rfm r
    ON r.primary_country_name = co.country_name
   AND r.segment_code = s.segment_code
GROUP BY
    co.country_name,
    co.region_group,
    s.segment_code,
    s.segment_name,
    s.segment_priority;

-- Monthly revenue trend by customer segment
CREATE OR REPLACE VIEW vw_monthly_revenue_by_segment AS
SELECT
    d.year_month,
    d.year_num,
    d.month_num,
    s.segment_code,
    s.segment_name,
    s.segment_priority,
    COUNT(DISTINCT CASE WHEN f.is_cancellation = 0 THEN f.invoice_no END) AS order_count,
    COUNT(DISTINCT f.customer_sk) AS active_customers,
    ROUND(SUM(CASE WHEN f.is_cancellation = 0 THEN f.line_amount ELSE 0 END), 2) AS gross_revenue,
    ROUND(-SUM(CASE WHEN f.is_cancellation = 1 THEN f.line_amount ELSE 0 END), 2) AS refund_amount,
    ROUND(SUM(f.line_amount), 2) AS net_revenue
FROM fact_sales_transactions f
JOIN dim_date d ON f.date_sk = d.date_sk
JOIN fact_customer_rfm r ON f.customer_sk = r.customer_sk
JOIN dim_rfm_segment s ON r.segment_code = s.segment_code
GROUP BY
    d.year_month,
    d.year_num,
    d.month_num,
    s.segment_code,
    s.segment_name,
    s.segment_priority;

-- Customer refund exposure and net-nonpositive audit view
CREATE OR REPLACE VIEW vw_customer_refund_audit AS
SELECT
    r.customer_id,
    r.primary_country_name,
    s.segment_name,
    r.frequency_orders,
    r.refund_orders,
    r.gross_revenue,
    r.refund_amount,
    r.net_monetary,
    ROUND(r.refund_amount * 100 / NULLIF(r.gross_revenue, 0), 2) AS return_rate_pct,
    r.is_net_nonpositive
FROM fact_customer_rfm r
JOIN dim_rfm_segment s ON r.segment_code = s.segment_code
WHERE r.has_refund = 1;
