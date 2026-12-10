-- =============================================================================
-- File: 03_rfm_ntile_scoring.sql
-- Target: Oracle Database 19c+
-- Purpose: Compute customer RFM aggregates and NTILE(5) scores into FACT_CUSTOMER_RFM
-- =============================================================================

MERGE INTO fact_customer_rfm tgt
USING (
    SELECT * FROM (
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
          AND f.is_cancellation = 0
          AND SUBSTR(UPPER(TRIM(f.invoice_no)), 1, 1) <> 'C'
          AND f.quantity > 0
          AND f.unit_price > 0
          AND UPPER(TRIM(p.stock_code)) NOT IN (
              'POST', 'DOT', 'M', 'C2', 'D', 'S', 'BANK CHARGES', 'AMAZONFEE', 'CRUK', 'B'
          )
    ),
    snapshot_ctx AS (
        SELECT TRUNC(MAX(full_date)) + 1 AS snapshot_date
        FROM clean_lines
    ),
    customer_metrics AS (
        SELECT
            (SELECT snapshot_date FROM snapshot_ctx) AS snapshot_date,
            cl.customer_sk,
            cl.customer_id,
            cl.primary_country_name,
            TRUNC((SELECT snapshot_date FROM snapshot_ctx)) - TRUNC(MAX(cl.full_date)) AS recency_days,
            COUNT(DISTINCT cl.invoice_no) AS frequency_orders,
            0 AS refund_orders,
            ROUND(SUM(cl.line_amount), 2) AS gross_revenue,
            0 AS refund_amount,
            ROUND(SUM(cl.line_amount), 2) AS net_monetary
        FROM clean_lines cl
        GROUP BY cl.customer_sk, cl.customer_id, cl.primary_country_name
    ),
    scored AS (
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
            ROUND(gross_revenue / NULLIF(frequency_orders, 0), 2) AS avg_order_value,
            -- Deterministic secondary sort on customer_id ASC guarantees SQL/Python NTILE(5) parity
            NTILE(5) OVER (ORDER BY recency_days DESC, customer_id ASC)     AS r_score,
            NTILE(5) OVER (ORDER BY frequency_orders ASC, customer_id ASC) AS f_score,
            NTILE(5) OVER (ORDER BY net_monetary ASC, customer_id ASC)     AS m_score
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
        TO_CHAR(r_score) || TO_CHAR(f_score) || TO_CHAR(m_score) AS rfm_code,
        ROUND((r_score + f_score + m_score) / 3, 2) AS rfm_composite,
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
    FROM scored
    )
) src
ON (tgt.snapshot_date = src.snapshot_date AND tgt.customer_sk = src.customer_sk)
WHEN MATCHED THEN
    UPDATE SET
        tgt.recency_days        = src.recency_days,
        tgt.frequency_orders    = src.frequency_orders,
        tgt.refund_orders       = src.refund_orders,
        tgt.gross_revenue       = src.gross_revenue,
        tgt.refund_amount       = src.refund_amount,
        tgt.net_monetary        = src.net_monetary,
        tgt.avg_order_value     = src.avg_order_value,
        tgt.r_score             = src.r_score,
        tgt.f_score             = src.f_score,
        tgt.m_score             = src.m_score,
        tgt.rfm_code            = src.rfm_code,
        tgt.rfm_composite       = src.rfm_composite,
        tgt.segment_code        = src.segment_code,
        tgt.is_single_order     = src.is_single_order,
        tgt.has_refund          = src.has_refund,
        tgt.is_net_nonpositive  = src.is_net_nonpositive
WHEN NOT MATCHED THEN
    INSERT (
        snapshot_date, customer_sk, customer_id, primary_country_name,
        recency_days, frequency_orders, refund_orders, gross_revenue, refund_amount,
        net_monetary, avg_order_value, r_score, f_score, m_score, rfm_code,
        rfm_composite, segment_code, is_single_order, has_refund, is_net_nonpositive
    )
    VALUES (
        src.snapshot_date, src.customer_sk, src.customer_id, src.primary_country_name,
        src.recency_days, src.frequency_orders, src.refund_orders, src.gross_revenue, src.refund_amount,
        src.net_monetary, src.avg_order_value, src.r_score, src.f_score, src.m_score, src.rfm_code,
        src.rfm_composite, src.segment_code, src.is_single_order, src.has_refund, src.is_net_nonpositive
    );

COMMIT;
