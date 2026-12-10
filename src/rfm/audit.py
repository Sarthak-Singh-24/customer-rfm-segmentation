"""20-customer manual audit cohort selection, independent recomputation, and Excel export."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
import pandas as pd

from rfm.scoring import assign_segment_code


def select_audit_customers(rfm_df: pd.DataFrame) -> list[dict[str, Any]]:
    """Select 20 stratified customers spanning single-order, refunds, ties, and segment extremes."""
    selected_ids: set[int] = set()
    audit_cohort: list[dict[str, Any]] = []

    def pick_one(mask: pd.Series, case_label: str, sort_col: str = "customer_id", ascending: bool = True) -> None:
        pool = rfm_df.loc[mask & (~rfm_df["customer_id"].isin(selected_ids))].sort_values(
            [sort_col, "customer_id"], ascending=[ascending, True]
        )
        if pool.empty:
            return
        cid = int(pool.iloc[0]["customer_id"])
        selected_ids.add(cid)
        audit_cohort.append({"customer_id": cid, "audit_case": case_label})

    # 1-2: Champions (top spend + highest order frequency)
    pick_one(
        rfm_df["segment_code"] == "CHAMPIONS",
        "Champion (top net revenue)",
        sort_col="net_monetary",
        ascending=False,
    )
    pick_one(
        rfm_df["segment_code"] == "CHAMPIONS",
        "Champion (highest order count)",
        sort_col="frequency_orders",
        ascending=False,
    )

    # 3-4: Single-order customers (including F=1 tie split across f_score 1 and 2)
    pick_one(
        (rfm_df["is_single_order"] == 1) & (rfm_df["f_score"] == 1),
        "Single-order (F=1, NTILE f_score=1)",
        sort_col="recency_days",
        ascending=False,
    )
    pick_one(
        (rfm_df["is_single_order"] == 1) & (rfm_df["f_score"] == 2),
        "Single-order (F=1, NTILE f_score=2 tie split)",
        sort_col="recency_days",
        ascending=True,
    )

    # 5-7: High-value At Risk + Minimum positive spend + Mid-tier Loyal
    pick_one(
        rfm_df["segment_code"] == "AT_RISK",
        "At-Risk (top lapsed spend)",
        sort_col="net_monetary",
        ascending=False,
    )
    pick_one(
        rfm_df["net_monetary"] > 0,
        "Minimum positive spend (M=1)",
        sort_col="net_monetary",
        ascending=True,
    )
    pick_one(
        rfm_df["segment_code"] == "LOYAL",
        "Loyal Customers (high frequency)",
        sort_col="frequency_orders",
        ascending=False,
    )

    # 8-9: Frequency = 2 tie boundary spanning f_score 2 and 3
    pick_one(
        (rfm_df["frequency_orders"] == 2) & (rfm_df["f_score"] == 2),
        "Frequency=2 tie boundary (f_score=2)",
        sort_col="net_monetary",
        ascending=False,
    )
    pick_one(
        (rfm_df["frequency_orders"] == 2) & (rfm_df["f_score"] == 3),
        "Frequency=2 tie boundary (f_score=3)",
        sort_col="net_monetary",
        ascending=True,
    )

    # 10-11: Exact Recency tie across r_score boundary (find recency_days appearing in >1 r_score)
    r_multi = rfm_df.groupby("recency_days")["r_score"].nunique()
    tie_r_vals = r_multi[r_multi > 1].index.tolist()
    if tie_r_vals:
        tie_r = int(tie_r_vals[0])
        scores_for_r = sorted(rfm_df.loc[rfm_df["recency_days"] == tie_r, "r_score"].unique())
        pick_one(
            (rfm_df["recency_days"] == tie_r) & (rfm_df["r_score"] == scores_for_r[0]),
            f"Recency={tie_r}d tie boundary (r_score={scores_for_r[0]})",
        )
        pick_one(
            (rfm_df["recency_days"] == tie_r) & (rfm_df["r_score"] == scores_for_r[-1]),
            f"Recency={tie_r}d tie boundary (r_score={scores_for_r[-1]})",
        )

    # 12-15: Representative coverage of remaining segments (Loyal, Potential Loyalist, Needs Attention, Hibernating)
    for seg_code, desc in [
        ("LOYAL", "Loyal Customers representative"),
        ("POTENTIAL_LOYALIST", "Potential Loyalists (recent low-freq)"),
        ("NEEDS_ATTENTION", "Needs Attention representative"),
        ("HIBERNATING", "Hibernating representative"),
    ]:
        pick_one(rfm_df["segment_code"] == seg_code, desc, sort_col="net_monetary", ascending=False)

    # 16-20: Fill up to exactly 20 with international market + low-spend single-order + tie examples
    extra_queries = [
        ((rfm_df["primary_country_name"] != "United Kingdom") & (rfm_df["segment_code"] == "CHAMPIONS"), "International Champion"),
        ((rfm_df["primary_country_name"] != "United Kingdom") & (rfm_df["is_single_order"] == 1), "International single-order"),
        (rfm_df["segment_code"] == "AT_RISK", "At-Risk (repeat lapsed buyer)"),
        ((rfm_df["segment_code"] == "POTENTIAL_LOYALIST") & (rfm_df["is_single_order"] == 1), "Recent single-order Potential Loyalist"),
        ((rfm_df["segment_code"] == "HIBERNATING") & (rfm_df["is_single_order"] == 1), "Lapsed single-order Hibernating"),
        (rfm_df["segment_code"] == "NEEDS_ATTENTION", "Needs Attention (single-order UK)"),
    ]
    for mask, desc in extra_queries:
        if len(audit_cohort) < 20:
            pick_one(mask, desc)

    # Safety fill if dataset is tiny
    while len(audit_cohort) < min(20, len(rfm_df)):
        pick_one(pd.Series(True, index=rfm_df.index), "Additional audit sample")

    return audit_cohort


def recompute_hand_rfm(
    clean_df: pd.DataFrame,
    rfm_df: pd.DataFrame,
    audit_cohort: list[dict[str, Any]],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Recompute R, F, M from raw cleaned lines independently for the 20 audit customers.

    Also computes the exact NTILE(5) bin edges (rank positions in the full cohort) so the
    hand-check proves exact score and segment parity against both Python and SQL.
    """
    snapshot_ts = pd.to_datetime(clean_df["InvoiceDate"]).max().normalize() + pd.Timedelta(days=1)

    # Exact rank positions in the full population for hand verification of NTILE(5)
    n_total = len(rfm_df)
    base_size, rem = divmod(n_total, 5)

    def bin_for_pos(pos_1_based: int) -> int:
        cum = 0
        for b in range(1, 6):
            cum += base_size + (1 if b <= rem else 0)
            if pos_1_based <= cum:
                return b
        return 5

    r_sorted = rfm_df.sort_values(["recency_days", "customer_id"], ascending=[False, True]).reset_index(drop=True)
    r_pos_map = {int(cid): idx + 1 for idx, cid in enumerate(r_sorted["customer_id"])}

    f_sorted = rfm_df.sort_values(["frequency_orders", "customer_id"], ascending=[True, True]).reset_index(drop=True)
    f_pos_map = {int(cid): idx + 1 for idx, cid in enumerate(f_sorted["customer_id"])}

    m_sorted = rfm_df.sort_values(["net_monetary", "customer_id"], ascending=[True, True]).reset_index(drop=True)
    m_pos_map = {int(cid): idx + 1 for idx, cid in enumerate(m_sorted["customer_id"])}

    audit_ids = [item["customer_id"] for item in audit_cohort]
    raw_lines = (
        clean_df.loc[clean_df["CustomerID"].isin(audit_ids)]
        .copy()
        .sort_values(["CustomerID", "InvoiceDate", "InvoiceNo", "StockCode"])
        .reset_index(drop=True)
    )
    raw_lines["CustomerID"] = raw_lines["CustomerID"].astype("int64")
    raw_lines["InvoiceDate"] = pd.to_datetime(raw_lines["InvoiceDate"])
    raw_lines["line_amount"] = (raw_lines["Quantity"] * raw_lines["UnitPrice"]).round(2)
    raw_lines["is_cancellation"] = raw_lines["InvoiceNo"].astype(str).str.startswith("C")

    rows: list[dict[str, Any]] = []
    for entry in audit_cohort:
        cid = int(entry["customer_id"])
        cust_lines = raw_lines.loc[raw_lines["CustomerID"] == cid]
        pos_lines = cust_lines.loc[~cust_lines["is_cancellation"] & (cust_lines["Quantity"] > 0)]
        cancel_lines = cust_lines.loc[cust_lines["is_cancellation"]]

        last_purchase = pos_lines["InvoiceDate"].max()
        hand_recency = int((snapshot_ts - last_purchase.normalize()).days)
        hand_freq = int(pos_lines["InvoiceNo"].nunique())
        hand_cancel_orders = int(cancel_lines["InvoiceNo"].nunique())
        hand_gross = round(float(pos_lines["line_amount"].sum()), 2) + 0.0
        hand_refund = round(float(-cancel_lines["line_amount"].sum()), 2) + 0.0
        hand_net = round(float(cust_lines["line_amount"].sum()), 2) + 0.0

        r_rank = r_pos_map[cid]
        f_rank = f_pos_map[cid]
        m_rank = m_pos_map[cid]
        hand_r_score = bin_for_pos(r_rank)
        hand_f_score = bin_for_pos(f_rank)
        hand_m_score = bin_for_pos(m_rank)
        hand_seg = assign_segment_code(hand_r_score, hand_f_score, hand_m_score)

        pipe_row = rfm_df.loc[rfm_df["customer_id"] == cid].iloc[0]

        exact_match = (
            hand_recency == int(pipe_row["recency_days"])
            and hand_freq == int(pipe_row["frequency_orders"])
            and abs(hand_net - float(pipe_row["net_monetary"])) < 0.01
            and hand_r_score == int(pipe_row["r_score"])
            and hand_f_score == int(pipe_row["f_score"])
            and hand_m_score == int(pipe_row["m_score"])
            and hand_seg == str(pipe_row["segment_code"])
        )

        rows.append(
            {
                "customer_id": cid,
                "audit_case": entry["audit_case"],
                "country": str(pipe_row["primary_country_name"]),
                "line_count": int(len(cust_lines)),
                "last_purchase_date": last_purchase.strftime("%Y-%m-%d"),
                "snapshot_date": snapshot_ts.strftime("%Y-%m-%d"),
                "hand_recency_days": hand_recency,
                "hand_frequency_orders": hand_freq,
                "hand_refund_orders": hand_cancel_orders,
                "hand_gross_revenue": hand_gross,
                "hand_refund_amount": hand_refund,
                "hand_net_monetary": hand_net,
                "r_ntile_rank_pos": r_rank,
                "f_ntile_rank_pos": f_rank,
                "m_ntile_rank_pos": m_rank,
                "hand_r_score": hand_r_score,
                "hand_f_score": hand_f_score,
                "hand_m_score": hand_m_score,
                "hand_segment_code": hand_seg,
                "pipeline_recency_days": int(pipe_row["recency_days"]),
                "pipeline_frequency_orders": int(pipe_row["frequency_orders"]),
                "pipeline_net_monetary": round(float(pipe_row["net_monetary"]), 2),
                "pipeline_r_score": int(pipe_row["r_score"]),
                "pipeline_f_score": int(pipe_row["f_score"]),
                "pipeline_m_score": int(pipe_row["m_score"]),
                "pipeline_segment_code": str(pipe_row["segment_code"]),
                "exact_match": bool(exact_match),
            }
        )

    audit_df = pd.DataFrame(rows)
    return audit_df, raw_lines


