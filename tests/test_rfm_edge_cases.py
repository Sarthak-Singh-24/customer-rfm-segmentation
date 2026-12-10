"""Unit and integration tests covering required RFM edge cases and SQL parity."""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import pytest

from rfm.audit import recompute_hand_rfm, select_audit_customers
from rfm.cleaning import build_star_schema, clean_transactions
from rfm.config import DATA_RAW_DIR, RFM_SEGMENTS
from rfm.scoring import compute_rfm_scores, summarize_segments
from rfm.sql_runner import verify_sql_parity


def _make_tx(rows: list[tuple]) -> pd.DataFrame:
    return pd.DataFrame(
        rows,
        columns=[
            "InvoiceNo",
            "StockCode",
            "Description",
            "Quantity",
            "InvoiceDate",
            "UnitPrice",
            "CustomerID",
            "Country",
        ],
    )


def test_single_order_customers_and_refund_handling() -> None:
    """Verify single-order counts, bad-row exclusions, and non-merchandise filtering."""
    raw = _make_tx(
        [
            # Customer 101: 1 purchase order (2 line items -> F must be 1, not 2) + 1 cancellation later (excluded)
            ("500001", "85123A", "LANTERN", 6, "2024-01-10 10:00:00", 10.0, 101, "United Kingdom"),
            ("500001", "85123B", "HOLDER", 4, "2024-01-10 10:00:00", 10.0, 101, "United Kingdom"),
            ("C500002", "85123A", "LANTERN", -3, "2024-01-25 12:00:00", 10.0, 101, "United Kingdom"),
            # Customer 102: 1 purchase + lowercase 'c' cancellation + Qty<=0 + UnitPrice<=0 (all bad rows excluded)
            ("500003", "22423", "CAKESTAND", 5, "2024-01-05 09:00:00", 20.0, 102, "United Kingdom"),
            ("c500004", "22423", "CAKESTAND", -5, "2024-01-06 09:00:00", 20.0, 102, "United Kingdom"),
            ("500012", "22423", "CAKESTAND", 0, "2024-01-07 09:00:00", 20.0, 102, "United Kingdom"),
            ("500013", "22423", "CAKESTAND", 2, "2024-01-07 09:00:00", 0.0, 102, "United Kingdom"),
            # Customer 103: repeat multi-order customer (most recent -> R=5)
            ("500005", "22423", "CAKESTAND", 4, "2024-01-01 09:00:00", 20.0, 103, "France"),
            ("500006", "22423", "CAKESTAND", 6, "2024-01-15 09:00:00", 20.0, 103, "France"),
            ("500007", "22423", "CAKESTAND", 5, "2024-01-29 09:00:00", 20.0, 103, "France"),
            # Customer 104: recent single-order buyer + non-merchandise codes ('POST', lowercase 'm', 'D')
            ("500008", "22423", "CAKESTAND", 2, "2024-01-28 11:00:00", 15.0, 104, "Germany"),
            ("500011", " POST ", "POSTAGE", 1, "2024-01-20 10:00:00", 18.0, 104, "Germany"),
            ("500014", "m", "Manual", 1, "2024-01-20 10:00:00", 25.0, 104, "Germany"),
            ("500015", "D", "Discount", 1, "2024-01-20 10:00:00", 5.0, 104, "Germany"),
            # Customer 105: cancellation-only account -> excluded completely
            ("C500009", "22423", "CAKESTAND", -2, "2024-01-02 10:00:00", 15.0, 105, "United Kingdom"),
            # Null and blank CustomerID -> quarantined
            ("500010", "22423", "CAKESTAND", 1, "2024-01-20 10:00:00", 15.0, None, "United Kingdom"),
            ("500016", "22423", "CAKESTAND", 1, "2024-01-20 10:00:00", 15.0, "   ", "United Kingdom"),
        ]
    )

    cleaned = clean_transactions(raw)
    assert set(cleaned.clean_transactions["CustomerID"].unique()) == {101, 102, 103, 104}
    reasons = set(cleaned.quarantine_transactions["quarantine_reason"])
    assert {"MISSING_CUSTOMER_ID", "CANCELLED_OR_NON_POSITIVE_QTY", "NON_POSITIVE_UNIT_PRICE", "NON_MERCHANDISE_STOCK_CODE"} <= reasons

    rfm = compute_rfm_scores(cleaned.clean_transactions)
    # Also verify compute_rfm_scores called directly on unfiltered raw data produces identical RFM
    rfm_direct = compute_rfm_scores(raw)
    pd.testing.assert_frame_equal(rfm, rfm_direct)

    c101 = rfm.loc[rfm["customer_id"] == 101].iloc[0]
    assert int(c101["frequency_orders"]) == 1
    assert int(c101["is_single_order"]) == 1
    assert float(c101["net_monetary"]) == 100.0
    # Snapshot date is max clean timestamp date (2024-01-29) + 1 day = 2024-01-30 -> 2024-01-10 => 20 days
    assert int(c101["recency_days"]) == 20

    # Lowest recency gets highest R score; highest recency gets lowest R score
    c103 = rfm.loc[rfm["customer_id"] == 103].iloc[0]
    c102 = rfm.loc[rfm["customer_id"] == 102].iloc[0]
    assert int(c103["recency_days"]) == 1
    assert int(c103["r_score"]) > int(c102["r_score"])
    assert float(c102["net_monetary"]) == 100.0
    assert (rfm["net_monetary"] > 0).all()

    star = build_star_schema(cleaned.clean_transactions, rfm)
    parity = verify_sql_parity(star)
    assert parity["exact_score_segment_mismatches"] == 0


