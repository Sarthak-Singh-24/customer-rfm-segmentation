"""RFM metric computation, Oracle-parity NTILE scoring, and segment aggregation."""

from __future__ import annotations

import numpy as np
import pandas as pd

from rfm.config import NON_MERCHANDISE_STOCK_CODES, RFM_SEGMENTS, SEGMENT_BY_CODE


def sql_ntile(
    df: pd.DataFrame,
    value_col: str,
    tie_col: str = "customer_id",
    ascending: bool = True,
    n_bins: int = 5,
) -> pd.Series:
    """Compute exact SQL NTILE(n_bins) OVER (ORDER BY value_col, tie_col ASC)."""
    if df.empty:
        return pd.Series(dtype="int64", index=df.index)

    ordered = df[[value_col, tie_col]].copy()
    ordered["_orig_idx"] = df.index
    ordered = ordered.sort_values(
        by=[value_col, tie_col],
        ascending=[ascending, True],
        kind="mergesort",
    ).reset_index(drop=True)

    n_rows = len(ordered)
    base_size, remainder = divmod(n_rows, n_bins)
    labels: list[int] = []
    for bucket in range(1, n_bins + 1):
        bucket_size = base_size + (1 if bucket <= remainder else 0)
        if bucket_size > 0:
            labels.extend([bucket] * bucket_size)

    ordered["ntile_score"] = np.array(labels, dtype="int64")
    return ordered.set_index("_orig_idx")["ntile_score"].reindex(df.index)


def assign_segment_code(r_score: int, f_score: int, m_score: int) -> str:
    """Assign a mutually exclusive RFM segment code from quintile scores 1..5."""
    if r_score >= 4 and f_score >= 4 and m_score >= 4:
        return "CHAMPIONS"
    if r_score >= 3 and f_score >= 3 and m_score >= 3:
        return "LOYAL"
    if r_score >= 4 and f_score <= 3:
        return "POTENTIAL_LOYALIST"
    if r_score <= 2 and f_score >= 3 and m_score >= 3:
        return "AT_RISK"
    if r_score == 3 or (r_score >= 3 and (f_score <= 2 or m_score <= 2)):
        return "NEEDS_ATTENTION"
    return "HIBERNATING"


def compute_rfm_scores(
    clean_df: pd.DataFrame,
    snapshot_date: pd.Timestamp | None = None,
    n_bins: int = 5,
    non_merch_codes: frozenset[str] = NON_MERCHANDISE_STOCK_CODES,
) -> pd.DataFrame:
    """Compute customer-level RFM metrics, NTILE scores, and segment labels."""
    if clean_df.empty:
        raise ValueError("Cannot compute RFM scores on an empty transaction dataframe.")

    df = clean_df.copy()
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
    df["InvoiceNo"] = df["InvoiceNo"].fillna("").astype(str).str.strip()
    df["StockCode"] = df["StockCode"].fillna("").astype(str).str.strip()
    cust_numeric = pd.to_numeric(df["CustomerID"], errors="coerce")

    # Enforce identical bad-row and non-merchandise exclusions prior to R, F, and M
    valid_mask = (
        cust_numeric.notna()
        & (~df["InvoiceNo"].str.upper().str.startswith("C"))
        & (df["Quantity"] > 0)
        & (df["UnitPrice"] > 0)
        & (~df["StockCode"].str.upper().isin(non_merch_codes))
    )
    df = df.loc[valid_mask].copy()
    if df.empty:
        raise ValueError("No valid positive purchase invoices found for RFM calculation.")

    df["CustomerID"] = cust_numeric.loc[df.index].astype("int64")
    df["line_amount"] = (df["Quantity"] * df["UnitPrice"]).round(2)

    if snapshot_date is None:
        snapshot_ts = df["InvoiceDate"].max().normalize() + pd.Timedelta(days=1)
    else:
        snapshot_ts = pd.Timestamp(snapshot_date).normalize()

    rfm = df.groupby("CustomerID", as_index=False).agg(
        last_purchase_ts=("InvoiceDate", "max"),
        frequency_orders=("InvoiceNo", "nunique"),
        gross_revenue=("line_amount", "sum"),
    ).rename(columns={"CustomerID": "customer_id"})

    rfm["customer_id"] = rfm["customer_id"].astype("int64")
    rfm["refund_orders"] = 0
    rfm["gross_revenue"] = rfm["gross_revenue"].round(2) + 0.0
    rfm["refund_amount"] = 0.0
    # Schema column 'net_monetary' retained for downstream compatibility; represents completed positive purchase revenue
    rfm["net_monetary"] = rfm["gross_revenue"]
    rfm["recency_days"] = (
        snapshot_ts - rfm["last_purchase_ts"].dt.normalize()
    ).dt.days.astype("int64")
    rfm["avg_order_value"] = (rfm["gross_revenue"] / rfm["frequency_orders"]).round(2)
    rfm["snapshot_date"] = snapshot_ts.strftime("%Y-%m-%d")

    rfm["r_score"] = sql_ntile(
        rfm, "recency_days", tie_col="customer_id", ascending=False, n_bins=n_bins
    )
    rfm["f_score"] = sql_ntile(
        rfm, "frequency_orders", tie_col="customer_id", ascending=True, n_bins=n_bins
    )
    rfm["m_score"] = sql_ntile(
        rfm, "net_monetary", tie_col="customer_id", ascending=True, n_bins=n_bins
    )

    rfm["rfm_code"] = (
        rfm["r_score"].astype(str)
        + rfm["f_score"].astype(str)
        + rfm["m_score"].astype(str)
    )
    rfm["rfm_composite"] = ((rfm["r_score"] + rfm["f_score"] + rfm["m_score"]) / 3.0).round(2)

    rfm["segment_code"] = [
        assign_segment_code(int(r), int(f), int(m))
        for r, f, m in zip(rfm["r_score"], rfm["f_score"], rfm["m_score"])
    ]
    rfm["segment_name"] = rfm["segment_code"].map(
        lambda code: SEGMENT_BY_CODE[code].segment_name
    )

    rfm["is_single_order"] = (rfm["frequency_orders"] == 1).astype("int64")
    rfm["has_refund"] = (rfm["refund_orders"] > 0).astype("int64")
    rfm["is_net_nonpositive"] = (rfm["net_monetary"] <= 0).astype("int64")

    rfm = rfm.drop(columns=["last_purchase_ts"]).sort_values("customer_id").reset_index(drop=True)
    return rfm


