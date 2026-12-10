-- Standalone SQLite 3.25+ RFM scoring & verification script
-- Mirrors Python (src/rfm/cleaning.py, src/rfm/scoring.py) and Oracle (03_rfm_ntile_scoring.sql)
-- Run against: data/processed/rfm_verify.sqlite

DROP TABLE IF EXISTS fact_customer_rfm_sql;

CREATE TABLE fact_customer_rfm_sql AS
WITH clean_lines AS (
    SELECT
        c.customer_sk,
        c.customer_id,
        c.primary_country_name,
        TRIM(f.invoice_no) AS invoice_no,
        d.full_date,
        f.line_amount
    FROM fact_sales_transactions f
    JOIN dim_customer c ON f.customer_sk = c.customer_sk
    JOIN dim_date d ON f.date_sk = d.date_sk
    JOIN dim_product p ON f.product_sk = p.product_sk
    WHERE c.customer_id IS NOT NULL
      AND TRIM(CAST(c.customer_id AS TEXT)) <> ''
      AND f.is_cancellation = 0
      AND SUBSTR(UPPER(TRIM(f.invoice_no)), 1, 1) <> 'C'
      AND f.quantity > 0
      AND f.unit_price > 0
      AND UPPER(TRIM(p.stock_code)) NOT IN (
          'POST', 'DOT', 'M', 'C2', 'D', 'S', 'BANK CHARGES', 'AMAZONFEE', 'CRUK', 'B'
      )
),
snapshot_ctx AS (
    SELECT date(MAX(full_date), '+1 day') AS snapshot_date
    FROM clean_lines
),
customer_metrics AS (
    SELECT
        cl.customer_sk,
        cl.customer_id,
        cl.primary_country_name,
        CAST(
            ROUND(
                julianday((SELECT snapshot_date FROM snapshot_ctx))
                - julianday(MAX(cl.full_date))
            ) AS INTEGER
        ) AS recency_days,
        COUNT(DISTINCT cl.invoice_no) AS frequency_orders,
        0 AS refund_orders,
        ROUND(SUM(cl.line_amount), 2) AS gross_revenue,
        0.0 AS refund_amount,
        ROUND(SUM(cl.line_amount), 2) AS net_monetary
    FROM clean_lines cl
    GROUP BY cl.customer_sk, cl.customer_id, cl.primary_country_name
),
scored AS (
    SELECT
        (SELECT snapshot_date FROM snapshot_ctx) AS snapshot_date,
        customer_sk,
        customer_id,
        primary_country_name,
        recency_days,
        frequency_orders,
        refund_orders,
        gross_revenue,
        refund_amount,
        net_monetary,
        ROUND(gross_revenue * 1.0 / frequency_orders, 2) AS avg_order_value,
        NTILE(5) OVER (ORDER BY recency_days DESC, customer_id ASC) AS r_score,
        NTILE(5) OVER (ORDER BY frequency_orders ASC, customer_id ASC) AS f_score,
        NTILE(5) OVER (ORDER BY net_monetary ASC, customer_id ASC) AS m_score
    FROM customer_metrics
)
SELECT
    snapshot_date,
    customer_sk,
    customer_id,
    primary_country_name,
    recency_days,
    frequency_orders,
    refund_orders,
    gross_revenue,
    refund_amount,
    net_monetary,
    avg_order_value,
    r_score,
    f_score,
    m_score,
    CAST(r_score AS TEXT) || CAST(f_score AS TEXT) || CAST(m_score AS TEXT) AS rfm_code,
    ROUND((r_score + f_score + m_score) / 3.0, 2) AS rfm_composite,
    CASE
        WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'CHAMPIONS'
        WHEN r_score >= 3 AND f_score >= 3 AND m_score >= 3 THEN 'LOYAL'
        WHEN r_score >= 4 AND f_score <= 3 THEN 'POTENTIAL_LOYALIST'
        WHEN r_score <= 2 AND f_score >= 3 AND m_score >= 3 THEN 'AT_RISK'
        WHEN r_score = 3 OR (r_score >= 3 AND (f_score <= 2 OR m_score <= 2)) THEN 'NEEDS_ATTENTION'
        ELSE 'HIBERNATING'
    END AS segment_code,
    CASE WHEN frequency_orders = 1 THEN 1 ELSE 0 END AS is_single_order,
    0 AS has_refund,
    CASE WHEN net_monetary <= 0 THEN 1 ELSE 0 END AS is_net_nonpositive
FROM scored;

-- 1. Segment coverage & snapshot check
SELECT
    MAX(snapshot_date) AS snapshot_date,
    COUNT(*) AS total_customers,
    COUNT(DISTINCT segment_code) AS populated_segments,
    SUM(CASE WHEN segment_code IS NULL THEN 1 ELSE 0 END) AS null_segment_count
FROM fact_customer_rfm_sql;

-- 2. Segment summary (preserving empty segments via LEFT JOIN)
SELECT
    segment_code,
    segment_name,
    customer_count,
    total_orders,
    ROUND(net_revenue, 2) AS net_revenue,
    customer_share_pct,
    revenue_share_pct
FROM vw_rfm_segment_summary
ORDER BY segment_priority;

-- 3. Single-order customers
SELECT
    s.segment_name,
    COUNT(*) AS single_order_customers,
    MIN(r.f_score) AS min_f_score,
    MAX(r.f_score) AS max_f_score
FROM fact_customer_rfm_sql r
JOIN dim_rfm_segment s ON r.segment_code = s.segment_code
WHERE r.frequency_orders = 1
GROUP BY s.segment_name
ORDER BY single_order_customers DESC;

-- 4. Bad-row exclusion assertion (must return 0 invalid rows)
SELECT
    SUM(CASE WHEN net_monetary <= 0 THEN 1 ELSE 0 END) AS nonpositive_monetary_customers,
    SUM(CASE WHEN recency_days < 1 THEN 1 ELSE 0 END) AS invalid_recency_customers
FROM fact_customer_rfm_sql;

-- 5. NTILE(5) tie-splitting diagnostic
SELECT
    frequency_orders,
    COUNT(*) AS customer_count,
    MIN(f_score) AS min_f_score,
    MAX(f_score) AS max_f_score,
    COUNT(DISTINCT f_score) AS distinct_f_scores
FROM fact_customer_rfm_sql
GROUP BY frequency_orders
HAVING COUNT(DISTINCT f_score) > 1
ORDER BY frequency_orders;

-- 6. Empty segments in country slice
SELECT
    country_name,
    segment_name,
    customer_count,
    net_revenue
FROM vw_country_segment_revenue
WHERE country_name IN ('Iceland', 'Finland', 'Lebanon')
ORDER BY country_name, segment_priority;