def test_ntile_ties_and_empty_segments_with_sql_parity() -> None:
    """Verify deterministic NTILE(5) tie splitting, empty segment preservation, and SQL parity."""
    rows = []
    # 12 customers with heavy ties on frequency=1 and identical recency/spend pairs
    for idx, cid in enumerate(range(1001, 1013)):
        if idx < 6:
            # 6 tied single-order customers on exact same date & spend
            rows.append(("600" + str(idx), "10001", "ITEM A", 1, "2024-02-01 10:00:00", 10.0, cid, "United Kingdom"))
        elif idx < 9:
            # 3 mid customers (2 orders)
            rows.append(("610" + str(idx), "10001", "ITEM A", 3, "2024-02-10 10:00:00", 20.0, cid, "United Kingdom"))
            rows.append(("620" + str(idx), "10001", "ITEM A", 3, "2024-02-20 10:00:00", 20.0, cid, "United Kingdom"))
        else:
            # 3 frequent high-spend recent champions (4 orders)
            for k in range(4):
                rows.append((f"6{k}0{idx}", "10001", "ITEM A", 5, f"2024-03-0{k+1} 10:00:00", 50.0, cid, "France"))

    raw = _make_tx(rows)
    cleaned = clean_transactions(raw)
    rfm = compute_rfm_scores(cleaned.clean_transactions)
    star = build_star_schema(cleaned.clean_transactions, rfm)
    summary = summarize_segments(star["fact_customer_rfm"])

    # Every customer assigned a valid segment, and >= 2 populated while preserving all 6 in summary
    assert len(rfm) == 12
    assert rfm["segment_code"].isna().sum() == 0
    assert len(summary) == len(RFM_SEGMENTS)
    assert (summary["customer_count"] == 0).any(), "Expected at least one empty segment in synthetic fixture"
    empty_rows = summary.loc[summary["customer_count"] == 0]
    assert (empty_rows["net_revenue"] == 0.0).all()
    assert (empty_rows["revenue_share_pct"] == 0.0).all()

    # Exact parity against SQLite NTILE(5) and VW_RFM_SEGMENT_SUMMARY
    parity = verify_sql_parity(star)
    assert parity["exact_score_segment_mismatches"] == 0
    assert parity["total_segments_in_sql_view"] == len(RFM_SEGMENTS)
    sql_sum = parity["sql_segment_summary"]
    assert (sql_sum.loc[sql_sum["customer_count"] == 0, "net_revenue"] == 0.0).all()


def test_real_dataset_acceptance_criteria_and_20_customer_audit() -> None:
    """Verify measurable acceptance criteria on the real UCI Online Retail dataset."""
    raw_csv = DATA_RAW_DIR / "online_retail_raw.csv"
    assert raw_csv.exists(), "Raw CSV cache missing; run scripts/download_data.py"

    raw = pd.read_csv(raw_csv, dtype={"InvoiceNo": str, "StockCode": str})
    cleaned = clean_transactions(raw)
    rfm = compute_rfm_scores(cleaned.clean_transactions)
    star = build_star_schema(cleaned.clean_transactions, rfm)
    summary = summarize_segments(star["fact_customer_rfm"])

    # Acceptance Criteria 1: Every customer assigned one of at least 4 segments
    assert rfm["segment_code"].isna().sum() == 0
    populated_segments = int((summary["customer_count"] > 0).sum())
    assert populated_segments >= 4

    # Acceptance Criteria 2: Star schema reconciliation (fact revenue == RFM net revenue)
    fact_net = round(float(star["fact_sales_transactions"]["line_amount"].sum()), 2)
    rfm_net = round(float(star["fact_customer_rfm"]["net_monetary"].sum()), 2)
    assert abs(fact_net - rfm_net) < 0.01

    # Acceptance Criteria 3: Hand-check of 20 stratified customers matches 20/20
    cohort = select_audit_customers(star["fact_customer_rfm"])
    assert len(cohort) == 20
    audit_df, _ = recompute_hand_rfm(cleaned.clean_transactions, star["fact_customer_rfm"], cohort)
    assert len(audit_df) == 20
    assert int(audit_df["exact_match"].sum()) == 20

    # Acceptance Criteria 4: Full SQL NTILE(5) parity across all 4,334 customers
    parity = verify_sql_parity(star)
    assert parity["exact_score_segment_mismatches"] == 0
    assert parity["countries_with_empty_segments"] > 0
