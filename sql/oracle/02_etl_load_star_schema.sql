-- =============================================================================
-- File: 02_etl_load_star_schema.sql
-- Target: Oracle Database 19c+
-- Purpose: Seed DIM_RFM_SEGMENT, quarantine invalid rows, and load star schema
-- =============================================================================

-- 1. Seed 6 mutually exclusive RFM segments into DIM_RFM_SEGMENT
MERGE INTO dim_rfm_segment tgt
USING (
    SELECT 'CHAMPIONS' AS segment_code, 'Champions' AS segment_name, 1 AS segment_priority,
           'VIP early access, loyalty perks, referral incentives, protect retention' AS strategy_action,
           'Account Manager / VIP Email' AS target_channel, '#0F766E' AS color_hex FROM dual UNION ALL
    SELECT 'LOYAL', 'Loyal Customers', 2,
           'Tiered rewards, cross-sell complementary SKUs, annual bundle offers',
           'Email + Loyalty Portal', '#1D4ED8' FROM dual UNION ALL
    SELECT 'POTENTIAL_LOYALIST', 'Potential Loyalists', 3,
           'Second-order conversion drip, onboarding discount, category recommendations',
           'Lifecycle Email / SMS', '#0284C7' FROM dual UNION ALL
    SELECT 'AT_RISK', 'At Risk', 4,
           'Urgent win-back campaign, personalized incentive, return-friction survey',
           'Direct Win-Back Email', '#D97706' FROM dual UNION ALL
    SELECT 'NEEDS_ATTENTION', 'Needs Attention', 5,
           'Time-bound cart/basket nudge, seasonal catalog reminder',
           'Automated Email', '#6366F1' FROM dual UNION ALL
    SELECT 'HIBERNATING', 'Hibernating', 6,
           'Low-cost seasonal reactivation blast; suppress if unengaged after 2 touches',
           'Batch Suppression / Retargeting', '#64748B' FROM dual
) src
ON (tgt.segment_code = src.segment_code)
WHEN MATCHED THEN
    UPDATE SET
        tgt.segment_name     = src.segment_name,
        tgt.segment_priority = src.segment_priority,
        tgt.strategy_action  = src.strategy_action,
        tgt.target_channel   = src.target_channel,
        tgt.color_hex        = src.color_hex
WHEN NOT MATCHED THEN
    INSERT (segment_code, segment_name, segment_priority, strategy_action, target_channel, color_hex)
    VALUES (src.segment_code, src.segment_name, src.segment_priority, src.strategy_action, src.target_channel, src.color_hex);

-- 2. Quarantine failed staging rows via sequential non-overlapping classification
TRUNCATE TABLE err_data_quality_quarantine;

INSERT INTO err_data_quality_quarantine (
    invoice_no, stock_code, description, quantity, invoice_date,
    unit_price, customer_id, country, quarantine_reason
)
WITH normalized AS (
    SELECT
        TRIM(s.invoice_no) AS invoice_no,
        TRIM(s.stock_code) AS stock_code,
        s.description,
        s.quantity,
        s.invoice_date,
        s.unit_price,
        s.customer_id,
        NVL(TRIM(s.country), 'Unspecified') AS country,
        s.ROWID AS rid
    FROM stg_online_retail_raw s
),
deduplicated_flags AS (
    SELECT
        n.*,
        ROW_NUMBER() OVER (
            PARTITION BY n.invoice_no, n.stock_code, n.description, n.quantity,
                         n.invoice_date, n.unit_price, n.customer_id, n.country
            ORDER BY n.rid
        ) AS dup_rn
    FROM normalized n
),
classified AS (
    SELECT
        d.*,
        CASE
            WHEN d.customer_id IS NULL THEN 'MISSING_CUSTOMER_ID'
            WHEN d.dup_rn > 1 THEN 'EXACT_DUPLICATE_ROW'
            WHEN SUBSTR(UPPER(d.invoice_no), 1, 1) = 'C' OR d.quantity <= 0 THEN 'CANCELLED_OR_NON_POSITIVE_QTY'
            WHEN d.unit_price <= 0 THEN 'NON_POSITIVE_UNIT_PRICE'
            WHEN UPPER(d.stock_code) IN (
                'POST', 'DOT', 'M', 'C2', 'D', 'S', 'BANK CHARGES', 'AMAZONFEE', 'CRUK', 'B'
            ) THEN 'NON_MERCHANDISE_STOCK_CODE'
            ELSE NULL
        END AS quarantine_reason
    FROM deduplicated_flags d
)
SELECT
    invoice_no, stock_code, description, quantity, invoice_date,
    unit_price, customer_id, country, quarantine_reason
