"""Data loading, quality cleaning, quarantine tracking, and star-schema construction."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from rfm.config import (
    COUNTRY_REGION_MAP,
    NON_MERCHANDISE_STOCK_CODES,
    RFM_SEGMENTS,
)


@dataclass
class CleaningResult:
    clean_transactions: pd.DataFrame
    quarantine_transactions: pd.DataFrame
    dq_summary: dict[str, Any]


def load_raw_transactions(path: Path) -> pd.DataFrame:
    """Load raw Online Retail transactions from CSV or Excel with explicit key dtypes."""
    suffix = path.suffix.lower()
    dtype_map = {"InvoiceNo": str, "StockCode": str}
    if suffix == ".csv":
        df = pd.read_csv(path, dtype=dtype_map)
    elif suffix in {".xlsx", ".xls"}:
        df = pd.read_excel(path, dtype=dtype_map)
    else:
        raise ValueError(f"Unsupported raw input format: {suffix}")

    df["InvoiceNo"] = df["InvoiceNo"].astype(str).str.strip()
    df["StockCode"] = df["StockCode"].astype(str).str.strip()
    df["Country"] = df["Country"].fillna("Unspecified").astype(str).str.strip()
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
    return df


def _quarantine_slice(
    df: pd.DataFrame, mask: pd.Series, reason: str
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split df into quarantined rows (tagged with reason) and remaining rows."""
    q = df.loc[mask].copy()
    q["quarantine_reason"] = reason
    rem = df.loc[~mask].copy()
    return q, rem


