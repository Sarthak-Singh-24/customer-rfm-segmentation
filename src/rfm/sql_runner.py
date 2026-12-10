"""Local SQLite verification harness mirroring Oracle NTILE(5) RFM logic."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd


SQLITE_DDL_AND_VIEWS = """
DROP VIEW IF EXISTS vw_rfm_segment_summary;
DROP VIEW IF EXISTS vw_country_segment_revenue;
DROP VIEW IF EXISTS vw_rfm_customer_detail;
DROP TABLE IF EXISTS fact_customer_rfm_sql;
DROP TABLE IF EXISTS fact_sales_transactions;
DROP TABLE IF EXISTS dim_customer;
DROP TABLE IF EXISTS dim_product;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_country;
DROP TABLE IF EXISTS dim_rfm_segment;

CREATE TABLE dim_country (
    country_sk INTEGER PRIMARY KEY,
    country_name TEXT NOT NULL UNIQUE,
    region_group TEXT NOT NULL
);

CREATE TABLE dim_date (
    date_sk INTEGER PRIMARY KEY,
    full_date TEXT NOT NULL UNIQUE,
    year_num INTEGER NOT NULL,
    quarter_num INTEGER NOT NULL,
    month_num INTEGER NOT NULL,
    month_name TEXT NOT NULL,
    year_month TEXT NOT NULL,
    week_of_year INTEGER NOT NULL,
    day_of_week INTEGER NOT NULL,
    day_name TEXT NOT NULL,
    is_weekend INTEGER NOT NULL
);

CREATE TABLE dim_product (
    product_sk INTEGER PRIMARY KEY,
    stock_code TEXT NOT NULL UNIQUE,
    product_description TEXT NOT NULL
);

CREATE TABLE dim_rfm_segment (
    segment_code TEXT PRIMARY KEY,
    segment_name TEXT NOT NULL,
    segment_priority INTEGER NOT NULL,
    strategy_action TEXT NOT NULL,
    target_channel TEXT NOT NULL,
    color_hex TEXT NOT NULL
);

CREATE TABLE dim_customer (
    customer_sk INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL UNIQUE,
    primary_country_sk INTEGER NOT NULL REFERENCES dim_country(country_sk),
    primary_country_name TEXT NOT NULL,
    first_order_date TEXT NOT NULL,
    last_order_date TEXT NOT NULL,
    total_orders INTEGER NOT NULL,
    refund_orders INTEGER NOT NULL
);

CREATE TABLE fact_sales_transactions (
    transaction_sk INTEGER PRIMARY KEY,
    invoice_no TEXT NOT NULL,
    customer_sk INTEGER NOT NULL REFERENCES dim_customer(customer_sk),
    product_sk INTEGER NOT NULL REFERENCES dim_product(product_sk),
    date_sk INTEGER NOT NULL REFERENCES dim_date(date_sk),
    country_sk INTEGER NOT NULL REFERENCES dim_country(country_sk),
    is_cancellation INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price REAL NOT NULL,
    line_amount REAL NOT NULL,
    invoice_timestamp TEXT NOT NULL
);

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

CREATE VIEW vw_rfm_customer_detail AS
SELECT
    r.*,
    s.segment_name,
    s.segment_priority,
    s.strategy_action,
    s.target_channel
FROM fact_customer_rfm_sql r
JOIN dim_rfm_segment s ON r.segment_code = s.segment_code;

CREATE VIEW vw_rfm_segment_summary AS
WITH totals AS (
    SELECT
        COUNT(*) AS total_customers,
        COALESCE(SUM(net_monetary), 0.0) AS total_net_revenue
    FROM fact_customer_rfm_sql
)
SELECT
    s.segment_code,
    s.segment_name,
    s.segment_priority,
    COUNT(r.customer_id) AS customer_count,
    COALESCE(SUM(r.frequency_orders), 0) AS total_orders,
    ROUND(COALESCE(SUM(r.gross_revenue), 0.0), 2) AS gross_revenue,
    ROUND(COALESCE(SUM(r.refund_amount), 0.0), 2) AS refund_amount,
    ROUND(COALESCE(SUM(r.net_monetary), 0.0), 2) AS net_revenue,
    ROUND(AVG(r.recency_days), 2) AS avg_recency_days,
    ROUND(AVG(r.frequency_orders), 2) AS avg_frequency,
    ROUND(AVG(r.net_monetary), 2) AS avg_monetary,
    COALESCE(SUM(r.is_single_order), 0) AS single_order_customers,
    COALESCE(SUM(r.has_refund), 0) AS refund_customers,
    ROUND(
        CASE WHEN (SELECT total_customers FROM totals) > 0
             THEN COUNT(r.customer_id) * 100.0 / (SELECT total_customers FROM totals)
             ELSE 0.0 END,
        2
    ) AS customer_share_pct,
    ROUND(
        CASE WHEN ABS((SELECT total_net_revenue FROM totals)) > 1e-9
             THEN COALESCE(SUM(r.net_monetary), 0.0) * 100.0 / (SELECT total_net_revenue FROM totals)
             ELSE 0.0 END,
        2
    ) AS revenue_share_pct,
    ROUND(
        CASE WHEN COALESCE(SUM(r.gross_revenue), 0.0) > 0
             THEN COALESCE(SUM(r.refund_amount), 0.0) * 100.0 / COALESCE(SUM(r.gross_revenue), 0.0)
             ELSE 0.0 END,
        2
    ) AS return_rate_pct
