"""Customer segmentation using RFM (Recency, Frequency, Monetary)."""

from rfm.cleaning import build_star_schema, clean_transactions, load_raw_transactions
from rfm.scoring import compute_rfm_scores, summarize_segments

__all__ = [
    "load_raw_transactions",
    "clean_transactions",
    "build_star_schema",
    "compute_rfm_scores",
    "summarize_segments",
]
