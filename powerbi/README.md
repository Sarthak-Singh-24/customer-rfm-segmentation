# Power BI Dashboard Build Guide

This directory contains the Power Query M ingestion scripts, DAX measure library, custom JSON theme, and report layout specifications for the Power BI semantic model.

> **Platform Note:** Power BI Desktop runs natively on Windows. On macOS, semantic model artifacts are versioned here as code (`power_query_m.m`, `dax_measures.dax`, `theme_retail_rfm.json`), alongside interactive previews at [`dashboard/index.html`](../dashboard/index.html) and [`dashboard/app.py`](../dashboard/app.py). Follow the steps below on Windows Power BI Desktop to assemble and save `powerbi/customer_rfm_dashboard.pbix`.

## Step-by-Step Assembly in Power BI Desktop (Windows)

1. **Create the `DataFolderPath` Parameter & Load All 7 Star-Schema Tables**
   - Open Power BI Desktop -> **Transform data** (Power Query Editor) -> **Manage Parameters -> New Parameter**.
   - Name: `DataFolderPath`, Type: `Text`, Current Value: local path to your cloned repo's `data/processed/star_schema` directory.
   - For each of the 7 tables in [`power_query_m.m`](power_query_m.m), choose **New Source -> Blank Query -> Advanced Editor**, paste the M block, and rename the query exactly to:
     - `DIM_COUNTRY`, `DIM_DATE`, `DIM_PRODUCT`, `DIM_RFM_SEGMENT`, `DIM_CUSTOMER`, `FACT_SALES_TRANSACTIONS`, `FACT_CUSTOMER_RFM`.
   - Click **Close & Apply**.

2. **Configure 1-to-Many Single-Direction Relationships (Model View)**
   - Create strictly **`1:*` (One-to-Many)** relationships with **Cross filter direction = Single**:
     - `DIM_COUNTRY[country_sk]` (`1`) -> `DIM_CUSTOMER[primary_country_sk]` (`*`, Single, Active)
     - `DIM_CUSTOMER[customer_sk]` (`1`) -> `FACT_SALES_TRANSACTIONS[customer_sk]` (`*`, Single, Active)
     - `DIM_CUSTOMER[customer_sk]` (`1`) -> `FACT_CUSTOMER_RFM[customer_sk]` (`*`, Single, Active)
     - `DIM_RFM_SEGMENT[segment_code]` (`1`) -> `FACT_CUSTOMER_RFM[segment_code]` (`*`, Single, Active)
     - `DIM_DATE[date_sk]` (`1`) -> `FACT_SALES_TRANSACTIONS[date_sk]` (`*`, Single, Active)
     - `DIM_PRODUCT[product_sk]` (`1`) -> `FACT_SALES_TRANSACTIONS[product_sk]` (`*`, Single, Active)
   - Leave any relationship from `DIM_COUNTRY[country_sk]` -> `FACT_SALES_TRANSACTIONS[country_sk]` **Inactive** (or omit) to prevent circular filter paths. Never use `Both` or `1:1`.
   - Right-click `DIM_DATE` -> **Mark as date table** -> select `DIM_DATE[full_date]`.

3. **Configure Segment Sort Order & Hide Surrogate Keys**
   - Select `DIM_RFM_SEGMENT[segment_name]` -> **Column tools -> Sort by column -> `segment_priority`**.
   - Hide technical surrogate keys (`*_sk`) from Report View.

4. **Apply Theme, Add DAX Measures & Set GBP / Percentage Formats**
   - **View -> Themes -> Browse for themes** -> select [`theme_retail_rfm.json`](theme_retail_rfm.json).
   - Create a `_Measures` table (**Home -> Enter data**) and add each measure from [`dax_measures.dax`](dax_measures.dax).
   - Set format strings explicitly: currency measures to **`£#,##0.00`** (`£#,##0` on KPI cards) and percentages to **`0.0%`**.
   - Verify unfiltered baseline totals match: **`4,334` customers**, **`18,402` completed orders**, and **`£8,737,227.64` revenue**.

5. **Build Pages & Save `.pbix`**
   - Build Pages 1–3 and the `Customer Detail` drill-through page per [`dashboard_spec.md`](dashboard_spec.md).
   - Save the final report as **`powerbi/customer_rfm_dashboard.pbix`**.