FROM dim_rfm_segment s
LEFT JOIN fact_customer_rfm_sql r ON s.segment_code = r.segment_code
GROUP BY s.segment_code, s.segment_name, s.segment_priority
ORDER BY s.segment_priority;

CREATE VIEW vw_country_segment_revenue AS
SELECT
    co.country_name,
    co.region_group,
    s.segment_code,
    s.segment_name,
    s.segment_priority,
    COUNT(r.customer_id) AS customer_count,
    ROUND(COALESCE(SUM(r.net_monetary), 0.0), 2) AS net_revenue
FROM dim_country co
CROSS JOIN dim_rfm_segment s
LEFT JOIN fact_customer_rfm_sql r
    ON r.primary_country_name = co.country_name
   AND r.segment_code = s.segment_code
GROUP BY co.country_name, co.region_group, s.segment_code, s.segment_name, s.segment_priority;
"""


def verify_sql_parity(
    star_tables: dict[str, pd.DataFrame],
    db_path: Path | str = ":memory:",
) -> dict[str, Any]:
    """Load star schema into SQLite, execute NTILE RFM SQL, and verify parity with Python."""
    if isinstance(db_path, Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path))
    else:
        conn = sqlite3.connect(db_path)

    try:
        # Create empty tables via first part of DDL, load via pandas, then run scoring
        ddl_parts = SQLITE_DDL_AND_VIEWS.split("CREATE TABLE fact_customer_rfm_sql AS")
        conn.executescript(ddl_parts[0])

        load_order = [
            "dim_country",
            "dim_date",
            "dim_product",
            "dim_rfm_segment",
            "dim_customer",
            "fact_sales_transactions",
        ]
        for tbl in load_order:
            star_tables[tbl].to_sql(tbl, conn, if_exists="append", index=False)

        conn.executescript("CREATE TABLE fact_customer_rfm_sql AS" + ddl_parts[1])

        sql_rfm = pd.read_sql_query(
            "SELECT * FROM fact_customer_rfm_sql ORDER BY customer_id", conn
        )
        sql_summary = pd.read_sql_query(
            "SELECT * FROM vw_rfm_segment_summary ORDER BY segment_priority", conn
        )
        empty_country_check = pd.read_sql_query(
            """
            SELECT country_name, SUM(CASE WHEN customer_count = 0 THEN 1 ELSE 0 END) AS empty_segments
            FROM vw_country_segment_revenue
            GROUP BY country_name
            HAVING empty_segments > 0
            ORDER BY empty_segments DESC, country_name
            """,
            conn,
        )

        py_rfm = star_tables["fact_customer_rfm"].sort_values("customer_id").reset_index(drop=True)
        sql_rfm = sql_rfm.sort_values("customer_id").reset_index(drop=True)

        assert len(py_rfm) == len(sql_rfm), f"Row count mismatch: {len(py_rfm)} vs {len(sql_rfm)}"

        compare_cols = [
            "customer_id",
            "recency_days",
            "frequency_orders",
            "refund_orders",
            "r_score",
            "f_score",
            "m_score",
            "rfm_code",
            "segment_code",
        ]
        mismatches = 0
        for col in compare_cols:
            if not (py_rfm[col].astype(str) == sql_rfm[col].astype(str)).all():
                mismatches += int((py_rfm[col].astype(str) != sql_rfm[col].astype(str)).sum())

        max_net_diff = float((py_rfm["net_monetary"] - sql_rfm["net_monetary"]).abs().max())
        max_gross_diff = float((py_rfm["gross_revenue"] - sql_rfm["gross_revenue"]).abs().max())
        max_refund_diff = float((py_rfm["refund_amount"] - sql_rfm["refund_amount"]).abs().max())

        return {
            "customers_checked": int(len(sql_rfm)),
            "exact_score_segment_mismatches": mismatches,
            "max_net_monetary_diff": round(max_net_diff, 6),
            "max_gross_revenue_diff": round(max_gross_diff, 6),
            "max_refund_amount_diff": round(max_refund_diff, 6),
            "populated_segments_in_sql_view": int((sql_summary["customer_count"] > 0).sum()),
            "total_segments_in_sql_view": int(len(sql_summary)),
            "countries_with_empty_segments": int(len(empty_country_check)),
            "sql_segment_summary": sql_summary,
        }
    finally:
        conn.close()