def clean_transactions(
    raw_df: pd.DataFrame,
    non_merch_codes: frozenset[str] = NON_MERCHANDISE_STOCK_CODES,
) -> CleaningResult:
    """Clean raw retail lines using a sequential, non-overlapping quality funnel."""
    working = raw_df.copy()
    working["InvoiceNo"] = working["InvoiceNo"].fillna("").astype(str).str.strip()
    working["StockCode"] = working["StockCode"].fillna("").astype(str).str.strip()
    working["Country"] = working["Country"].fillna("Unspecified").astype(str).str.strip()
    working["InvoiceDate"] = pd.to_datetime(working["InvoiceDate"])
    working["line_amount_raw"] = working["Quantity"] * working["UnitPrice"]

    raw_rows = int(len(working))
    raw_gross_amount = float(working.loc[working["line_amount_raw"] > 0, "line_amount_raw"].sum())
    raw_neg_amount = float(working.loc[working["line_amount_raw"] < 0, "line_amount_raw"].sum())

    quarantine_parts: list[pd.DataFrame] = []
    funnel: list[dict[str, Any]] = []

    # Step 1: Missing or blank CustomerID (guest / unattributed POS lines cannot enter customer RFM)
    cust_numeric = pd.to_numeric(working["CustomerID"], errors="coerce")
    q1, working = _quarantine_slice(
        working, cust_numeric.isna(), "MISSING_CUSTOMER_ID"
    )
    quarantine_parts.append(q1)
    funnel.append(
        {
            "step": "1_missing_customer_id",
            "removed_rows": int(len(q1)),
            "remaining_rows": int(len(working)),
            "removed_amount": round(float(q1["line_amount_raw"].sum()), 2),
        }
    )

    working["CustomerID"] = cust_numeric.loc[working.index].astype("int64")

    # Step 2: Exact duplicate rows
    dup_mask = working.duplicated(
        subset=[
            "InvoiceNo",
            "StockCode",
            "Description",
            "Quantity",
            "InvoiceDate",
            "UnitPrice",
            "CustomerID",
            "Country",
        ],
        keep="first",
    )
    q2, working = _quarantine_slice(working, dup_mask, "EXACT_DUPLICATE_ROW")
    quarantine_parts.append(q2)
    funnel.append(
        {
            "step": "2_exact_duplicates",
            "removed_rows": int(len(q2)),
            "remaining_rows": int(len(working)),
            "removed_amount": round(float(q2["line_amount_raw"].sum()), 2),
        }
    )

    # Step 3: Cancelled invoices (InvoiceNo starting with 'C') or non-positive Quantity
    cancel_or_bad_qty_mask = working["InvoiceNo"].str.upper().str.startswith("C") | (
        working["Quantity"] <= 0
    )
    q3, working = _quarantine_slice(
        working, cancel_or_bad_qty_mask, "CANCELLED_OR_NON_POSITIVE_QTY"
    )
    quarantine_parts.append(q3)
    funnel.append(
        {
            "step": "3_cancelled_or_non_positive_qty",
            "removed_rows": int(len(q3)),
            "remaining_rows": int(len(working)),
            "removed_amount": round(float(q3["line_amount_raw"].sum()), 2),
        }
    )

    # Step 4: Zero or negative UnitPrice
    q4, working = _quarantine_slice(
        working, working["UnitPrice"] <= 0, "NON_POSITIVE_UNIT_PRICE"
    )
    quarantine_parts.append(q4)
    funnel.append(
        {
            "step": "4_non_positive_unit_price",
            "removed_rows": int(len(q4)),
            "remaining_rows": int(len(working)),
            "removed_amount": round(float(q4["line_amount_raw"].sum()), 2),
        }
    )

    # Step 5: Non-merchandise service / postage / fee / discount codes
    q5, working = _quarantine_slice(
        working,
        working["StockCode"].str.upper().isin(non_merch_codes),
        "NON_MERCHANDISE_STOCK_CODE",
    )
    quarantine_parts.append(q5)
    funnel.append(
        {
            "step": "5_non_merchandise_codes",
            "removed_rows": int(len(q5)),
            "remaining_rows": int(len(working)),
            "removed_amount": round(float(q5["line_amount_raw"].sum()), 2),
        }
    )

    working["is_cancellation"] = False

    # Clean derived fields
    working["Description"] = (
        working["Description"]
        .fillna("UNKNOWN_ITEM")
        .astype(str)
        .str.strip()
        .str.replace(r"\s+", " ", regex=True)
    )
    working["line_amount"] = (working["Quantity"] * working["UnitPrice"]).round(2)
    working["invoice_date_only"] = working["InvoiceDate"].dt.normalize()
    working = working.sort_values(
        ["InvoiceDate", "InvoiceNo", "CustomerID", "StockCode"], kind="mergesort"
    ).reset_index(drop=True)

    quarantine_df = (
        pd.concat(quarantine_parts, ignore_index=True) if quarantine_parts else pd.DataFrame()
    )

    clean_gross = float(working.loc[~working["is_cancellation"], "line_amount"].sum())
    clean_refunds = float(-working.loc[working["is_cancellation"], "line_amount"].sum())
    clean_net = float(working["line_amount"].sum())

    dq_summary: dict[str, Any] = {
        "raw_rows": raw_rows,
        "raw_gross_amount": round(raw_gross_amount, 2),
        "raw_negative_amount": round(raw_neg_amount, 2),
        "clean_rows": int(len(working)),
        "quarantined_rows": int(len(quarantine_df)),
        "retention_rate_pct": round(len(working) / raw_rows * 100, 2) if raw_rows else 0.0,
        "unique_customers": int(working["CustomerID"].nunique()),
        "unique_positive_invoices": int(
            working.loc[~working["is_cancellation"], "InvoiceNo"].nunique()
        ),
        "unique_cancellation_invoices": int(
            working.loc[working["is_cancellation"], "InvoiceNo"].nunique()
        ),
        "cancellation_line_count": int(working["is_cancellation"].sum()),
        "unique_products": int(working["StockCode"].nunique()),
        "unique_countries": int(working["Country"].nunique()),
        "min_invoice_timestamp": working["InvoiceDate"].min().isoformat(),
        "max_invoice_timestamp": working["InvoiceDate"].max().isoformat(),
        "clean_gross_revenue": round(clean_gross, 2) + 0.0,
        "clean_refund_amount": round(clean_refunds, 2) + 0.0,
        "clean_net_revenue": round(clean_net, 2) + 0.0,
        "funnel": funnel,
    }

    return CleaningResult(
        clean_transactions=working,
        quarantine_transactions=quarantine_df,
        dq_summary=dq_summary,
    )


