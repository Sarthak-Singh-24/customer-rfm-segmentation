"""Interactive Streamlit dashboard for Customer RFM Segmentation (slicers and drill-down)."""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parents[1]
STAR_DIR = REPO_ROOT / "data" / "processed" / "star_schema"
REPORTS_DIR = REPO_ROOT / "reports"

st.set_page_config(page_title="Customer RFM Segmentation", layout="wide")


@st.cache_data
def load_data():
    rfm = pd.read_csv(STAR_DIR / "fact_customer_rfm.csv")
    dim_seg = pd.read_csv(STAR_DIR / "dim_rfm_segment.csv")
    dim_country = pd.read_csv(STAR_DIR / "dim_country.csv")
    dim_date = pd.read_csv(STAR_DIR / "dim_date.csv")
    dim_prod = pd.read_csv(STAR_DIR / "dim_product.csv")
    fact_sales = pd.read_csv(STAR_DIR / "fact_sales_transactions.csv")
    audit = pd.read_csv(REPORTS_DIR / "manual_verification_20_customers.csv")
    return rfm, dim_seg, dim_country, dim_date, dim_prod, fact_sales, audit


rfm, dim_seg, dim_country, dim_date, dim_prod, fact_sales, audit = load_data()
rfm = rfm.merge(
    dim_country[["country_name", "region_group"]],
    left_on="primary_country_name",
    right_on="country_name",
    how="left",
)
color_map = dict(zip(dim_seg["segment_name"], dim_seg["color_hex"]))

st.title("Customer Segmentation Using RFM — Online Retail")
st.caption("Snapshot Date: 2011-12-10 | Oracle NTILE(5) Parity | 4,334 Customers")

with st.sidebar:
    st.header("Slicers")
    regions = ["All"] + sorted(rfm["region_group"].dropna().unique().tolist())
    sel_region = st.selectbox("Region", regions)
    country_pool = (
        rfm if sel_region == "All" else rfm[rfm["region_group"] == sel_region]
    )["primary_country_name"].unique().tolist()
    sel_countries = st.multiselect("Country", sorted(country_pool))
    sel_segments = st.multiselect("RFM Segment", dim_seg["segment_name"].tolist())
    order_filter = st.radio("Order Tier", ["All", "Single-Order (F=1)", "Repeat (F>=2)"])
    refund_filter = st.radio("Refund Status", ["All", "Has Refund", "No Refund", "20-Customer Audit"])

filtered = rfm.copy()
if sel_region != "All":
    filtered = filtered[filtered["region_group"] == sel_region]
if sel_countries:
    filtered = filtered[filtered["primary_country_name"].isin(sel_countries)]
if sel_segments:
    filtered = filtered[filtered["segment_name"].isin(sel_segments)]
if order_filter == "Single-Order (F=1)":
    filtered = filtered[filtered["is_single_order"] == 1]
elif order_filter == "Repeat (F>=2)":
    filtered = filtered[filtered["is_single_order"] == 0]
if refund_filter == "Has Refund":
    filtered = filtered[filtered["has_refund"] == 1]
elif refund_filter == "No Refund":
    filtered = filtered[filtered["has_refund"] == 0]
elif refund_filter == "20-Customer Audit":
    filtered = filtered[filtered["customer_id"].isin(audit["customer_id"])]

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Customers", f"{len(filtered):,}")
k2.metric("Net Revenue", f"GBP {filtered['net_monetary'].sum():,.2f}")
k3.metric("Refunds", f"GBP {filtered['refund_amount'].sum():,.2f}")
k4.metric("Avg Recency (Days)", f"{filtered['recency_days'].mean():.1f}" if len(filtered) else "-")
k5.metric("Avg Orders", f"{filtered['frequency_orders'].mean():.2f}" if len(filtered) else "-")

# Empty-segment-safe summary
grouped = (
    filtered.groupby("segment_code", as_index=False)
    .agg(
        customer_count=("customer_id", "count"),
        net_revenue=("net_monetary", "sum"),
        avg_recency=("recency_days", "mean"),
        avg_frequency=("frequency_orders", "mean"),
    )
)
seg_view = dim_seg[["segment_code", "segment_name", "segment_priority", "strategy_action"]].merge(
    grouped, on="segment_code", how="left"
)
seg_view["customer_count"] = seg_view["customer_count"].fillna(0).astype(int)
seg_view["net_revenue"] = seg_view["net_revenue"].fillna(0.0).round(2)

c1, c2 = st.columns(2)
with c1:
    fig_rev = px.bar(
        seg_view,
        x="segment_name",
        y="net_revenue",
        color="segment_name",
        color_discrete_map=color_map,
        title="Net Revenue by Segment (Empty Segments Preserved)",
        labels={"segment_name": "Segment", "net_revenue": "Net Revenue (GBP)"},
    )
    fig_rev.update_layout(showlegend=False)
    st.plotly_chart(fig_rev, use_container_width=True)

with c2:
    fig_cnt = px.bar(
        seg_view,
        x="segment_name",
        y="customer_count",
        color="segment_name",
        color_discrete_map=color_map,
        title="Customer Count by Segment",
        labels={"segment_name": "Segment", "customer_count": "Customers"},
    )
    fig_cnt.update_layout(showlegend=False)
    st.plotly_chart(fig_cnt, use_container_width=True)

st.subheader("Segment Matrix")
st.dataframe(seg_view.sort_values("segment_priority"), use_container_width=True, hide_index=True)

st.subheader("Customer Drill-Down")
cust_options = filtered.sort_values("net_monetary", ascending=False)["customer_id"].tolist()
if cust_options:
    chosen_cid = st.selectbox("Inspect Customer Invoice Lines", cust_options[:250])
    cust_sk = int(filtered.loc[filtered["customer_id"] == chosen_cid, "customer_sk"].iloc[0])
    lines = (
        fact_sales[fact_sales["customer_sk"] == cust_sk]
        .merge(dim_prod[["product_sk", "stock_code", "product_description"]], on="product_sk", how="left")
        .merge(dim_date[["date_sk", "full_date"]], on="date_sk", how="left")
        .sort_values("invoice_timestamp", ascending=False)
    )
    st.dataframe(
        lines[
            [
                "invoice_no",
                "full_date",
                "stock_code",
                "product_description",
                "is_cancellation",
                "quantity",
                "unit_price",
                "line_amount",
            ]
        ],
        use_container_width=True,
        hide_index=True,
    )
else:
    st.info("No customers match the active slicer combination.")