def summarize_segments(rfm_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate segment size, revenue, and KPIs, keeping empty segments with 0 totals."""
    dim_df = pd.DataFrame(
        [
            {
                "segment_code": s.segment_code,
                "segment_name": s.segment_name,
                "segment_priority": s.segment_priority,
            }
            for s in RFM_SEGMENTS
        ]
    )

    grouped = (
        rfm_df.groupby("segment_code", as_index=False)
        .agg(
            customer_count=("customer_id", "count"),
            total_orders=("frequency_orders", "sum"),
            gross_revenue=("gross_revenue", "sum"),
            refund_amount=("refund_amount", "sum"),
            net_revenue=("net_monetary", "sum"),
            avg_recency_days=("recency_days", "mean"),
            avg_frequency=("frequency_orders", "mean"),
            avg_monetary=("net_monetary", "mean"),
            single_order_customers=("is_single_order", "sum"),
            refund_customers=("has_refund", "sum"),
        )
    )

    summary = dim_df.merge(grouped, on="segment_code", how="left")
    zero_cols = [
        "customer_count",
        "total_orders",
        "gross_revenue",
        "refund_amount",
        "net_revenue",
        "single_order_customers",
        "refund_customers",
    ]
    for col in zero_cols:
        summary[col] = summary[col].fillna(0)

    for int_col in ["customer_count", "total_orders", "single_order_customers", "refund_customers"]:
        summary[int_col] = summary[int_col].astype("int64")

    total_customers = int(summary["customer_count"].sum())
    total_net_rev = float(summary["net_revenue"].sum())

    summary["customer_share_pct"] = (
        (summary["customer_count"] / total_customers * 100.0).round(2)
        if total_customers > 0
        else 0.0
    )
    summary["revenue_share_pct"] = (
        (summary["net_revenue"] / total_net_rev * 100.0).round(2)
        if abs(total_net_rev) > 1e-9
        else 0.0
    )
    summary["return_rate_pct"] = np.where(
        summary["gross_revenue"] > 0,
        (summary["refund_amount"] / summary["gross_revenue"] * 100.0).round(2),
        0.0,
    )

    for round_col in ["gross_revenue", "refund_amount", "net_revenue", "avg_recency_days", "avg_frequency", "avg_monetary"]:
        summary[round_col] = summary[round_col].round(2) + 0.0

    ordered_cols = [
        "segment_code",
        "segment_name",
        "segment_priority",
        "customer_count",
        "total_orders",
        "gross_revenue",
        "refund_amount",
        "net_revenue",
        "avg_recency_days",
        "avg_frequency",
        "avg_monetary",
        "single_order_customers",
        "refund_customers",
        "customer_share_pct",
        "revenue_share_pct",
        "return_rate_pct",
    ]
    return summary[ordered_cols].sort_values("segment_priority").reset_index(drop=True)


def analyze_ntile_ties(rfm_df: pd.DataFrame) -> dict[str, object]:
    """Quantify tie boundaries created by NTILE(5) across R, F, and M metrics."""
    f1_mask = rfm_df["frequency_orders"] == 1
    f1_scores = sorted(rfm_df.loc[f1_mask, "f_score"].unique().tolist())

    f2_mask = rfm_df["frequency_orders"] == 2
    f2_scores = sorted(rfm_df.loc[f2_mask, "f_score"].unique().tolist())

    r_ties = (
        rfm_df.groupby("recency_days")["r_score"]
        .nunique()
        .loc[lambda s: s > 1]
        .to_dict()
    )
    f_ties = (
        rfm_df.groupby("frequency_orders")["f_score"]
        .nunique()
        .loc[lambda s: s > 1]
        .to_dict()
    )
    m_ties = (
        rfm_df.groupby("net_monetary")["m_score"]
        .nunique()
        .loc[lambda s: s > 1]
        .to_dict()
    )

    return {
        "single_order_customer_count": int(f1_mask.sum()),
        "single_order_f_scores_assigned": f1_scores,
        "two_order_customer_count": int(f2_mask.sum()),
        "two_order_f_scores_assigned": f2_scores,
        "recency_values_spanning_bins": len(r_ties),
        "frequency_values_spanning_bins": len(f_ties),
        "monetary_values_spanning_bins": len(m_ties),
    }