def build_star_schema(
    clean_df: pd.DataFrame, rfm_df: pd.DataFrame
) -> dict[str, pd.DataFrame]:
    """Construct normalized star-schema dimension and fact tables."""
    # 1. DIM_COUNTRY
    countries = sorted(clean_df["Country"].unique())
    dim_country = pd.DataFrame(
        {
            "country_sk": np.arange(1, len(countries) + 1, dtype="int64"),
            "country_name": countries,
            "region_group": [COUNTRY_REGION_MAP.get(c, "Other") for c in countries],
        }
    )
    country_lookup = dict(zip(dim_country["country_name"], dim_country["country_sk"]))

    # 2. DIM_DATE
    unique_dates = pd.Series(sorted(clean_df["invoice_date_only"].unique()))
    dim_date = pd.DataFrame(
        {
            "date_sk": unique_dates.dt.strftime("%Y%m%d").astype("int64"),
            "full_date": unique_dates.dt.strftime("%Y-%m-%d"),
            "year_num": unique_dates.dt.year.astype("int64"),
            "quarter_num": unique_dates.dt.quarter.astype("int64"),
            "month_num": unique_dates.dt.month.astype("int64"),
            "month_name": unique_dates.dt.strftime("%b"),
            "year_month": unique_dates.dt.strftime("%Y-%m"),
            "week_of_year": unique_dates.dt.isocalendar().week.astype("int64"),
            "day_of_week": (unique_dates.dt.dayofweek + 1).astype("int64"),
            "day_name": unique_dates.dt.strftime("%a"),
            "is_weekend": unique_dates.dt.dayofweek.isin([5, 6]).astype("int64"),
        }
    )
    date_lookup = dict(zip(unique_dates, dim_date["date_sk"]))

    # 3. DIM_PRODUCT (canonical most-frequent description per StockCode)
    prod_counts = (
        clean_df.groupby(["StockCode", "Description"], as_index=False)
        .size()
        .sort_values(["StockCode", "size", "Description"], ascending=[True, False, True])
        .drop_duplicates(subset=["StockCode"], keep="first")
        .sort_values("StockCode")
        .reset_index(drop=True)
    )
    dim_product = pd.DataFrame(
        {
            "product_sk": np.arange(1, len(prod_counts) + 1, dtype="int64"),
            "stock_code": prod_counts["StockCode"],
            "product_description": prod_counts["Description"],
        }
    )
    product_lookup = dict(zip(dim_product["stock_code"], dim_product["product_sk"]))

    # 4. DIM_RFM_SEGMENT
    dim_rfm_segment = pd.DataFrame(
        [
            {
                "segment_code": s.segment_code,
                "segment_name": s.segment_name,
                "segment_priority": s.segment_priority,
                "strategy_action": s.strategy_action,
                "target_channel": s.target_channel,
                "color_hex": s.color_hex,
            }
            for s in RFM_SEGMENTS
        ]
    )

    # 5. DIM_CUSTOMER (1 row per CustomerID; primary country resolved deterministically)
    cust_country_counts = (
        clean_df.groupby(["CustomerID", "Country"], as_index=False)
        .agg(inv_count=("InvoiceNo", "nunique"), last_ts=("InvoiceDate", "max"))
        .sort_values(
            ["CustomerID", "inv_count", "last_ts", "Country"],
            ascending=[True, False, False, True],
        )
        .drop_duplicates(subset=["CustomerID"], keep="first")
    )
    cust_dates = clean_df.groupby("CustomerID", as_index=False).agg(
        first_order_date=("InvoiceDate", "min"),
        last_order_date=("InvoiceDate", "max"),
    )
    dim_customer = (
        rfm_df[["customer_id", "frequency_orders", "refund_orders"]]
        .rename(columns={"customer_id": "CustomerID"})
        .merge(cust_country_counts[["CustomerID", "Country"]], on="CustomerID", how="left")
        .merge(cust_dates, on="CustomerID", how="left")
        .sort_values("CustomerID")
        .reset_index(drop=True)
    )
    dim_customer.insert(0, "customer_sk", np.arange(1, len(dim_customer) + 1, dtype="int64"))
    dim_customer["primary_country_sk"] = dim_customer["Country"].map(country_lookup).astype("int64")
    dim_customer = dim_customer.rename(
        columns={
            "CustomerID": "customer_id",
            "Country": "primary_country_name",
            "frequency_orders": "total_orders",
        }
    )[
        [
            "customer_sk",
            "customer_id",
            "primary_country_sk",
            "primary_country_name",
            "first_order_date",
            "last_order_date",
            "total_orders",
            "refund_orders",
        ]
    ]
    dim_customer["first_order_date"] = dim_customer["first_order_date"].dt.strftime("%Y-%m-%d %H:%M:%S")
    dim_customer["last_order_date"] = dim_customer["last_order_date"].dt.strftime("%Y-%m-%d %H:%M:%S")
    customer_lookup = dict(zip(dim_customer["customer_id"], dim_customer["customer_sk"]))

    # 6. FACT_SALES_TRANSACTIONS
    fact_sales = pd.DataFrame(
        {
            "transaction_sk": np.arange(1, len(clean_df) + 1, dtype="int64"),
            "invoice_no": clean_df["InvoiceNo"].values,
            "customer_sk": clean_df["CustomerID"].map(customer_lookup).astype("int64").values,
            "product_sk": clean_df["StockCode"].map(product_lookup).astype("int64").values,
            "date_sk": clean_df["invoice_date_only"].map(date_lookup).astype("int64").values,
            "country_sk": clean_df["Country"].map(country_lookup).astype("int64").values,
            "is_cancellation": clean_df["is_cancellation"].astype("int64").values,
            "quantity": clean_df["Quantity"].astype("int64").values,
            "unit_price": clean_df["UnitPrice"].round(4).values,
            "line_amount": clean_df["line_amount"].round(2).values,
            "invoice_timestamp": clean_df["InvoiceDate"].dt.strftime("%Y-%m-%d %H:%M:%S").values,
        }
    )

    # 7. FACT_CUSTOMER_RFM
    fact_customer_rfm = rfm_df.copy()
    fact_customer_rfm.insert(
        1, "customer_sk", fact_customer_rfm["customer_id"].map(customer_lookup).astype("int64")
    )
    fact_customer_rfm = fact_customer_rfm.merge(
        dim_customer[["customer_id", "primary_country_name"]],
        on="customer_id",
        how="left",
    )
    ordered_cols = [
        "snapshot_date",
        "customer_sk",
        "customer_id",
        "primary_country_name",
        "recency_days",
        "frequency_orders",
        "refund_orders",
        "gross_revenue",
        "refund_amount",
        "net_monetary",
        "avg_order_value",
        "r_score",
        "f_score",
        "m_score",
        "rfm_code",
        "rfm_composite",
        "segment_code",
        "segment_name",
        "is_single_order",
        "has_refund",
        "is_net_nonpositive",
    ]
    fact_customer_rfm = fact_customer_rfm[ordered_cols].sort_values("customer_id").reset_index(drop=True)

    return {
        "dim_country": dim_country,
        "dim_date": dim_date,
        "dim_product": dim_product,
        "dim_rfm_segment": dim_rfm_segment,
        "dim_customer": dim_customer,
        "fact_sales_transactions": fact_sales,
        "fact_customer_rfm": fact_customer_rfm,
    }