FROM classified
WHERE quarantine_reason IS NOT NULL;

-- 3. Load dimensions idempotently using MERGE INTO (strictly clean purchase rows)

-- 3a. DIM_COUNTRY
MERGE INTO dim_country tgt
USING (
    SELECT DISTINCT
        NVL(TRIM(country), 'Unspecified') AS country_name,
        CASE NVL(TRIM(country), 'Unspecified')
            WHEN 'United Kingdom' THEN 'United Kingdom'
            WHEN 'EIRE' THEN 'Western Europe'
            WHEN 'France' THEN 'Western Europe'
            WHEN 'Germany' THEN 'Western Europe'
            WHEN 'Netherlands' THEN 'Western Europe'
            WHEN 'Belgium' THEN 'Western Europe'
            WHEN 'Switzerland' THEN 'Western Europe'
            WHEN 'Austria' THEN 'Western Europe'
            WHEN 'Luxembourg' THEN 'Western Europe'
            WHEN 'Channel Islands' THEN 'Western Europe'
            WHEN 'Spain' THEN 'Southern Europe'
            WHEN 'Portugal' THEN 'Southern Europe'
            WHEN 'Italy' THEN 'Southern Europe'
            WHEN 'Greece' THEN 'Southern Europe'
            WHEN 'Cyprus' THEN 'Southern Europe'
            WHEN 'Malta' THEN 'Southern Europe'
            WHEN 'Denmark' THEN 'Northern Europe'
            WHEN 'Sweden' THEN 'Northern Europe'
            WHEN 'Norway' THEN 'Northern Europe'
            WHEN 'Finland' THEN 'Northern Europe'
            WHEN 'Iceland' THEN 'Northern Europe'
            WHEN 'Poland' THEN 'Eastern Europe'
            WHEN 'Czech Republic' THEN 'Eastern Europe'
            WHEN 'Lithuania' THEN 'Eastern Europe'
            WHEN 'Australia' THEN 'APAC'
            WHEN 'Japan' THEN 'APAC'
            WHEN 'Singapore' THEN 'APAC'
            WHEN 'Hong Kong' THEN 'APAC'
            WHEN 'USA' THEN 'North America'
            WHEN 'Canada' THEN 'North America'
            WHEN 'Brazil' THEN 'South America'
            WHEN 'Israel' THEN 'Middle East & Africa'
            WHEN 'United Arab Emirates' THEN 'Middle East & Africa'
            WHEN 'Bahrain' THEN 'Middle East & Africa'
            WHEN 'Lebanon' THEN 'Middle East & Africa'
            WHEN 'Saudi Arabia' THEN 'Middle East & Africa'
            WHEN 'RSA' THEN 'Middle East & Africa'
            WHEN 'European Community' THEN 'Other Europe'
            ELSE 'Other'
        END AS region_group
    FROM stg_online_retail_raw
    WHERE customer_id IS NOT NULL
      AND SUBSTR(UPPER(TRIM(invoice_no)), 1, 1) <> 'C'
      AND quantity > 0
      AND unit_price > 0
      AND UPPER(TRIM(stock_code)) NOT IN ('POST', 'DOT', 'M', 'C2', 'D', 'S', 'BANK CHARGES', 'AMAZONFEE', 'CRUK', 'B')
) src
ON (tgt.country_name = src.country_name)
WHEN NOT MATCHED THEN
    INSERT (country_name, region_group)
    VALUES (src.country_name, src.region_group);

