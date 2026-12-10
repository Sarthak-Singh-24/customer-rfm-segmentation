"""Build and execute EDA and RFM segmentation Jupyter notebooks."""

from __future__ import annotations

import ast
import base64
import contextlib
import io
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import nbformat as nbf
import pandas as pd


def _execute_notebook_in_process(nb: nbf.NotebookNode, workdir: Path) -> nbf.NotebookNode:
    """Execute code cells in-process in a clean namespace and populate nbformat v4 outputs."""
    prev_cwd = Path.cwd()
    os.chdir(workdir)
    ns: dict[str, object] = {"__name__": "__main__"}
    exec_count = 0

    try:
        for cell in nb["cells"]:
            if cell["cell_type"] != "code":
                continue

            exec_count += 1
            cell["execution_count"] = exec_count
            outputs: list[nbf.NotebookNode] = []
            code = cell["source"]

            tree = ast.parse(code, mode="exec")
            last_expr = None
            if tree.body and isinstance(tree.body[-1], ast.Expr):
                last_expr = ast.Expression(tree.body.pop().value)

            stdout_buf = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf):
                if tree.body:
                    exec(compile(tree, filename="<notebook>", mode="exec"), ns)
                result = None
                if last_expr is not None:
                    result = eval(compile(last_expr, filename="<notebook>", mode="eval"), ns)

            text_out = stdout_buf.getvalue()
            if text_out:
                outputs.append(
                    nbf.v4.new_output(output_type="stream", name="stdout", text=text_out)
                )

            # Capture active matplotlib figures created in this cell
            for fig_num in plt.get_fignums():
                fig = plt.figure(fig_num)
                png_buf = io.BytesIO()
                fig.savefig(png_buf, format="png", dpi=140, bbox_inches="tight")
                b64 = base64.b64encode(png_buf.getvalue()).decode("ascii")
                outputs.append(
                    nbf.v4.new_output(
                        output_type="display_data",
                        data={
                            "image/png": b64,
                            "text/plain": "<Figure>",
                        },
                        metadata={},
                    )
                )
            plt.close("all")

            if result is not None:
                data: dict[str, object] = {"text/plain": repr(result)}
                if isinstance(result, pd.DataFrame):
                    data["text/html"] = result.to_html(max_rows=25)
                outputs.append(
                    nbf.v4.new_output(
                        output_type="execute_result",
                        execution_count=exec_count,
                        data=data,
                        metadata={},
                    )
                )

            cell["outputs"] = outputs
    finally:
        os.chdir(prev_cwd)

    return nb