def export_audit_workbook(
    audit_df: pd.DataFrame,
    raw_lines: pd.DataFrame,
    xlsx_path: Path,
) -> None:
    """Create a live Excel workbook verifying all 20 audit customers with dynamic Excel formulas."""
    wb = openpyxl.Workbook()

    # Sheet 1: 20_Customer_Reconciliation (formula-driven vs pipeline)
    ws = wb.active
    ws.title = "Audit_Reconciliation"

    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=10)
    match_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")

    headers = [
        "CustomerID",
        "Audit Case",
        "Country",
        "Snapshot Date",
        "Last Purchase (Formula)",
        "Recency Days (Formula)",
        "Frequency Orders (Hand)",
        "Gross Revenue (Formula)",
        "Refund Amount (Formula)",
        "Net Monetary (Formula)",
        "Hand R",
        "Hand F",
        "Hand M",
        "Hand Segment",
        "Pipeline Recency",
        "Pipeline Freq",
        "Pipeline Net",
        "Pipeline RFM",
        "Pipeline Segment",
        "Formula Matches Pipeline",
    ]
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    raw_last_row = len(raw_lines) + 1
    for idx, row in audit_df.iterrows():
        r_num = idx + 2
        snap_dt = pd.Timestamp(row["snapshot_date"]).date()

        # Sheet2 columns: A=InvoiceNo, B=StockCode, C=Description, D=Quantity, E=InvoiceDate,
        # F=UnitPrice, G=CustomerID, H=Country, I=LineAmount, J=IsCancel, K=DateOnly
        formula_last_dt = (
            f"=MAXIFS(Audit_Raw_Lines!$K$2:$K${raw_last_row},"
            f"Audit_Raw_Lines!$G$2:$G${raw_last_row},A{r_num},"
            f"Audit_Raw_Lines!$J$2:$J${raw_last_row},0)"
        )
        formula_recency = f"=D{r_num}-E{r_num}"
        formula_gross = (
            f"=ROUND(SUMIFS(Audit_Raw_Lines!$I$2:$I${raw_last_row},"
            f"Audit_Raw_Lines!$G$2:$G${raw_last_row},A{r_num},"
            f"Audit_Raw_Lines!$J$2:$J${raw_last_row},0),2)"
        )
        formula_refund = (
            f"=ROUND(-SUMIFS(Audit_Raw_Lines!$I$2:$I${raw_last_row},"
            f"Audit_Raw_Lines!$G$2:$G${raw_last_row},A{r_num},"
            f"Audit_Raw_Lines!$J$2:$J${raw_last_row},1),2)"
        )
        formula_net = (
            f"=ROUND(SUMIFS(Audit_Raw_Lines!$I$2:$I${raw_last_row},"
            f"Audit_Raw_Lines!$G$2:$G${raw_last_row},A{r_num}),2)"
        )
        formula_match = (
            f'=AND(F{r_num}=O{r_num},G{r_num}=P{r_num},'
            f'ABS(J{r_num}-Q{r_num})<0.01,N{r_num}=S{r_num})'
        )

        ws.append(
            [
                int(row["customer_id"]),
                row["audit_case"],
                row["country"],
                snap_dt,
                formula_last_dt,
                formula_recency,
                int(row["hand_frequency_orders"]),
                formula_gross,
                formula_refund,
                formula_net,
                int(row["hand_r_score"]),
                int(row["hand_f_score"]),
                int(row["hand_m_score"]),
                row["hand_segment_code"],
                int(row["pipeline_recency_days"]),
                int(row["pipeline_frequency_orders"]),
                round(float(row["pipeline_net_monetary"]), 2),
                f"{int(row['pipeline_r_score'])}{int(row['pipeline_f_score'])}{int(row['pipeline_m_score'])}",
                row["pipeline_segment_code"],
                formula_match,
            ]
        )
        ws.cell(row=r_num, column=4).number_format = "yyyy-mm-dd"
        ws.cell(row=r_num, column=5).number_format = "yyyy-mm-dd"
        for money_col in (8, 9, 10, 17):
            ws.cell(row=r_num, column=money_col).number_format = "#,##0.00"
        ws.cell(row=r_num, column=20).fill = match_fill

    # Sheet 2: Raw cleaned transaction lines for the 20 customers
    ws_raw = wb.create_sheet("Audit_Raw_Lines")
    raw_headers = [
        "InvoiceNo",
        "StockCode",
        "Description",
        "Quantity",
        "InvoiceDate",
        "UnitPrice",
        "CustomerID",
        "Country",
        "LineAmount",
        "IsCancel",
        "DateOnly",
    ]
    ws_raw.append(raw_headers)
    for col_idx in range(1, len(raw_headers) + 1):
        cell = ws_raw.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font

    for _, line in raw_lines.iterrows():
        inv_dt = pd.Timestamp(line["InvoiceDate"])
        ws_raw.append(
            [
                str(line["InvoiceNo"]),
                str(line["StockCode"]),
                str(line["Description"]),
                int(line["Quantity"]),
                inv_dt.strftime("%Y-%m-%d %H:%M:%S"),
                float(line["UnitPrice"]),
                int(line["CustomerID"]),
                str(line["Country"]),
                round(float(line["line_amount"]), 2),
                1 if bool(line["is_cancellation"]) else 0,
                inv_dt.date(),
            ]
        )

    for sheet in (ws, ws_raw):
        sheet.freeze_panes = "A2"
        for col in sheet.columns:
            max_len = max(len(str(cell.value or "")) for cell in col)
            sheet.column_dimensions[col[0].column_letter].width = min(max_len + 3, 38)

    xlsx_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(xlsx_path)