-- 3b. DIM_DATE
MERGE INTO dim_date tgt
USING (
    SELECT DISTINCT
        TO_NUMBER(TO_CHAR(TRUNC(invoice_date), 'YYYYMMDD')) AS date_sk,
        TRUNC(invoice_date) AS full_date,
        EXTRACT(YEAR FROM invoice_date) AS year_num,
        TO_NUMBER(TO_CHAR(invoice_date, 'Q')) AS quarter_num,
        EXTRACT(MONTH FROM invoice_date) AS month_num,
        TO_CHAR(invoice_date, 'Mon', 'NLS_DATE_LANGUAGE=ENGLISH') AS month_name,
        TO_CHAR(invoice_date, 'YYYY-MM') AS year_month,
        TO_NUMBER(TO_CHAR(invoice_date, 'IW')) AS week_of_year,
        TO_NUMBER(TO_CHAR(invoice_date, 'D')) AS day_of_week,
        TO_CHAR(invoice_date, 'Dy', 'NLS_DATE_LANGUAGE=ENGLISH') AS day_name,
        CASE WHEN TO_CHAR(invoice_date, 'DY', 'NLS_DATE_LANGUAGE=ENGLISH') IN ('SAT', 'SUN') THEN 1 ELSE 0 END AS is_weekend
    FROM stg_online_retail_raw
    WHERE customer_id IS NOT NULL
      AND SUBSTR(UPPER(TRIM(invoice_no)), 1, 1) <> 'C'
      AND quantity > 0
      AND unit_price > 0
      AND UPPER(TRIM(stock_code)) NOT IN ('POST', 'DOT', 'M', 'C2', 'D', 'S', 'BANK CHARGES', 'AMAZONFEE', 'CRUK', 'B')
) src
ON (tgt.date_sk = src.date_sk)
WHEN NOT MATCHED THEN
    INSERT (
        date_sk, full_date, year_num, quarter_num, month_num, month_name,
        year_month, week_of_year, day_of_week, day_name, is_weekend
    )
    VALUES (
        src.date_sk, src.full_date, src.year_num, src.quarter_num, src.month_num, src.month_name,
        src.year_month, src.week_of_year, src.day_of_week, src.day_name, src.is_weekend
    );

-- 3c. DIM_PRODUCT (canonical most-frequent description per StockCode)
MERGE INTO dim_product tgt
USING (
    SELECT stock_code, product_description
    FROM (
        WITH dedup_prod AS (
            SELECT
                TRIM(invoice_no) AS invoice_no,
                TRIM(stock_code) AS stock_code,
                REGEXP_REPLACE(TRIM(NVL(description, 'UNKNOWN_ITEM')), '\s+', ' ') AS product_description,
                ROW_NUMBER() OVER (
                    PARTITION BY TRIM(invoice_no), TRIM(stock_code), description, quantity,
                                 invoice_date, unit_price, customer_id, NVL(TRIM(country), 'Unspecified')
                    ORDER BY ROWID
                ) AS dup_rn
            FROM stg_online_retail_raw
            WHERE customer_id IS NOT NULL
              AND SUBSTR(UPPER(TRIM(invoice_no)), 1, 1) <> 'C'
              AND quantity > 0
              AND unit_price > 0
              AND UPPER(TRIM(stock_code)) NOT IN ('POST', 'DOT', 'M', 'C2', 'D', 'S', 'BANK CHARGES', 'AMAZONFEE', 'CRUK', 'B')
        )
        SELECT
            stock_code,
            product_description,
            ROW_NUMBER() OVER (
                PARTITION BY stock_code
                ORDER BY COUNT(*) DESC, product_description ASC
            ) AS rn
        FROM dedup_prod
        WHERE dup_rn = 1
        GROUP BY stock_code, product_description
    )
    WHERE rn = 1
) src
ON (tgt.stock_code = src.stock_code)
WHEN MATCHED THEN
    UPDATE SET tgt.product_description = src.product_description
WHEN NOT MATCHED THEN
    INSERT (stock_code, product_description)
    VALUES (src.stock_code, src.product_description);

