"""Download and cache the UCI Online Retail dataset locally."""

from __future__ import annotations

import pathlib
import urllib.request
import pandas as pd

DATASET_URL = (
    "https://archive.ics.uci.edu/ml/machine-learning-databases/00352/"
    "Online%20Retail.xlsx"
)


def main() -> None:
    repo_root = pathlib.Path(__file__).resolve().parents[1]
    raw_dir = repo_root / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    xlsx_path = raw_dir / "online_retail.xlsx"
    csv_path = raw_dir / "online_retail_raw.csv"

    if not xlsx_path.exists():
        print(f"Downloading dataset from {DATASET_URL} ...")
        urllib.request.urlretrieve(DATASET_URL, xlsx_path)
        print(f"Saved Excel workbook to {xlsx_path}")
    else:
        print(f"Using existing workbook at {xlsx_path}")

    if not csv_path.exists():
        print("Converting Excel workbook to raw CSV cache ...")
        df = pd.read_excel(xlsx_path, dtype={"InvoiceNo": str, "StockCode": str})
        df.to_csv(csv_path, index=False)
        print(f"Saved {len(df):,} rows to {csv_path}")
    else:
        print(f"Raw CSV cache already exists at {csv_path}")


if __name__ == "__main__":
    main()
