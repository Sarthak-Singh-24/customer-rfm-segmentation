"""Publication charts, star-schema diagram, and standalone interactive HTML dashboard."""

from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
import pandas as pd

from rfm.config import (
    DASHBOARD_DIR,
    DATA_RAW_DIR,
    DOCS_DIAGRAMS_DIR,
    FIGURES_DIR,
    QUARANTINE_DIR,
    REPORTS_DIR,
    RFM_SEGMENTS,
    SEGMENT_BY_CODE,
    STAR_SCHEMA_DIR,
)

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "axes.edgecolor": "#CBD5E1",
        "axes.linewidth": 0.8,
        "axes.titlesize": 13,
        "axes.titleweight": "bold",
        "axes.labelsize": 10.5,
        "xtick.labelsize": 9.5,
        "ytick.labelsize": 9.5,
        "figure.facecolor": "#FFFFFF",
        "axes.facecolor": "#FFFFFF",
    }
)


def generate_star_schema_diagram(star_tables: dict[str, pd.DataFrame]) -> None:
    """Render clean ER / star-schema diagram as PNG, SVG, and Mermaid."""
    DOCS_DIAGRAMS_DIR.mkdir(parents=True, exist_ok=True)

    counts = {name: len(df) for name, df in star_tables.items()}

    # 1. Mermaid file
    mermaid_src = """erDiagram
    DIM_CUSTOMER ||--o{ FACT_SALES_TRANSACTIONS : places
    DIM_PRODUCT  ||--o{ FACT_SALES_TRANSACTIONS : contains
    DIM_DATE     ||--o{ FACT_SALES_TRANSACTIONS : occurs_on
    DIM_COUNTRY  ||--o{ FACT_SALES_TRANSACTIONS : ships_to
    DIM_COUNTRY  ||--o{ DIM_CUSTOMER : primary_market
    DIM_CUSTOMER ||--o{ FACT_CUSTOMER_RFM : scored_in
    DIM_RFM_SEGMENT ||--o{ FACT_CUSTOMER_RFM : classifies

    FACT_SALES_TRANSACTIONS {
        bigint transaction_sk PK
        varchar invoice_no
        bigint customer_sk FK
        bigint product_sk FK
        int date_sk FK
        bigint country_sk FK
        tinyint is_cancellation
        int quantity
        decimal unit_price
        decimal line_amount
        timestamp invoice_timestamp
    }
    DIM_CUSTOMER {
        bigint customer_sk PK
        bigint customer_id UK
        bigint primary_country_sk FK
        varchar primary_country_name
        timestamp first_order_date
        timestamp last_order_date
        int total_orders
        int refund_orders
    }
    DIM_PRODUCT {
        bigint product_sk PK
        varchar stock_code UK
        varchar product_description
    }
    DIM_DATE {
        int date_sk PK
        date full_date UK
        int year_num
        int quarter_num
        int month_num
        varchar month_name
        char year_month
        tinyint is_weekend
    }
    DIM_COUNTRY {
        bigint country_sk PK
        varchar country_name UK
        varchar region_group
    }
    FACT_CUSTOMER_RFM {
        date snapshot_date PK
        bigint customer_sk PK
        bigint customer_id
        int recency_days
        int frequency_orders
        int refund_orders
        decimal gross_revenue
        decimal refund_amount
        decimal net_monetary
        tinyint r_score
        tinyint f_score
        tinyint m_score
        char rfm_code
        varchar segment_code FK
    }
    DIM_RFM_SEGMENT {
        varchar segment_code PK
        varchar segment_name
        int segment_priority
        varchar strategy_action
        varchar target_channel
    }
"""
    (DOCS_DIAGRAMS_DIR / "star_schema.mmd").write_text(mermaid_src, encoding="utf-8")

    # 2. High-DPI Star Schema visual diagram (PNG + SVG)
    fig, ax = plt.subplots(figsize=(16, 9.5), dpi=180)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    fig.patch.set_facecolor("#F8FAFC")
    ax.set_facecolor("#F8FAFC")

    ax.text(
        50,
        96,
        "Retail RFM Analytics Warehouse — Star Schema & Summary Mart",
        ha="center",
        va="center",
        fontsize=16,
        fontweight="bold",
        color="#0F172A",
    )
    ax.text(
        50,
        92.5,
        "Grain: FACT_SALES_TRANSACTIONS (invoice line item)  |  FACT_CUSTOMER_RFM (snapshot_date x customer_sk)",
        ha="center",
        va="center",
        fontsize=10.5,
        color="#475569",
    )

    def draw_table(x: float, y: float, w: float, h: float, title: str, subtitle: str, cols: list[str], header_color: str) -> tuple[float, float]:
        # Shadow
        shadow = patches.FancyBboxPatch(
            (x + 0.4, y - 0.5), w, h, boxstyle="round,pad=0.3,rounding_size=1.0",
            facecolor="#CBD5E1", edgecolor="none", alpha=0.45, zorder=1
        )
        ax.add_patch(shadow)
        # Body
        body = patches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.0",
            facecolor="#FFFFFF", edgecolor="#94A3B8", linewidth=1.2, zorder=2
        )
        ax.add_patch(body)
        # Header band
        hdr_h = 5.4
        hdr = patches.FancyBboxPatch(
            (x, y + h - hdr_h), w, hdr_h, boxstyle="round,pad=0.3,rounding_size=1.0",
            facecolor=header_color, edgecolor=header_color, linewidth=0.8, zorder=3
        )
        ax.add_patch(hdr)
        ax.text(x + w / 2, y + h - 1.9, title, ha="center", va="center", color="#FFFFFF", fontsize=9.8, fontweight="bold", zorder=4)
        ax.text(x + w / 2, y + h - 4.1, subtitle, ha="center", va="center", color="#E2E8F0", fontsize=8.0, zorder=4)

        top_y = y + h - hdr_h - 1.8
        line_step = (h - hdr_h - 2.4) / max(len(cols), 1)
        for i, col_txt in enumerate(cols):
            cy = top_y - i * line_step
            is_key = col_txt.startswith("PK ") or col_txt.startswith("FK ")
            ax.text(
                x + 1.2,
                cy,
                col_txt,
                ha="left",
                va="center",
                fontsize=8.2,
                fontweight="bold" if is_key else "normal",
                color="#0F172A" if is_key else "#334155",
                family="DejaVu Sans Mono",
                zorder=4,
            )
        return x + w / 2, y + h / 2

    # Dimensions on left / top / bottom
    draw_table(
        3, 62, 23, 25,
        "DIM_CUSTOMER",
        f"{counts['dim_customer']:,} rows",
        [
            "PK customer_sk",
            "UK customer_id",
            "FK primary_country_sk",
            "   primary_country_name",
            "   first_order_date",
            "   last_order_date",
            "   total_orders",
            "   refund_orders",
        ],
        "#1E3A8A",
    )

    draw_table(
        3, 33, 23, 23,
        "DIM_PRODUCT",
        f"{counts['dim_product']:,} rows",
        [
            "PK product_sk",
            "UK stock_code",
            "   product_description",
        ],
        "#1E3A8A",
    )

    draw_table(
        3, 5, 23, 23,
        "DIM_DATE",
        f"{counts['dim_date']:,} rows",
        [
            "PK date_sk (YYYYMMDD)",
            "UK full_date",
            "   year_num / quarter_num",
            "   month_num / month_name",
            "   year_month / is_weekend",
        ],
        "#1E3A8A",
    )

    draw_table(
        36, 5, 25, 20,
        "DIM_COUNTRY",
        f"{counts['dim_country']:,} rows",
        [
            "PK country_sk",
            "UK country_name",
            "   region_group",
        ],
        "#1E3A8A",
    )

    # Central Fact Table
    draw_table(
        35, 36, 28, 49,
        "FACT_SALES_TRANSACTIONS",
        f"{counts['fact_sales_transactions']:,} line items",
        [
            "PK transaction_sk",
            "   invoice_no",
            "FK customer_sk",
            "FK product_sk",
            "FK date_sk",
            "FK country_sk",
            "   is_cancellation (0/1)",
            "   quantity",
            "   unit_price",
            "   line_amount",
            "   invoice_timestamp",
        ],
        "#0F766E",
    )

    # RFM Mart on right
    draw_table(
        71, 36, 26, 49,
        "FACT_CUSTOMER_RFM",
        f"{counts['fact_customer_rfm']:,} scored customers",
        [
            "PK snapshot_date",
            "PK customer_sk (FK)",
            "   customer_id",
            "   recency_days",
            "   frequency_orders",
            "   refund_orders",
            "   gross_revenue",
            "   refund_amount",
            "   net_monetary",
            "   r_score / f_score / m_score",
            "FK segment_code",
        ],
        "#0F766E",
    )

    draw_table(
        71, 5, 26, 24,
        "DIM_RFM_SEGMENT",
        f"{counts['dim_rfm_segment']} segments (empty-safe)",
        [
            "PK segment_code",
            "   segment_name",
            "   segment_priority",
            "   strategy_action",
            "   target_channel",
            "   color_hex",
        ],
        "#4338CA",
    )

    # Connectors (1:N)
    arrow_kw = dict(arrowstyle="-|>", lw=1.6, color="#475569", mutation_scale=13, zorder=5)
    # DIM_CUSTOMER -> FACT_SALES
    ax.annotate("", xy=(35, 73), xytext=(26, 75), arrowprops=arrow_kw)
    ax.text(30.5, 75.8, "1 : N", fontsize=8.5, fontweight="bold", color="#0F172A", ha="center")
    # DIM_PRODUCT -> FACT_SALES
    ax.annotate("", xy=(35, 52), xytext=(26, 45), arrowprops=arrow_kw)
    ax.text(30.5, 50.5, "1 : N", fontsize=8.5, fontweight="bold", color="#0F172A", ha="center")
    # DIM_DATE -> FACT_SALES
    ax.annotate("", xy=(35, 42), xytext=(26, 17), arrowprops=arrow_kw)
    ax.text(29.8, 31, "1 : N", fontsize=8.5, fontweight="bold", color="#0F172A", ha="center")
    # DIM_COUNTRY -> FACT_SALES
    ax.annotate("", xy=(49, 36), xytext=(49, 25), arrowprops=arrow_kw)
    ax.text(52, 30.5, "1 : N", fontsize=8.5, fontweight="bold", color="#0F172A", ha="center")
    # DIM_COUNTRY -> DIM_CUSTOMER (dashed secondary)
    ax.annotate("", xy=(14, 62), xytext=(36, 17), arrowprops=dict(arrowstyle="-|>", lw=1.1, ls="--", color="#94A3B8", mutation_scale=11))
    # FACT_SALES -> FACT_CUSTOMER_RFM (aggregates to)
    ax.annotate("", xy=(71, 61), xytext=(63, 61), arrowprops=dict(arrowstyle="-|>", lw=1.8, color="#0F766E", mutation_scale=14))
    ax.text(67, 63.5, "aggregates", fontsize=8.3, fontweight="bold", color="#0F766E", ha="center")
    # DIM_RFM_SEGMENT -> FACT_CUSTOMER_RFM
    ax.annotate("", xy=(84, 36), xytext=(84, 29), arrowprops=arrow_kw)
    ax.text(87, 32.5, "1 : N", fontsize=8.5, fontweight="bold", color="#0F172A", ha="center")

    plt.tight_layout()
    fig.savefig(DOCS_DIAGRAMS_DIR / "star_schema.png", dpi=180, bbox_inches="tight")
    fig.savefig(DOCS_DIAGRAMS_DIR / "star_schema.svg", bbox_inches="tight")
    plt.close(fig)