-- 3d. DIM_CUSTOMER (1 row per CustomerID; deterministic primary country)
MERGE INTO dim_customer tgt
USING (
    SELECT * FROM (
    WITH dedup_clean AS (
        SELECT
            TRIM(invoice_no) AS invoice_no,
            TRIM(stock_code) AS stock_code,
            quantity,
            invoice_date,
            unit_price,
            customer_id,
            NVL(TRIM(country), 'Unspecified') AS country_name,
            ROW_NUMBER() OVER (
                PARTITION BY TRIM(invoice_no), TRIM(stock_code), description, quantity,
                             invoice_date, unit_price, customer_id, NVL(TRIM(country), 'Unspecified')
                ORDER BY ROWID
            ) AS dup_rn
        FROM stg_online_retail_raw
        WHERE customer_id IS NOT NULL
          AND SUBSTR(UPPER(TRIM(invoice_no)), 1, 1) <> 'C'
          AND quantity > 0
          AND unit_price > 0
          AND UPPER(TRIM(stock_code)) NOT IN ('POST', 'DOT', 'M', 'C2', 'D', 'S', 'BANK CHARGES', 'AMAZONFEE', 'CRUK', 'B')
    ),
    cust_country_rank AS (
        SELECT
            customer_id,
            country_name,
            ROW_NUMBER() OVER (
                PARTITION BY customer_id
                ORDER BY COUNT(DISTINCT invoice_no) DESC, MAX(invoice_date) DESC, country_name ASC
            ) AS rn
        FROM dedup_clean
        WHERE dup_rn = 1
        GROUP BY customer_id, country_name
    ),
    cust_dates AS (
        SELECT
            customer_id,
            MIN(invoice_date) AS first_order_date,
            MAX(invoice_date) AS last_order_date,
            COUNT(DISTINCT invoice_no) AS total_orders,
            0 AS refund_orders
        FROM dedup_clean
        WHERE dup_rn = 1
        GROUP BY customer_id
    )
    SELECT
        cd.customer_id,
        co.country_sk AS primary_country_sk,
        ccr.country_name AS primary_country_name,
        cd.first_order_date,
        cd.last_order_date,
        cd.total_orders,
        cd.refund_orders
    FROM cust_dates cd
    JOIN cust_country_rank ccr ON cd.customer_id = ccr.customer_id AND ccr.rn = 1
    JOIN dim_country co ON ccr.country_name = co.country_name
    )
) src
ON (tgt.customer_id = src.customer_id)
WHEN MATCHED THEN
    UPDATE SET
        tgt.primary_country_sk   = src.primary_country_sk,
        tgt.primary_country_name = src.primary_country_name,
        tgt.first_order_date     = src.first_order_date,
        tgt.last_order_date      = src.last_order_date,
        tgt.total_orders         = src.total_orders,
        tgt.refund_orders        = src.refund_orders
WHEN NOT MATCHED THEN
    INSERT (
        customer_id, primary_country_sk, primary_country_name,
        first_order_date, last_order_date, total_orders, refund_orders
    )
    VALUES (
        src.customer_id, src.primary_country_sk, src.primary_country_name,
        src.first_order_date, src.last_order_date, src.total_orders, src.refund_orders
    );

-- 4. Load FACT_SALES_TRANSACTIONS (strictly positive merchandise purchase lines)
TRUNCATE TABLE fact_sales_transactions;

INSERT INTO fact_sales_transactions (
    invoice_no, customer_sk, product_sk, date_sk, country_sk,
    is_cancellation, quantity, unit_price, line_amount, invoice_timestamp
)
WITH dedup_clean AS (
    SELECT
        TRIM(invoice_no) AS invoice_no,
        TRIM(stock_code) AS stock_code,
        quantity,
        invoice_date,
        unit_price,
        customer_id,
        NVL(TRIM(country), 'Unspecified') AS country_name,
        ROW_NUMBER() OVER (
            PARTITION BY TRIM(invoice_no), TRIM(stock_code), description, quantity,
                         invoice_date, unit_price, customer_id, NVL(TRIM(country), 'Unspecified')
            ORDER BY ROWID
        ) AS dup_rn
    FROM stg_online_retail_raw
    WHERE customer_id IS NOT NULL
      AND SUBSTR(UPPER(TRIM(invoice_no)), 1, 1) <> 'C'
      AND quantity > 0
      AND unit_price > 0
      AND UPPER(TRIM(stock_code)) NOT IN ('POST', 'DOT', 'M', 'C2', 'D', 'S', 'BANK CHARGES', 'AMAZONFEE', 'CRUK', 'B')
)
SELECT
    d.invoice_no,
    cu.customer_sk,
    pr.product_sk,
    TO_NUMBER(TO_CHAR(TRUNC(d.invoice_date), 'YYYYMMDD')) AS date_sk,
    co.country_sk,
    0 AS is_cancellation,
    d.quantity,
    ROUND(d.unit_price, 4) AS unit_price,
    ROUND(d.quantity * d.unit_price, 2) AS line_amount,
    d.invoice_date AS invoice_timestamp
FROM dedup_clean d
JOIN dim_customer cu ON d.customer_id = cu.customer_id
JOIN dim_product  pr ON d.stock_code  = pr.stock_code
JOIN dim_country  co ON d.country_name = co.country_name
WHERE d.dup_rn = 1;

COMMIT;
