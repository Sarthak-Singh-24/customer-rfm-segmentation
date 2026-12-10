-- =============================================================================
-- File: 05_verification_queries.sql
-- Target: Oracle Database 19c+
-- Purpose: Test cases (single-order, refunds, NTILE ties, empty segments) + 20-customer audit
-- =============================================================================

-- TEST 1: Completeness & segment coverage (every customer assigned; >= 4 populated segments)
SELECT
    COUNT(*) AS total_customers,
    COUNT(DISTINCT segment_code) AS populated_segments,
    SUM(CASE WHEN segment_code IS NULL THEN 1 ELSE 0 END) AS null_segment_count
FROM fact_customer_rfm;

-- TEST 2: Single-order customer verification
SELECT
    s.segment_name,
    COUNT(*) AS single_order_customers,
    MIN(r.f_score) AS min_f_score,
    MAX(r.f_score) AS max_f_score,
    ROUND(SUM(r.net_monetary), 2) AS net_revenue
FROM fact_customer_rfm r
JOIN dim_rfm_segment s ON r.segment_code = s.segment_code
WHERE r.is_single_order = 1
GROUP BY s.segment_name
ORDER BY single_order_customers DESC;

-- TEST 3: Refund and net-nonpositive customer verification
SELECT
    r.customer_id,
    r.frequency_orders,
    r.refund_orders,
    r.gross_revenue,
    r.refund_amount,
    r.net_monetary,
    r.rfm_code,
    r.segment_code
FROM fact_customer_rfm r
WHERE r.is_net_nonpositive = 1
ORDER BY r.gross_revenue DESC;

-- TEST 4: NTILE(5) tie-boundary audit (inspecting metrics spanning >1 NTILE bucket)
SELECT
    frequency_orders,
    COUNT(*) AS customer_count,
    MIN(f_score) AS min_f_score,
    MAX(f_score) AS max_f_score,
    COUNT(DISTINCT f_score) AS distinct_f_scores
FROM fact_customer_rfm
GROUP BY frequency_orders
HAVING COUNT(DISTINCT f_score) > 1
ORDER BY frequency_orders;

-- TEST 5: Empty-segment preservation check (smaller markets with 0 customers in some segments)
SELECT
    country_name,
    segment_name,
    customer_count,
    net_revenue
FROM vw_country_segment_revenue
WHERE country_name IN ('Iceland', 'Finland', 'Lebanon', 'United Kingdom')
ORDER BY country_name, segment_priority;

-- TEST 6: 20-customer manual audit cohort reconciliation
SELECT
    customer_id,
    primary_country_name,
    recency_days,
    frequency_orders,
    refund_orders,
    gross_revenue,
    refund_amount,
    net_monetary,
    r_score,
    f_score,
    m_score,
    rfm_code,
    segment_code
FROM fact_customer_rfm
WHERE customer_id IN (
    18102, 12931, 12791, 15992, 12346,
    17548, 15749, 12435, 16546, 12438,
    18172, 16029, 15195, 12357, 12590,
    12347, 12349, 12348, 12367, 12350
)
ORDER BY customer_id;