def generate_analytical_charts(
    dq_summary: dict,
    star_tables: dict[str, pd.DataFrame],
    seg_summary: pd.DataFrame,
) -> None:
    """Generate clean executive charts from verified dataset metrics."""
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    rfm = star_tables["fact_customer_rfm"]
    fact_sales = star_tables["fact_sales_transactions"]
    dim_date = star_tables["dim_date"]

    # Chart 1: Data Quality Cleaning Waterfall
    funnel = dq_summary["funnel"]
    stages = ["Raw Dataset"] + [
        {
            "1_missing_customer_id": "Drop Null CustomerID",
            "2_exact_duplicates": "Drop Exact Duplicates",
            "3_cancelled_or_non_positive_qty": "Drop Cancelled / Qty<=0",
            "4_non_positive_unit_price": "Drop UnitPrice <= 0",
            "5_non_merchandise_codes": "Clean Cohort\n(Drop Non-Merch SKUs)",
        }[f["step"]]
        for f in funnel
    ]
    counts = [dq_summary["raw_rows"]] + [f["remaining_rows"] for f in funnel]
    removed = [0] + [f["removed_rows"] for f in funnel]

    fig, ax = plt.subplots(figsize=(11.5, 5.5), dpi=180)
    colors = ["#334155"] + ["#94A3B8"] * (len(funnel) - 1) + ["#0F766E"]
    bars = ax.bar(range(len(stages)), counts, color=colors, width=0.62, edgecolor="none")
    for idx, bar in enumerate(bars):
        h = bar.get_height()
        label = f"{h:,}"
        if removed[idx] > 0:
            label += f"\n(-{removed[idx]:,})"
        ax.text(bar.get_x() + bar.get_width() / 2, h + 10000, label, ha="center", va="bottom", fontsize=9.0, fontweight="bold" if idx in (0, len(stages) - 1) else "normal", color="#0F172A")
    ax.set_xticks(range(len(stages)))
    ax.set_xticklabels(stages, rotation=16, ha="right")
    ax.set_ylabel("Transaction Line Items")
    ax.set_ylim(0, dq_summary["raw_rows"] * 1.15)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{int(x):,}"))
    ax.set_title("Data Quality Cleaning Funnel (541,909 Raw -> 399,560 Clean Line Items)")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    plt.tight_layout()
    fig.savefig(FIGURES_DIR / "01_data_quality_waterfall.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    # Chart 2: Segment Size Share vs Net Revenue Share
    ordered = seg_summary.sort_values("segment_priority", ascending=False).copy()
    y = np.arange(len(ordered))
    h = 0.36
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.8), dpi=180)

    b1 = ax1.barh(y + h / 2, ordered["customer_share_pct"], height=h, label="Customer Share (%)", color="#3B82F6")
    b2 = ax1.barh(y - h / 2, ordered["revenue_share_pct"], height=h, label="Net Revenue Share (%)", color="#0F766E")
    for bar in b1:
        ax1.text(bar.get_width() + 0.8, bar.get_y() + bar.get_height() / 2, f"{bar.get_width():.1f}%", va="center", fontsize=8.8, color="#1E3A8A")
    for bar in b2:
        ax1.text(bar.get_width() + 0.8, bar.get_y() + bar.get_height() / 2, f"{bar.get_width():.1f}%", va="center", fontsize=8.8, color="#065F46")
    ax1.set_yticks(y)
    ax1.set_yticklabels(ordered["segment_name"])
    ax1.set_xlabel("Share of Total (%)")
    ax1.set_xlim(0, 80)
    ax1.set_title("Customer Share vs. Net Revenue Share by Segment")
    ax1.legend(loc="lower right", frameon=True)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="x", linestyle="--", alpha=0.35)

    seg_colors = [SEGMENT_BY_CODE[c].color_hex for c in ordered["segment_code"]]
    b3 = ax2.barh(y, ordered["net_revenue"] / 1e6, color=seg_colors, height=0.58)
    for bar, (_, row) in zip(b3, ordered.iterrows()):
        ax2.text(
            bar.get_width() + 0.08,
            bar.get_y() + bar.get_height() / 2,
            f"GBP {row['net_revenue']/1e6:.2f}M ({int(row['customer_count']):,} cust)",
            va="center",
            fontsize=8.8,
            color="#0F172A",
        )
    ax2.set_yticks(y)
    ax2.set_yticklabels([])
    ax2.set_xlabel("Net Revenue (GBP Millions)")
    ax2.set_xlim(0, 7.6)
    ax2.set_title("Net Revenue Contribution & Headcount")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(axis="x", linestyle="--", alpha=0.35)

    plt.tight_layout()
    fig.savefig(FIGURES_DIR / "02_segment_size_and_revenue.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    # Chart 3: R-Score x F-Score Heatmap + Recency vs Monetary Scatter
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.6), dpi=180)
    grid = (
        rfm.pivot_table(
            index="r_score",
            columns="f_score",
            values="customer_id",
            aggfunc="count",
            fill_value=0,
        )
        .reindex(index=[5, 4, 3, 2, 1], columns=[1, 2, 3, 4, 5], fill_value=0)
    )
    im = ax1.imshow(grid.values, cmap="YlGnBu", aspect="auto")
    for r_i, r_val in enumerate(grid.index):
        for c_i, f_val in enumerate(grid.columns):
            val = int(grid.iloc[r_i, c_i])
            txt_color = "#FFFFFF" if val > grid.values.max() * 0.55 else "#0F172A"
            ax1.text(c_i, r_i, f"{val:,}", ha="center", va="center", color=txt_color, fontsize=9.5, fontweight="bold")
    ax1.set_xticks(range(5))
    ax1.set_xticklabels([f"F={f}" for f in [1, 2, 3, 4, 5]])
    ax1.set_yticks(range(5))
    ax1.set_yticklabels([f"R={r}" for r in [5, 4, 3, 2, 1]])
    ax1.set_title("Customer Density Matrix (R-Score vs. F-Score)")
    ax1.set_xlabel("Frequency Quintile (NTILE 5)")
    ax1.set_ylabel("Recency Quintile (5 = Most Recent)")
    fig.colorbar(im, ax=ax1, fraction=0.046, pad=0.04, label="Customers")

    pos_rfm = rfm.loc[rfm["net_monetary"] > 0].copy()
    for spec in RFM_SEGMENTS:
        sub = pos_rfm.loc[pos_rfm["segment_code"] == spec.segment_code]
        ax2.scatter(
            sub["recency_days"],
            sub["net_monetary"],
            s=14,
            alpha=0.58,
            color=spec.color_hex,
            label=spec.segment_name,
            edgecolors="none",
        )
    ax2.set_yscale("log")
    ax2.set_xlabel("Recency (Days Since Last Purchase)")
    ax2.set_ylabel("Net Monetary Spend (GBP, log scale)")
    ax2.set_title("Customer Recency vs. Net Spend by Segment")
    ax2.legend(loc="upper right", fontsize=8.2, frameon=True, markerscale=1.4)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(True, which="major", linestyle="--", alpha=0.3)

    plt.tight_layout()
    fig.savefig(FIGURES_DIR / "03_rfm_heatmap_and_scatter.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    # Chart 4: Monthly Revenue Trend by Segment
    monthly = (
        fact_sales.merge(dim_date[["date_sk", "year_month"]], on="date_sk", how="left")
        .merge(rfm[["customer_sk", "segment_code"]], on="customer_sk", how="left")
        .groupby(["year_month", "segment_code"], as_index=False)["line_amount"]
        .sum()
    )
    piv = (
        monthly.pivot(index="year_month", columns="segment_code", values="line_amount")
        .fillna(0.0)
        .sort_index()
    )
    # Show full months cleanly + partial Dec 2011 annotated
    fig, ax = plt.subplots(figsize=(12.2, 5.2), dpi=180)
    x = np.arange(len(piv.index))
    bottom = np.zeros(len(piv.index))
    for spec in reversed(RFM_SEGMENTS):
        vals = piv.get(spec.segment_code, pd.Series(0.0, index=piv.index)).values / 1000.0
        ax.bar(x, vals, bottom=bottom, label=spec.segment_name, color=spec.color_hex, width=0.68)
        bottom += vals
    ax.set_xticks(x)
    ax.set_xticklabels(piv.index, rotation=25, ha="right")
    ax.set_ylabel("Net Revenue (GBP Thousands)")
    ax.set_title("Monthly Net Revenue by RFM Segment (Dec 2010 - Dec 2011*)")
    ax.legend(loc="upper left", ncol=3, fontsize=8.8, frameon=True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.text(len(x) - 1, bottom[-1] + 25, "*Partial\n(to Dec 9)", ha="center", va="bottom", fontsize=8.0, color="#64748B")
    plt.tight_layout()
    fig.savefig(FIGURES_DIR / "04_monthly_revenue_by_segment.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    # Chart 5: Top International Markets & Return Rate by Segment (from quarantined cancellations)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.0), dpi=180)
    uk_rev_m = rfm.loc[rfm["primary_country_name"] == "United Kingdom", "net_monetary"].sum() / 1e6
    intl = (
        rfm.loc[rfm["primary_country_name"] != "United Kingdom"]
        .groupby("primary_country_name", as_index=False)
        .agg(net_rev=("net_monetary", "sum"), custs=("customer_id", "count"))
        .sort_values("net_rev", ascending=True)
        .tail(10)
    )
    b_intl = ax1.barh(intl["primary_country_name"], intl["net_rev"] / 1000.0, color="#0284C7", height=0.6)
    for bar, (_, r) in zip(b_intl, intl.iterrows()):
        ax1.text(bar.get_width() + 4, bar.get_y() + bar.get_height() / 2, f"GBP {r['net_rev']/1000:.1f}k ({int(r['custs'])})", va="center", fontsize=8.5)
    ax1.set_xlim(0, 355)
    ax1.set_xlabel("Completed Purchase Revenue (GBP Thousands)")
    ax1.set_title(f"Top 10 Non-UK Markets (excl. UK GBP {uk_rev_m:.2f}M)")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="x", linestyle="--", alpha=0.35)

    # Read quarantined 'C' cancellations (excluded from cleaned sales) to compute real return exposure per segment
    q_path = QUARANTINE_DIR / "quarantined_transactions.csv"
    raw_path = DATA_RAW_DIR / "online_retail_raw.csv"
    if q_path.exists():
        q_df = pd.read_csv(q_path, dtype={"InvoiceNo": str, "StockCode": str})
        cancels = q_df.loc[
            (q_df["quarantine_reason"] == "CANCELLED_OR_NON_POSITIVE_QTY")
            & q_df["InvoiceNo"].astype(str).str.upper().str.startswith("C")
            & q_df["CustomerID"].notna()
        ].copy()
        cancels["cancel_amt"] = -cancels["line_amount_raw"].astype(float)
    elif raw_path.exists():
        r_df = pd.read_csv(raw_path, dtype={"InvoiceNo": str, "StockCode": str})
        cancels = r_df.loc[
            r_df["CustomerID"].notna()
            & r_df["InvoiceNo"].astype(str).str.upper().str.startswith("C")
            & (r_df["UnitPrice"] > 0)
        ].drop_duplicates().copy()
        cancels["cancel_amt"] = -(cancels["Quantity"] * cancels["UnitPrice"])
    else:
        cancels = pd.DataFrame(columns=["CustomerID", "cancel_amt"])

    if not cancels.empty:
        cancels["customer_id"] = pd.to_numeric(cancels["CustomerID"], errors="coerce").astype("Int64")
        seg_cancels = (
            cancels.merge(rfm[["customer_id", "segment_code"]], on="customer_id", how="inner")
            .groupby("segment_code", as_index=False)["cancel_amt"]
            .sum()
        )
        ret_df = seg_summary.merge(seg_cancels, on="segment_code", how="left")
        ret_df["cancel_amt"] = ret_df["cancel_amt"].fillna(0.0)
        ret_df["calc_return_rate_pct"] = np.where(
            ret_df["gross_revenue"] > 0,
            (ret_df["cancel_amt"] / ret_df["gross_revenue"] * 100.0).round(2),
            0.0,
        )
    else:
        ret_df = seg_summary.copy()
        ret_df["calc_return_rate_pct"] = ret_df["return_rate_pct"]

    ret_ord = ret_df.sort_values("calc_return_rate_pct", ascending=True)
    ret_colors = [SEGMENT_BY_CODE[c].color_hex for c in ret_ord["segment_code"]]
    b_ret = ax2.barh(ret_ord["segment_name"], ret_ord["calc_return_rate_pct"], color=ret_colors, height=0.58)
    for bar in b_ret:
        ax2.text(bar.get_width() + 0.8, bar.get_y() + bar.get_height() / 2, f"{bar.get_width():.2f}%", va="center", fontsize=8.8)
    max_ret = float(ret_ord["calc_return_rate_pct"].max()) if not ret_ord.empty else 50.0
    ax2.set_xlim(0, max(max_ret * 1.22, 10.0))
    ax2.set_xlabel("Quarantined 'C' Cancellations / Positive Revenue (%)")
    ax2.set_title("Cancellation Return Rate (%) by Segment")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(axis="x", linestyle="--", alpha=0.35)

    plt.tight_layout()
    fig.savefig(FIGURES_DIR / "05_international_markets_and_returns.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def generate_interactive_html_dashboard(
    star_tables: dict[str, pd.DataFrame],
    audit_df: pd.DataFrame,
) -> None:
    """Build a standalone interactive HTML dashboard with slicers and customer drill-down."""
    DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)
    rfm = star_tables["fact_customer_rfm"].copy()
    dim_country = star_tables["dim_country"]
    fact_sales = star_tables["fact_sales_transactions"]
    dim_date = star_tables["dim_date"]

    rfm = rfm.merge(
        dim_country[["country_name", "region_group"]],
        left_on="primary_country_name",
        right_on="country_name",
        how="left",
    )
    audit_ids = set(int(x) for x in audit_df["customer_id"].tolist())
    rfm["in_20_audit"] = rfm["customer_id"].isin(audit_ids).astype(int)

    # Pre-aggregate monthly revenue by country & segment for responsive slicing
    monthly_df = (
        fact_sales.merge(dim_date[["date_sk", "year_month"]], on="date_sk", how="left")
        .merge(rfm[["customer_sk", "primary_country_name", "segment_code"]], on="customer_sk", how="left")
        .groupby(["year_month", "primary_country_name", "segment_code"], as_index=False)["line_amount"]
        .sum()
    )
    monthly_df["line_amount"] = monthly_df["line_amount"].round(2)

    cust_records = rfm[
        [
            "customer_id",
            "primary_country_name",
            "region_group",
            "recency_days",
            "frequency_orders",
            "refund_orders",
            "gross_revenue",
            "refund_amount",
            "net_monetary",
            "r_score",
            "f_score",
            "m_score",
            "rfm_code",
            "segment_code",
            "segment_name",
            "is_single_order",
            "has_refund",
            "in_20_audit",
        ]
    ].to_dict(orient="records")

    segment_meta = [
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

    payload = {
        "customers": cust_records,
        "segments": segment_meta,
        "monthly": monthly_df.to_dict(orient="records"),
    }

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Customer RFM Segmentation Dashboard</title>
<script src="https://cdn.plot.ly/plotly-2.32.0.min.js"></script>
<style>
  :root {{
    --bg: #f1f5f9;
    --card: #ffffff;
    --border: #cbd5e1;
    --text: #0f172a;
    --muted: #475569;
    --accent: #0f766e;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 20px 28px;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: var(--bg); color: var(--text);
  }}
  .header {{
    display: flex; justify-content: space-between; align-items: flex-end;
    border-bottom: 2px solid #cbd5e1; padding-bottom: 12px; margin-bottom: 16px;
  }}
  .header h1 {{ margin: 0; font-size: 22px; }}
  .header p {{ margin: 4px 0 0; color: var(--muted); font-size: 13px; }}
  .slicers {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
    gap: 12px; margin-bottom: 16px; background: var(--card); padding: 14px;
    border: 1px solid var(--border); border-radius: 8px;
  }}
  .slicer label {{ display: block; font-size: 11px; font-weight: 700; color: var(--muted); text-transform: uppercase; margin-bottom: 4px; }}
  .slicer select, .slicer button {{
    width: 100%; padding: 7px 10px; border: 1px solid #94a3b8; border-radius: 6px;
    font-size: 13px; background: #fff; color: var(--text);
  }}
  .slicer button {{ background: #0f172a; color: #fff; cursor: pointer; font-weight: 600; border: none; margin-top: 17px; }}
  .kpis {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
    gap: 12px; margin-bottom: 16px;
  }}
  .kpi {{
    background: var(--card); border: 1px solid var(--border); border-radius: 8px;
    padding: 12px 14px; border-left: 4px solid var(--accent);
  }}
  .kpi .lbl {{ font-size: 11px; text-transform: uppercase; color: var(--muted); font-weight: 600; }}
  .kpi .val {{ font-size: 21px; font-weight: 700; margin-top: 4px; }}
  .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-bottom: 14px; }}
  .card {{
    background: var(--card); border: 1px solid var(--border); border-radius: 8px;
    padding: 14px;
  }}
  .card h3 {{ margin: 0 0 8px; font-size: 14px; color: var(--text); }}
  .chart {{ width: 100%; height: 340px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; }}
  th, td {{ padding: 7px 9px; border-bottom: 1px solid #e2e8f0; text-align: left; }}
  th {{ background: #f8fafc; font-weight: 700; color: #334155; position: sticky; top: 0; }}
  tr:hover {{ background: #f8fafc; }}
  .table-wrap {{ max-height: 360px; overflow-y: auto; }}
  .badge {{ display: inline-block; padding: 2px 7px; border-radius: 10px; font-size: 11px; color: #fff; font-weight: 600; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  @media (max-width: 900px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>
<div class="header">
  <div>
    <h1>Customer RFM Segmentation Executive Dashboard</h1>
    <p>Online Retail Transactions (Dec 2010 - Dec 2011) | Snapshot: 2011-12-10 | Oracle NTILE(5) Parity</p>
  </div>
  <div style="font-size:12px; color:#475569;">Interactive Preview (Power BI Companion)</div>
</div>

<div class="slicers">
  <div class="slicer">
    <label for="fCountry">Country</label>
    <select id="fCountry"><option value="ALL">All Countries (37)</option></select>
  </div>
  <div class="slicer">
    <label for="fSegment">RFM Segment</label>
    <select id="fSegment"><option value="ALL">All Segments (6)</option></select>
  </div>
  <div class="slicer">
    <label for="fOrderTier">Order Tier</label>
    <select id="fOrderTier">
      <option value="ALL">All Customers</option>
      <option value="SINGLE">Single-Order Only (F=1)</option>
      <option value="REPEAT">Repeat Buyers (F>=2)</option>
    </select>
  </div>
  <div class="slicer">
    <label for="fRefund">Refund Exposure</label>
    <select id="fRefund">
      <option value="ALL">All</option>
      <option value="WITH_REFUND">Has Refund</option>
      <option value="NO_REFUND">No Refund</option>
      <option value="AUDIT_20">20-Customer Audit Cohort</option>
    </select>
  </div>
  <div class="slicer">
    <button id="btnReset">Reset Slicers</button>
  </div>
</div>

<div class="kpis">
  <div class="kpi"><div class="lbl">Customers</div><div class="val" id="kCust">-</div></div>
  <div class="kpi"><div class="lbl">Net Revenue</div><div class="val" id="kNet">-</div></div>
  <div class="kpi"><div class="lbl">Gross Revenue</div><div class="val" id="kGross">-</div></div>
  <div class="kpi"><div class="lbl">Refunds (Return %)</div><div class="val" id="kRefund">-</div></div>
  <div class="kpi"><div class="lbl">Avg Recency (Days)</div><div class="val" id="kRec">-</div></div>
  <div class="kpi"><div class="lbl">Avg Frequency (Orders)</div><div class="val" id="kFreq">-</div></div>
</div>

<div class="grid-2">
  <div class="card"><h3>Segment Size & Net Revenue (Click Bar to Drill Down)</h3><div id="chartSegRev" class="chart"></div></div>
  <div class="card"><h3>R-Score x F-Score Customer Grid</h3><div id="chartHeatmap" class="chart"></div></div>
</div>

<div class="grid-2">
  <div class="card"><h3>Monthly Net Revenue Trend by Segment</h3><div id="chartMonthly" class="chart"></div></div>
  <div class="card"><h3>Segment Action Matrix (Preserves Empty Segments)</h3><div class="table-wrap"><table id="tblSegments"><thead><tr><th>Segment</th><th class="num">Customers</th><th class="num">Share %</th><th class="num">Net Revenue</th><th class="num">Rev %</th><th class="num">Avg Recency</th><th class="num">Avg Freq</th></tr></thead><tbody></tbody></table></div></div>
</div>

<div class="card">
  <h3>Customer Drill-Down (Top 100 Filtered Customers by Net Revenue)</h3>
  <div class="table-wrap">
    <table id="tblCustomers">
      <thead>
        <tr>
          <th>CustomerID</th><th>Country</th><th>Segment</th><th>RFM</th>
          <th class="num">Recency (d)</th><th class="num">Orders</th><th class="num">Refunds</th>
          <th class="num">Gross (GBP)</th><th class="num">Refund (GBP)</th><th class="num">Net (GBP)</th><th>Audit</th>
        </tr>
      </thead>
      <tbody></tbody>
    </table>
  </div>
</div>

<script>
const DATA = {json.dumps(payload)};
const segMap = Object.fromEntries(DATA.segments.map(s => [s.segment_code, s]));

const fCountry = document.getElementById("fCountry");
const fSegment = document.getElementById("fSegment");
const fOrderTier = document.getElementById("fOrderTier");
const fRefund = document.getElementById("fRefund");

const countries = [...new Set(DATA.customers.map(c => c.primary_country_name))].sort();
countries.forEach(c => {{
  const opt = document.createElement("option");
  opt.value = c; opt.textContent = c;
  fCountry.appendChild(opt);
}});
DATA.segments.forEach(s => {{
  const opt = document.createElement("option");
  opt.value = s.segment_code; opt.textContent = s.segment_name;
  fSegment.appendChild(opt);
}});

function fmtGBP(n) {{
  return "GBP " + n.toLocaleString("en-US", {{minimumFractionDigits: 2, maximumFractionDigits: 2}});
}}

function render() {{
  const cVal = fCountry.value;
  const sVal = fSegment.value;
  const oVal = fOrderTier.value;
  const rVal = fRefund.value;

  const filtered = DATA.customers.filter(c => {{
    if (cVal !== "ALL" && c.primary_country_name !== cVal) return false;
    if (sVal !== "ALL" && c.segment_code !== sVal) return false;
    if (oVal === "SINGLE" && c.is_single_order !== 1) return false;
    if (oVal === "REPEAT" && c.is_single_order !== 0) return false;
    if (rVal === "WITH_REFUND" && c.has_refund !== 1) return false;
    if (rVal === "NO_REFUND" && c.has_refund !== 0) return false;
    if (rVal === "AUDIT_20" && c.in_20_audit !== 1) return false;
    return true;
  }});

  const nCust = filtered.length;
  const net = filtered.reduce((a, b) => a + b.net_monetary, 0);
  const gross = filtered.reduce((a, b) => a + b.gross_revenue, 0);
  const ref = filtered.reduce((a, b) => a + b.refund_amount, 0);
  const retPct = gross > 0 ? (ref / gross * 100) : 0;
  const avgRec = nCust > 0 ? filtered.reduce((a, b) => a + b.recency_days, 0) / nCust : 0;
  const avgFreq = nCust > 0 ? filtered.reduce((a, b) => a + b.frequency_orders, 0) / nCust : 0;

  document.getElementById("kCust").textContent = nCust.toLocaleString();
  document.getElementById("kNet").textContent = fmtGBP(net);
  document.getElementById("kGross").textContent = fmtGBP(gross);
  document.getElementById("kRefund").textContent = fmtGBP(ref) + " (" + retPct.toFixed(1) + "%)";
  document.getElementById("kRec").textContent = avgRec.toFixed(1);
  document.getElementById("kFreq").textContent = avgFreq.toFixed(2);

  // Segment summary preserving empty segments (0 count & 0 revenue)
  const segRows = DATA.segments.map(s => {{
    const sub = filtered.filter(c => c.segment_code === s.segment_code);
    const cnt = sub.length;
    const sNet = sub.reduce((a, b) => a + b.net_monetary, 0);
    const sRec = cnt > 0 ? sub.reduce((a, b) => a + b.recency_days, 0) / cnt : 0;
    const sFreq = cnt > 0 ? sub.reduce((a, b) => a + b.frequency_orders, 0) / cnt : 0;
    return {{
      ...s,
      count: cnt,
      net: sNet,
      cust_pct: nCust > 0 ? cnt / nCust * 100 : 0,
      rev_pct: Math.abs(net) > 1e-9 ? sNet / net * 100 : 0,
      avg_rec: sRec,
      avg_freq: sFreq
    }};
  }});

  // Chart 1: Segment Net Revenue & Customers
  Plotly.newPlot("chartSegRev", [
    {{
      x: segRows.map(s => s.segment_name),
      y: segRows.map(s => s.net),
      type: "bar",
      name: "Net Revenue (GBP)",
      marker: {{color: segRows.map(s => s.color_hex)}},
      customdata: segRows.map(s => [s.segment_code, s.count, s.rev_pct.toFixed(1)]),
      hovertemplate: "%{{x}}<br>Net Revenue: GBP %{{y:,.2f}} (%{{customdata[2]}}%)<br>Customers: %{{customdata[1]:,}}<extra></extra>"
    }}
  ], {{
    margin: {{t: 16, r: 16, b: 55, l: 65}},
    yaxis: {{title: "Net Revenue (GBP)"}}
  }}, {{displayModeBar: false, responsive: true}});

  document.getElementById("chartSegRev").on("plotly_click", ev => {{
    const code = ev.points[0].customdata[0];
    fSegment.value = (fSegment.value === code) ? "ALL" : code;
    render();
  }});

  // Chart 2: R x F Heatmap
  const rVals = [5, 4, 3, 2, 1];
  const fVals = [1, 2, 3, 4, 5];
  const z = rVals.map(r => fVals.map(f => filtered.filter(c => c.r_score === r && c.f_score === f).length));
  Plotly.newPlot("chartHeatmap", [{{
    z: z,
    x: fVals.map(f => "F=" + f),
    y: rVals.map(r => "R=" + r),
    type: "heatmap",
    colorscale: "YlGnBu",
    text: z.map(row => row.map(v => v.toString())),
    texttemplate: "%{{text}}",
    hovertemplate: "%{{y}}, %{{x}}<br>Customers: %{{z}}<extra></extra>"
  }}], {{margin: {{t: 16, r: 20, b: 40, l: 45}}}}, {{displayModeBar: false, responsive: true}});

  // Chart 3: Monthly Revenue Trend
  const months = [...new Set(DATA.monthly.map(m => m.year_month))].sort();
  const monthlyTraces = DATA.segments.map(s => {{
    if (sVal !== "ALL" && sVal !== s.segment_code) return null;
    const ys = months.map(m =>
      DATA.monthly
        .filter(row => row.year_month === m && row.segment_code === s.segment_code && (cVal === "ALL" || row.primary_country_name === cVal))
        .reduce((a, b) => a + b.line_amount, 0)
    );
    return {{x: months, y: ys, type: "bar", name: s.segment_name, marker: {{color: s.color_hex}}}};
  }}).filter(Boolean);
  Plotly.newPlot("chartMonthly", monthlyTraces, {{
    barmode: "stack", margin: {{t: 16, r: 16, b: 55, l: 65}}, yaxis: {{title: "Net Revenue (GBP)"}}
  }}, {{displayModeBar: false, responsive: true}});

  // Segment Table
  const segBody = document.querySelector("#tblSegments tbody");
  segBody.innerHTML = segRows.map(s => `
    <tr>
      <td><span class="badge" style="background:${{s.color_hex}}">${{s.segment_name}}</span></td>
      <td class="num">${{s.count.toLocaleString()}}</td>
      <td class="num">${{s.cust_pct.toFixed(1)}}%</td>
      <td class="num">${{s.net.toLocaleString("en-US", {{minimumFractionDigits:2, maximumFractionDigits:2}})}}</td>
      <td class="num">${{s.rev_pct.toFixed(1)}}%</td>
      <td class="num">${{s.count ? s.avg_rec.toFixed(1) : "-"}}</td>
      <td class="num">${{s.count ? s.avg_freq.toFixed(2) : "-"}}</td>
    </tr>
  `).join("");

  // Customer Drill-Down Table (top 100)
  const topCusts = [...filtered].sort((a, b) => b.net_monetary - a.net_monetary).slice(0, 100);
  const custBody = document.querySelector("#tblCustomers tbody");
  custBody.innerHTML = topCusts.map(c => {{
    const sp = segMap[c.segment_code];
    return `
      <tr>
        <td>${{c.customer_id}}</td>
        <td>${{c.primary_country_name}}</td>
        <td><span class="badge" style="background:${{sp.color_hex}}">${{c.segment_name}}</span></td>
        <td>${{c.rfm_code}}</td>
        <td class="num">${{c.recency_days}}</td>
        <td class="num">${{c.frequency_orders}}</td>
        <td class="num">${{c.refund_orders}}</td>
        <td class="num">${{c.gross_revenue.toFixed(2)}}</td>
        <td class="num">${{c.refund_amount.toFixed(2)}}</td>
        <td class="num"><strong>${{c.net_monetary.toFixed(2)}}</strong></td>
        <td>${{c.in_20_audit ? "20-Audit" : ""}}</td>
      </tr>
    `;
  }}).join("");
}}

[fCountry, fSegment, fOrderTier, fRefund].forEach(el => el.addEventListener("change", render));
document.getElementById("btnReset").addEventListener("click", () => {{
  fCountry.value = "ALL"; fSegment.value = "ALL"; fOrderTier.value = "ALL"; fRefund.value = "ALL"; render();
}});
render();
</script>
</body>
</html>
"""
    (DASHBOARD_DIR / "index.html").write_text(html_content, encoding="utf-8")


def main() -> None:
    metrics_path = REPORTS_DIR / "pipeline_metrics.json"
    with open(metrics_path, encoding="utf-8") as fh:
        metrics = json.load(fh)

    star_tables = {
        name: pd.read_csv(STAR_SCHEMA_DIR / f"{name}.csv")
        for name in [
            "dim_country",
            "dim_date",
            "dim_product",
            "dim_rfm_segment",
            "dim_customer",
            "fact_sales_transactions",
            "fact_customer_rfm",
        ]
    }
    seg_summary = pd.read_csv(REPORTS_DIR / "rfm_segment_summary.csv")
    audit_df = pd.read_csv(REPORTS_DIR / "manual_verification_20_customers.csv")

    generate_star_schema_diagram(star_tables)
    generate_analytical_charts(metrics["data_quality"], star_tables, seg_summary)
    generate_interactive_html_dashboard(star_tables, audit_df)
    print("Generated star-schema diagrams, 5 analytical figures, and dashboard/index.html.")


if __name__ == "__main__":
    main()
