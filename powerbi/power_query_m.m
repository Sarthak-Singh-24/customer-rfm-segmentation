// =============================================================================
// Power Query M Scripts — Retail RFM Star Schema (7 Tables)
// Set the DataFolderPath parameter once to your local data/processed/star_schema directory.
// =============================================================================

// Parameter: DataFolderPath (update to your local repo's data/processed/star_schema folder)
"data/processed/star_schema" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]

// 1. DIM_COUNTRY
let
    Sep = if Text.Contains(DataFolderPath, "\") then "\" else "/",
    BasePath = Text.TrimEnd(DataFolderPath, {"\", "/"}) & Sep,
    Source = Csv.Document(File.Contents(BasePath & "dim_country.csv"), [Delimiter=",", Columns=3, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"country_sk", Int64.Type},
        {"country_name", type text},
        {"region_group", type text}
    })
in
    Typed

// 2. DIM_DATE
let
    Sep = if Text.Contains(DataFolderPath, "\") then "\" else "/",
    BasePath = Text.TrimEnd(DataFolderPath, {"\", "/"}) & Sep,
    Source = Csv.Document(File.Contents(BasePath & "dim_date.csv"), [Delimiter=",", Columns=11, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"date_sk", Int64.Type},
        {"full_date", type date},
        {"year_num", Int64.Type},
        {"quarter_num", Int64.Type},
        {"month_num", Int64.Type},
        {"month_name", type text},
        {"year_month", type text},
        {"week_of_year", Int64.Type},
        {"day_of_week", Int64.Type},
        {"day_name", type text},
        {"is_weekend", Int64.Type}
    })
in
    Typed

// 3. DIM_PRODUCT
let
    Sep = if Text.Contains(DataFolderPath, "\") then "\" else "/",
    BasePath = Text.TrimEnd(DataFolderPath, {"\", "/"}) & Sep,
    Source = Csv.Document(File.Contents(BasePath & "dim_product.csv"), [Delimiter=",", Columns=3, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"product_sk", Int64.Type},
        {"stock_code", type text},
        {"product_description", type text}
    })
in
    Typed

// 4. DIM_RFM_SEGMENT
let
    Sep = if Text.Contains(DataFolderPath, "\") then "\" else "/",
    BasePath = Text.TrimEnd(DataFolderPath, {"\", "/"}) & Sep,
    Source = Csv.Document(File.Contents(BasePath & "dim_rfm_segment.csv"), [Delimiter=",", Columns=6, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"segment_code", type text},
        {"segment_name", type text},
        {"segment_priority", Int64.Type},
        {"strategy_action", type text},
        {"target_channel", type text},
        {"color_hex", type text}
    })
in
    Typed

// 5. DIM_CUSTOMER
let
    Sep = if Text.Contains(DataFolderPath, "\") then "\" else "/",
    BasePath = Text.TrimEnd(DataFolderPath, {"\", "/"}) & Sep,
    Source = Csv.Document(File.Contents(BasePath & "dim_customer.csv"), [Delimiter=",", Columns=8, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"customer_sk", Int64.Type},
        {"customer_id", Int64.Type},
        {"primary_country_sk", Int64.Type},
        {"primary_country_name", type text},
        {"first_order_date", type datetime},
        {"last_order_date", type datetime},
        {"total_orders", Int64.Type},
        {"refund_orders", Int64.Type}
    })
in
    Typed

// 6. FACT_SALES_TRANSACTIONS
let
    Sep = if Text.Contains(DataFolderPath, "\") then "\" else "/",
    BasePath = Text.TrimEnd(DataFolderPath, {"\", "/"}) & Sep,
    Source = Csv.Document(File.Contents(BasePath & "fact_sales_transactions.csv"), [Delimiter=",", Columns=11, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"transaction_sk", Int64.Type},
        {"invoice_no", type text},
        {"customer_sk", Int64.Type},
        {"product_sk", Int64.Type},
        {"date_sk", Int64.Type},
        {"country_sk", Int64.Type},
        {"is_cancellation", Int64.Type},
        {"quantity", Int64.Type},
        {"unit_price", Currency.Type},
        {"line_amount", Currency.Type},
        {"invoice_timestamp", type datetime}
    })
in
    Typed

// 7. FACT_CUSTOMER_RFM
let
    Sep = if Text.Contains(DataFolderPath, "\") then "\" else "/",
    BasePath = Text.TrimEnd(DataFolderPath, {"\", "/"}) & Sep,
    Source = Csv.Document(File.Contents(BasePath & "fact_customer_rfm.csv"), [Delimiter=",", Columns=21, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"snapshot_date", type date},
        {"customer_sk", Int64.Type},
        {"customer_id", Int64.Type},
        {"primary_country_name", type text},
        {"recency_days", Int64.Type},
        {"frequency_orders", Int64.Type},
        {"refund_orders", Int64.Type},
        {"gross_revenue", Currency.Type},
        {"refund_amount", Currency.Type},
        {"net_monetary", Currency.Type},
        {"avg_order_value", Currency.Type},
        {"r_score", Int64.Type},
        {"f_score", Int64.Type},
        {"m_score", Int64.Type},
        {"rfm_code", type text},
        {"rfm_composite", type number},
        {"segment_code", type text},
        {"segment_name", type text},
        {"is_single_order", Int64.Type},
        {"has_refund", Int64.Type},
        {"is_net_nonpositive", Int64.Type}
    })
in
    Typed
