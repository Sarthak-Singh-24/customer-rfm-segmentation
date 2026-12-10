-- =============================================================================
-- File: 02_load_online_retail.ctl
-- Utility: Oracle SQL*Loader (sqlldr)
-- Usage:
--   sqlldr userid=<user>/<password>@<tns_alias> \
--          control=sql/oracle/02_load_online_retail.ctl \
--          data=data/raw/online_retail_raw.csv \
--          log=logs/online_retail_load.log \
--          bad=logs/online_retail_load.bad
-- =============================================================================
OPTIONS (SKIP=1, DIRECT=TRUE, ERRORS=1000, ROWS=50000)
LOAD DATA
CHARACTERSET UTF8
INFILE 'data/raw/online_retail_raw.csv'
BADFILE 'logs/online_retail_load.bad'
DISCARDFILE 'logs/online_retail_load.dsc'
TRUNCATE
INTO TABLE stg_online_retail_raw
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    invoice_no      CHAR(20) "TRIM(:invoice_no)",
    stock_code      CHAR(30) "TRIM(:stock_code)",
    description     CHAR(255) "TRIM(:description)",
    quantity        INTEGER EXTERNAL,
    invoice_date    TIMESTAMP "YYYY-MM-DD HH24:MI:SS",
    unit_price      DECIMAL EXTERNAL,
    customer_id     INTEGER EXTERNAL NULLIF customer_id=BLANKS,
    country         CHAR(80) "NVL(TRIM(:country), 'Unspecified')"
)
