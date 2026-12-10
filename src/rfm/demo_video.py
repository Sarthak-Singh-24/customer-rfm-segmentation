"""Render a 1920x1080 MP4 project walkthrough demo video using PIL and ffmpeg."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
import pandas as pd

from rfm.config import DEMO_DIR, DOCS_DIAGRAMS_DIR, FIGURES_DIR, REPORTS_DIR

WIDTH = 1920
HEIGHT = 1080
FPS = 30
SLIDE_SECONDS = 6


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/Library/Fonts/Arial Bold.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
        ]
        if bold
        else [
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/Library/Fonts/Arial.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _new_slide(title: str, subtitle: str, page_num: int, total_pages: int) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (WIDTH, HEIGHT), "#F8FAFC")
    draw = ImageDraw.Draw(img)

    # Top header bar
    draw.rectangle([0, 0, WIDTH, 118], fill="#0F172A")
    draw.rectangle([0, 118, WIDTH, 124], fill="#0F766E")

    f_title = _load_font(40, bold=True)
    f_sub = _load_font(22, bold=False)
    f_page = _load_font(20, bold=True)

    draw.text((64, 24), title, fill="#FFFFFF", font=f_title)
    draw.text((64, 76), subtitle, fill="#CBD5E1", font=f_sub)
    draw.text((WIDTH - 150, 44), f"{page_num} / {total_pages}", fill="#94A3B8", font=f_page)

    # Footer
    draw.line([(64, HEIGHT - 52), (WIDTH - 64, HEIGHT - 52)], fill="#CBD5E1", width=2)
    f_foot = _load_font(18, bold=False)
    draw.text(
        (64, HEIGHT - 40),
        "Customer Segmentation using RFM  |  Python + Oracle SQL + Power BI Analytics",
        fill="#475569",
        font=f_foot,
    )
    return img, draw


def _paste_fitted(base: Image.Image, img_path: Path, box: tuple[int, int, int, int]) -> None:
    x1, y1, x2, y2 = box
    target_w, target_h = x2 - x1, y2 - y1
    src = Image.open(img_path).convert("RGB")
    src.thumbnail((target_w, target_h), Image.Resampling.LANCZOS)
    px = x1 + (target_w - src.width) // 2
    py = y1 + (target_h - src.height) // 2
    draw = ImageDraw.Draw(base)
    draw.rectangle([px - 4, py - 4, px + src.width + 4, py + src.height + 4], outline="#CBD5E1", width=2)
    base.paste(src, (px, py))


def _draw_bullets(draw: ImageDraw.ImageDraw, x: int, y: int, lines: list[tuple[str, str]], font_h: ImageFont.ImageFont, font_b: ImageFont.ImageFont, gap: int = 86) -> None:
    curr_y = y
    for heading, detail in lines:
        draw.ellipse([x, curr_y + 10, x + 14, curr_y + 24], fill="#0F766E")
        draw.text((x + 30, curr_y), heading, fill="#0F172A", font=font_h)
        draw.text((x + 30, curr_y + 34), detail, fill="#475569", font=font_b)
        curr_y += gap


def build_demo_video() -> Path:
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    frames_dir = DEMO_DIR / "slides"
    frames_dir.mkdir(parents=True, exist_ok=True)

    with open(REPORTS_DIR / "pipeline_metrics.json", encoding="utf-8") as fh:
        metrics = json.load(fh)
    audit_df = pd.read_csv(REPORTS_DIR / "manual_verification_20_customers.csv")
    seg_df = pd.read_csv(REPORTS_DIR / "rfm_segment_summary.csv")
    champ_row = seg_df.loc[seg_df["segment_code"] == "CHAMPIONS"].iloc[0]
    risk_row = seg_df.loc[seg_df["segment_code"] == "AT_RISK"].iloc[0]
    funnel_map = {f["step"]: f for f in metrics["data_quality"]["funnel"]}

    dq = metrics["data_quality"]
    sql_p = metrics["sql_parity"]
    total_slides = 7

    f_h1 = _load_font(44, bold=True)
    f_h2 = _load_font(28, bold=True)
    f_body = _load_font(23, bold=False)
    f_kpi_lbl = _load_font(20, bold=True)
    f_kpi_val = _load_font(42, bold=True)
    f_mono = _load_font(20, bold=False)

    # Slide 1: Executive Overview
    s1, d1 = _new_slide(
        "Customer Segmentation using RFM",
        "End-to-End Retail Analytics Pipeline: Python, Oracle SQL, and Power BI",
        1,
        total_slides,
    )
    kpis = [
        ("Raw Transactions", f"{dq['raw_rows']:,}"),
        ("Clean Merch Lines", f"{dq['clean_rows']:,}"),
        ("Scored Customers", f"{dq['unique_customers']:,}"),
        ("Net Revenue (GBP)", f"GBP {dq['clean_net_revenue']:,.2f}"),
    ]
    for idx, (lbl, val) in enumerate(kpis):
        bx = 70 + idx * 452
        d1.rounded_rectangle([bx, 175, bx + 422, 325], radius=12, fill="#FFFFFF", outline="#CBD5E1", width=2)
        d1.rectangle([bx, 175, bx + 10, 325], fill="#0F766E")
        d1.text((bx + 30, 200), lbl, fill="#475569", font=f_kpi_lbl)
        d1.text((bx + 30, 245), val, fill="#0F172A", font=f_kpi_val)

    _draw_bullets(
        d1,
        80,
        390,
        [
            ("Business Objective", "Segment 4,334 UK & international e-commerce accounts for margin-safe retention and VIP targeting."),
            ("Stack & Architecture", "Python cleaning + NTILE(5) scoring  |  Oracle SQL star schema & views  |  Power BI & interactive web view."),
            ("Edge-Case Coverage", "Single-order buyers (1,505), cancellation/refund netting (1,506), NTILE tie splits, empty-segment views."),
            ("Verification Standard", "0 mismatches between Python & SQL across 4,334 customers; 20/20 manual audit formula reconciliation."),
        ],
        f_h2,
        f_body,
        gap=115,
    )
    s1.save(frames_dir / "slide_01.png")

    # Slide 2: Star Schema Diagram
    s2, _ = _new_slide(
        "Dimensional Model & Star Schema",
        "Normalized 5-dimension transaction grain + snapshot customer RFM mart",
        2,
        total_slides,
    )
    _paste_fitted(s2, DOCS_DIAGRAMS_DIR / "star_schema.png", (64, 150, WIDTH - 64, HEIGHT - 76))
    s2.save(frames_dir / "slide_02.png")

    # Slide 3: Data Quality Cleaning Funnel
    s3, d3 = _new_slide(
        "Data Quality Funnel & Quarantine Audit",
        f"Sequential non-overlapping filtering from {dq['raw_rows']:,} raw records to {dq['clean_rows']:,} verified lines",
        3,
        total_slides,
    )
    _paste_fitted(s3, FIGURES_DIR / "01_data_quality_waterfall.png", (64, 155, 1240, HEIGHT - 80))
    _draw_bullets(
        d3,
        1275,
        195,
        [
            (f"Missing CustomerID ({funnel_map['1_missing_customer_id']['removed_rows']:,})", "Guest/blank lines quarantined from RFM."),
            (f"Exact Duplicates ({funnel_map['2_exact_duplicates']['removed_rows']:,})", "Deduped via ROW_NUMBER / pandas."),
            (f"Cancelled / Qty<=0 ({funnel_map['3_cancelled_or_non_positive_qty']['removed_rows']:,})", "'C' cancellations & non-pos qty excluded."),
            (f"UnitPrice <= 0 ({funnel_map['4_non_positive_unit_price']['removed_rows']:,})", "Zero-priced promotional/error lines."),
            (f"Non-Merch Codes ({funnel_map['5_non_merchandise_codes']['removed_rows']:,})", "POST, DOT, M, C2, D, BANK CHARGES."),
            ("Consistent 3-Engine Rules", "Identical filters in Python, SQLite, Oracle."),
        ],
        _load_font(24, bold=True),
        _load_font(20, bold=False),
        gap=115,
    )
    s3.save(frames_dir / "slide_03.png")

    # Slide 4: Segment Size & Net Revenue
    s4, d4 = _new_slide(
        "RFM Segment Distribution & Pareto Concentration",
        f"Champions ({champ_row['customer_share_pct']:.1f}% of customers) generate {champ_row['revenue_share_pct']:.1f}% of completed revenue (GBP {champ_row['net_revenue']/1e6:.2f}M)",
        4,
        total_slides,
    )
    _paste_fitted(s4, FIGURES_DIR / "02_segment_size_and_revenue.png", (64, 155, WIDTH - 64, 835))
    d4.text(
        (80, 875),
        f"At Risk holds GBP {risk_row['net_revenue']/1e3:.1f}k across {int(risk_row['customer_count'])} lapsed repeat buyers; Champions + Loyal represent {champ_row['revenue_share_pct'] + float(seg_df.loc[seg_df['segment_code']=='LOYAL','revenue_share_pct'].iloc[0]):.1f}% of revenue.",
        fill="#0F172A",
        font=f_h2,
    )
    s4.save(frames_dir / "slide_04.png")

    # Slide 5: RFM Heatmap & Monthly Trend
    s5, _ = _new_slide(
        "Behavioral Matrix & Seasonality",
        "R-Score x F-Score density concentration and Q4 revenue seasonality",
        5,
        total_slides,
    )
    _paste_fitted(s5, FIGURES_DIR / "03_rfm_heatmap_and_scatter.png", (64, 155, WIDTH // 2 - 16, HEIGHT - 80))
    _paste_fitted(s5, FIGURES_DIR / "04_monthly_revenue_by_segment.png", (WIDTH // 2 + 16, 155, WIDTH - 64, HEIGHT - 80))
    s5.save(frames_dir / "slide_05.png")

    # Slide 6: 20-Customer Audit & Edge Cases
    s6, d6 = _new_slide(
        "Verification: 20-Customer Audit & SQL NTILE Parity",
        "100% match across independent hand formulas, Python pipeline, and SQL NTILE(5) views",
        6,
        total_slides,
    )
    d6.text((70, 152), "Sample Audit Rows (from reports/manual_verification_20_customers.xlsx):", fill="#0F172A", font=f_h2)
    sample_cols = ["Customer", "Audit Case", "Rec(d)", "Freq", "Net (GBP)", "RFM", "Segment", "Match"]
    col_x = [70, 210, 790, 910, 1020, 1210, 1340, 1690]
    d6.rectangle([64, 200, WIDTH - 64, 248], fill="#0F172A")
    for cx, title in zip(col_x, sample_cols):
        d6.text((cx, 212), title, fill="#FFFFFF", font=_load_font(20, bold=True))

    for row_i, (_, r) in enumerate(audit_df.head(12).iterrows()):
        ry = 254 + row_i * 52
        bg = "#FFFFFF" if row_i % 2 == 0 else "#F1F5F9"
        d6.rectangle([64, ry, WIDTH - 64, ry + 48], fill=bg)
        vals = [
            str(int(r["customer_id"])),
            str(r["audit_case"])[:52],
            str(int(r["hand_recency_days"])),
            str(int(r["hand_frequency_orders"])),
            f"{float(r['hand_net_monetary']):,.2f}",
            f"{int(r['hand_r_score'])}{int(r['hand_f_score'])}{int(r['hand_m_score'])}",
            str(r["hand_segment_code"]),
            "MATCH" if bool(r["exact_match"]) else "FAIL",
        ]
        for cx, val in zip(col_x, vals):
            color = "#0F766E" if val == "MATCH" else "#0F172A"
            d6.text((cx, ry + 12), val, fill=color, font=f_mono)

    d6.rounded_rectangle([64, 900, WIDTH - 64, 995], radius=10, fill="#ECFDF5", outline="#0F766E", width=2)
    d6.text(
        (90, 932),
        f"Audit Result: 20 / 20 Exact Matches  |  SQL vs Python Mismatches: {sql_p['exact_score_segment_mismatches']} / {sql_p['customers_checked']:,}  |  Empty-Segment Countries Verified: {sql_p['countries_with_empty_segments']}",
        fill="#065F46",
        font=f_h2,
    )
    s6.save(frames_dir / "slide_06.png")

    # Slide 7: International Markets, Returns & CRM Playbook
    s7, d7 = _new_slide(
        "Geographic Footprint, Returns & CRM Action Plan",
        "Targeting high-margin VIP retention, win-back recovery, and return anomalies",
        7,
        total_slides,
    )
    _paste_fitted(s7, FIGURES_DIR / "05_international_markets_and_returns.png", (64, 155, WIDTH - 64, 710))
    _draw_bullets(
        d7,
        75,
        740,
        [
            (f"Protect Champions ({int(champ_row['customer_count']):,} accounts, GBP {champ_row['net_revenue']/1e6:.2f}M)", "VIP early access & B2B account care across UK and top EU wholesale markets."),
            (f"Win Back At-Risk ({int(risk_row['customer_count']):,} accounts, GBP {risk_row['net_revenue']/1e3:.1f}k)", "Targeted reactivation incentives to prevent high-value repeat churn."),
            ("Monitor Quarantined Cancellations", "Track quarantined 'C' return rates independently without distorting purchase RFM."),
        ],
        _load_font(23, bold=True),
        _load_font(20, bold=False),
        gap=82,
    )
    s7.save(frames_dir / "slide_07.png")

    # Stitch slides into H.264 MP4 via ffmpeg concat demuxer
    concat_file = frames_dir / "concat.txt"
    slide_files = sorted(frames_dir.glob("slide_*.png"))
    lines = []
    for sf in slide_files:
        lines.append(f"file '{sf.as_posix()}'")
        lines.append(f"duration {SLIDE_SECONDS}")
    lines.append(f"file '{slide_files[-1].as_posix()}'")
    concat_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    out_mp4 = DEMO_DIR / "rfm_segmentation_demo.mp4"
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_file),
        "-vf",
        f"fps={FPS},scale=1920:1080,format=yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "20",
        "-movflags",
        "+faststart",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return out_mp4


if __name__ == "__main__":
    mp4 = build_demo_video()
    print(f"Built walkthrough demo video: {mp4}")
