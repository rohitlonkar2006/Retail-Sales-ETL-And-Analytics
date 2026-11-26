from __future__ import annotations

import re
from pathlib import Path
from typing import IO

import pandas as pd


COLUMN_ALIASES = {
    "order_id": "order_id",
    "order_date": "order_date",
    "product_name": "product_name",
    "category": "category",
    "subcategory": "subcategory",
    "sales_channel": "sales_channel",
    "city": "city",
    "quantity": "quantity",
    "unit_price_inr": "unit_price_inr",
    "discount_rate": "discount_rate",
    "payment_mode": "payment_mode",
}
REQUIRED_COLUMNS = {
    "order_id",
    "order_date",
    "product_name",
    "category",
    "quantity",
    "unit_price_inr",
}
TEXT_COLUMNS = (
    "product_name",
    "category",
    "subcategory",
    "sales_channel",
    "city",
    "payment_mode",
)
OUTPUT_COLUMNS = [
    "order_id",
    "order_date",
    "product_name",
    "category",
    "subcategory",
    "sales_channel",
    "city",
    "quantity",
    "unit_price_inr",
    "discount_rate",
    "gross_revenue",
    "discount_amount",
    "net_revenue",
    "payment_mode",
    "source_file",
]


def extract_csv(source: str | Path | IO[bytes], source_name: str | None = None) -> pd.DataFrame:
    """Read a CSV path or file-like object and track its source name."""
    data = pd.read_csv(source)
    data["source_file"] = source_name or getattr(source, "name", str(source))
    return data


def transform_sales(raw: pd.DataFrame) -> pd.DataFrame:
    """Normalize source headers, remove invalid/duplicate orders, and calculate revenue."""
    data = raw.copy()
    normalized_columns = [
        re.sub(r"[^a-z0-9]+", "_", str(column).strip().lower()).strip("_")
        for column in data.columns
    ]
    data.columns = normalized_columns

    # Accept legacy column labels and common whitespace/punctuation variants.
    rename_map = {
        "date": "order_date",
        "product": "product_name",
        "units": "quantity",
        "unit_price": "unit_price_inr",
        "discount": "discount_rate",
    }
    data = data.rename(columns={**rename_map, **COLUMN_ALIASES})
    missing = REQUIRED_COLUMNS.difference(data.columns)
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(sorted(missing))}")

    defaults = {
        "subcategory": "Unknown",
        "sales_channel": "Unknown",
        "city": "Unknown",
        "payment_mode": "Unknown",
    }
    for column, default in defaults.items():
        if column not in data:
            data[column] = default
    if "discount_rate" not in data:
        data["discount_rate"] = 0
    if "source_file" not in data:
        data["source_file"] = "unknown"

    data["order_id"] = data["order_id"].astype("string").str.strip()
    data["order_date"] = pd.to_datetime(data["order_date"], errors="coerce").dt.date
    for column in TEXT_COLUMNS:
        data[column] = data[column].astype("string").str.strip()
        data[column] = data[column].replace("", pd.NA).fillna("Unknown")
    data["quantity"] = pd.to_numeric(data["quantity"], errors="coerce")
    data["unit_price_inr"] = pd.to_numeric(data["unit_price_inr"], errors="coerce")
    data["discount_rate"] = pd.to_numeric(data["discount_rate"], errors="coerce").fillna(0)

    valid = (
        data["order_id"].notna()
        & data["order_id"].ne("")
        & data["order_date"].notna()
        & data["quantity"].gt(0)
        & data["unit_price_inr"].ge(0)
        & data["discount_rate"].between(0, 1)
    )
    data = data.loc[valid].copy()
    data = data.drop_duplicates(subset=["order_id"], keep="first")

    data["gross_revenue"] = data["quantity"] * data["unit_price_inr"]
    data["discount_amount"] = data["gross_revenue"] * data["discount_rate"]
    data["net_revenue"] = data["gross_revenue"] - data["discount_amount"]
    data["source_file"] = data["source_file"].fillna("unknown").astype(str)
    return data[OUTPUT_COLUMNS].reset_index(drop=True)