def build_notebooks() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    nb_dir = repo_root / "notebooks"
    nb_dir.mkdir(parents=True, exist_ok=True)

    # Notebook 1: EDA and Data Quality
    nb1 = nbf.v4.new_notebook()
    nb1["metadata"]["kernelspec"] = {
        "display_name": "Python 3",
        "language": "python",
        "name": "python3",
    }
    nb1["cells"] = [
        nbf.v4.new_markdown_cell(
            "# 01 — Exploratory Data Analysis & Data Quality Audit\n\n"
            "This notebook profiles the raw UCI Online Retail transactions (`541,909` rows), validates edge cases "
            "(missing/blank `CustomerID`, exact duplicates, cancelled `'C'` invoices and `Quantity <= 0`, `UnitPrice <= 0`, "
            "and the 10 excluded non-merchandise codes `POST`, `DOT`, `M`, `C2`, `D`, `S`, `BANK CHARGES`, `AMAZONFEE`, `CRUK`, `B`), "
            "and runs the sequential cleaning funnel."
        ),
        nbf.v4.new_code_cell(
            "import sys\n"
            "from pathlib import Path\n"
            "import pandas as pd\n\n"
            "repo_root = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()\n"
            "sys.path.insert(0, str(repo_root / 'src'))\n\n"
            "from rfm.cleaning import load_raw_transactions, clean_transactions\n"
            "from rfm.config import DATA_RAW_DIR\n\n"
            "raw_path = DATA_RAW_DIR / 'online_retail_raw.csv'\n"
            "raw_df = load_raw_transactions(raw_path)\n"
            "print(f'Raw shape: {raw_df.shape}')\n"
            "raw_df.head()"
        ),
        nbf.v4.new_code_cell(
            "dq_profile = pd.DataFrame({\n"
            "    'null_count': raw_df.isna().sum(),\n"
            "    'null_pct': (raw_df.isna().mean() * 100).round(2),\n"
            "    'nunique': raw_df.nunique()\n"
            "})\n"
            "dq_profile"
        ),
        nbf.v4.new_code_cell(
            "res = clean_transactions(raw_df)\n"
            "funnel_df = pd.DataFrame(res.dq_summary['funnel'])\n"
            "print('Retention rate (%):', res.dq_summary['retention_rate_pct'])\n"
            "print('Clean rows:', res.dq_summary['clean_rows'])\n"
            "print('Clean unique customers:', res.dq_summary['unique_customers'])\n"
            "print('Clean positive orders:', res.dq_summary['unique_positive_invoices'])\n"
            "print('Completed purchase revenue (GBP):', res.dq_summary['clean_net_revenue'])\n"
            "funnel_df"
        ),
        nbf.v4.new_code_cell(
            "quarantine_summary = (\n"
            "    res.quarantine_transactions\n"
            "    .groupby('quarantine_reason', as_index=False)\n"
            "    .agg(row_count=('InvoiceNo', 'count'), line_amount_sum=('line_amount_raw', 'sum'))\n"
            "    .sort_values('row_count', ascending=False)\n"
            ")\n"
            "quarantine_summary"
        ),
    ]

    # Notebook 2: RFM Segmentation Analysis
    nb2 = nbf.v4.new_notebook()
    nb2["metadata"]["kernelspec"] = {
        "display_name": "Python 3",
        "language": "python",
        "name": "python3",
    }
    nb2["cells"] = [
        nbf.v4.new_markdown_cell(
            "# 02 — RFM Scoring, SQL NTILE Parity, and Segment Insights\n\n"
            "Computes customer-level Recency (`MAX(InvoiceDate) + 1 day`), Frequency (`COUNT(DISTINCT InvoiceNo)`), "
            "and Monetary (completed positive purchase revenue; schema column `net_monetary`), scores via "
            "deterministic `NTILE(5)`, audits tie boundaries, verifies SQL parity, and inspects the 20-customer hand check."
        ),
        nbf.v4.new_code_cell(
            "import os\n"
            "os.environ.setdefault('MPLCONFIGDIR', '/tmp/matplotlib')\n"
            "import sys\n"
            "from pathlib import Path\n"
            "import pandas as pd\n"
            "import matplotlib.pyplot as plt\n\n"
            "repo_root = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()\n"
            "sys.path.insert(0, str(repo_root / 'src'))\n\n"
            "from rfm.cleaning import load_raw_transactions, clean_transactions, build_star_schema\n"
            "from rfm.scoring import compute_rfm_scores, summarize_segments, analyze_ntile_ties\n"
            "from rfm.sql_runner import verify_sql_parity\n"
            "from rfm.audit import select_audit_customers, recompute_hand_rfm\n"
            "from rfm.config import DATA_RAW_DIR\n\n"
            "raw_df = load_raw_transactions(DATA_RAW_DIR / 'online_retail_raw.csv')\n"
            "clean_df = clean_transactions(raw_df).clean_transactions\n"
            "rfm_df = compute_rfm_scores(clean_df)\n"
            "star = build_star_schema(clean_df, rfm_df)\n"
            "summary = summarize_segments(star['fact_customer_rfm'])\n"
            "summary"
        ),
        nbf.v4.new_code_cell(
            "ties = analyze_ntile_ties(rfm_df)\n"
            "parity = verify_sql_parity(star)\n"
            "print('NTILE tie diagnostics:', ties)\n"
            "print('SQL vs Python mismatches:', parity['exact_score_segment_mismatches'])\n"
            "print('Countries with empty segments:', parity['countries_with_empty_segments'])"
        ),
        nbf.v4.new_code_cell(
            "cohort = select_audit_customers(star['fact_customer_rfm'])\n"
            "audit_df, _ = recompute_hand_rfm(clean_df, star['fact_customer_rfm'], cohort)\n"
            "print('20-customer exact matches:', int(audit_df['exact_match'].sum()), '/', len(audit_df))\n"
            "audit_df[['customer_id', 'audit_case', 'hand_recency_days', 'hand_frequency_orders', 'hand_net_monetary', 'hand_segment_code', 'exact_match']]"
        ),
        nbf.v4.new_code_cell(
            "fig, ax = plt.subplots(figsize=(9, 4.5))\n"
            "ordered = summary.sort_values('net_revenue')\n"
            "ax.barh(ordered['segment_name'], ordered['net_revenue'] / 1e6, color='#0F766E')\n"
            "ax.set_xlabel('Completed Purchase Revenue (GBP Millions)')\n"
            "ax.set_title('Purchase Revenue by RFM Segment (4,334 Customers)')\n"
            "plt.tight_layout()\n"
            "plt.show()"
        ),
    ]

    for filename, nb in [
        ("01_eda_and_data_quality.ipynb", nb1),
        ("02_rfm_segmentation_analysis.ipynb", nb2),
    ]:
        out_path = nb_dir / filename
        print(f"Executing {filename} ...")
        executed_nb = _execute_notebook_in_process(nb, nb_dir)
        with open(out_path, "w", encoding="utf-8") as fh:
            nbf.write(executed_nb, fh)
        print(f"Saved executed notebook: {out_path}")


if __name__ == "__main__":
    build_notebooks()
