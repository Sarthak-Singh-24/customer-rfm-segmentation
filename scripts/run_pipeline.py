"""End-to-end execution script: cleaning, RFM scoring, star schema, SQL parity, and 20-customer audit."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rfm.audit import export_audit_workbook, recompute_hand_rfm, select_audit_customers
from rfm.cleaning import build_star_schema, clean_transactions, load_raw_transactions
from rfm.config import (
    DATA_PROCESSED_DIR,
    DATA_RAW_DIR,
    QUARANTINE_DIR,
    REPORTS_DIR,
    STAR_SCHEMA_DIR,
)
from rfm.scoring import analyze_ntile_ties, compute_rfm_scores, summarize_segments
from rfm.sql_runner import verify_sql_parity


def main() -> None:
    raw_csv = DATA_RAW_DIR / "online_retail_raw.csv"
    raw_xlsx = DATA_RAW_DIR / "online_retail.xlsx"
    source_path = raw_csv if raw_csv.exists() else raw_xlsx
    if not source_path.exists():
        raise FileNotFoundError(
            f"Raw dataset not found in {DATA_RAW_DIR}. Run scripts/download_data.py first."
        )

    print(f"Loading raw transactions from {source_path} ...")
    raw_df = load_raw_transactions(source_path)

    print("Running sequential data quality cleaning ...")
    cleaning_res = clean_transactions(raw_df)
    clean_df = cleaning_res.clean_transactions

    QUARANTINE_DIR.mkdir(parents=True, exist_ok=True)
    quarantine_path = QUARANTINE_DIR / "quarantined_transactions.csv"
    cleaning_res.quarantine_transactions.to_csv(quarantine_path, index=False)

    print("Computing customer RFM metrics and NTILE(5) scores ...")
    rfm_df = compute_rfm_scores(clean_df)
    tie_stats = analyze_ntile_ties(rfm_df)

    print("Building star-schema tables ...")
    star_tables = build_star_schema(clean_df, rfm_df)
    STAR_SCHEMA_DIR.mkdir(parents=True, exist_ok=True)
    for table_name, table_df in star_tables.items():
        table_df.to_csv(STAR_SCHEMA_DIR / f"{table_name}.csv", index=False)

    seg_summary = summarize_segments(star_tables["fact_customer_rfm"])
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    seg_summary.to_csv(REPORTS_DIR / "rfm_segment_summary.csv", index=False)

    print("Running SQL NTILE(5) and aggregate parity verification ...")
    sql_parity = verify_sql_parity(
        star_tables, db_path=DATA_PROCESSED_DIR / "rfm_verify.sqlite"
    )
    sql_summary = sql_parity.pop("sql_segment_summary")
    sql_summary.to_csv(REPORTS_DIR / "sql_segment_summary.csv", index=False)

    print("Running 20-customer manual audit recomputation ...")
    cohort = select_audit_customers(star_tables["fact_customer_rfm"])
    audit_df, audit_raw_lines = recompute_hand_rfm(
        clean_df, star_tables["fact_customer_rfm"], cohort
    )
    audit_df.to_csv(REPORTS_DIR / "manual_verification_20_customers.csv", index=False)
    export_audit_workbook(
        audit_df,
        audit_raw_lines,
        REPORTS_DIR / "manual_verification_20_customers.xlsx",
    )

    metrics_payload = {
        "data_quality": cleaning_res.dq_summary,
        "ntile_tie_diagnostics": tie_stats,
        "sql_parity": sql_parity,
        "audit_20_customers": {
            "total_selected": int(len(audit_df)),
            "exact_matches": int(audit_df["exact_match"].sum()),
        },
        "segment_summary": seg_summary.to_dict(orient="records"),
    }
    with open(REPORTS_DIR / "pipeline_metrics.json", "w", encoding="utf-8") as fh:
        json.dump(metrics_payload, fh, indent=2)

    print("\nPipeline complete:")
    print(f"  Clean rows: {cleaning_res.dq_summary['clean_rows']:,} / {cleaning_res.dq_summary['raw_rows']:,}")
    print(f"  Customers scored: {len(rfm_df):,}")
    print(f"  Net revenue: GBP {cleaning_res.dq_summary['clean_net_revenue']:,.2f}")
    print(f"  SQL parity mismatches: {sql_parity['exact_score_segment_mismatches']}")
    print(f"  20-customer hand-check matches: {audit_df['exact_match'].sum()} / {len(audit_df)}")


if __name__ == "__main__":
    main()
