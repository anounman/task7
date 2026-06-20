"""Data ingestion: read uploaded files and external sources into DataFrames.

Supports CSV, Excel, and JSON files directly. Connectors for PostgreSQL,
MySQL, REST APIs, CRM/ERP exports, and ads/analytics reports are provided as
thin adapters that normalize into the same customer schema.
"""
from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import pandas as pd

SUPPORTED_SUFFIXES = {".csv", ".xlsx", ".xls", ".json", ".tsv"}

# Map a wide range of source column names to our canonical schema.
COLUMN_ALIASES: dict[str, str] = {
    "customer id": "customer_id", "customerid": "customer_id", "id": "customer_id",
    "cust_id": "customer_id", "external_id": "customer_id",
    "e-mail": "email", "mail": "email", "email address": "email",
    "full name": "name", "customer name": "name",
    "lifetime value": "clv", "ltv": "clv",
    "average order value": "avg_order_value", "aov": "avg_order_value",
    "order frequency": "frequency",
    "last purchase date": "last_purchase_date", "last_order": "last_purchase_date",
    "favorite product category": "favorite_category",
    "marketing channel": "marketing_channel",
    "payment method": "payment_method",
    "email opens": "email_opens", "email clicks": "email_clicks",
    "website visits": "website_visits", "session duration": "session_duration",
    "cart abandonment": "cart_abandonment", "coupon usage": "coupon_usage",
    "device type": "device_type", "customer status": "status",
}


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    rename = {}
    for col in df.columns:
        key = str(col).strip().lower()
        rename[col] = COLUMN_ALIASES.get(key, key.replace(" ", "_"))
    return df.rename(columns=rename)


def read_bytes(filename: str, content: bytes) -> pd.DataFrame:
    """Read an uploaded file (bytes) by extension into a normalized DataFrame."""
    suffix = Path(filename).suffix.lower()
    buf = io.BytesIO(content)
    if suffix in {".csv", ".tsv"}:
        sep = "\t" if suffix == ".tsv" else ","
        df = pd.read_csv(buf, sep=sep)
    elif suffix in {".xlsx", ".xls"}:
        df = pd.read_excel(buf)
    elif suffix == ".json":
        df = pd.read_json(buf)
    else:
        raise ValueError(f"Unsupported file type: {suffix}")
    return normalize_columns(df)


def read_path(path: str | Path) -> pd.DataFrame:
    path = Path(path)
    return read_bytes(path.name, path.read_bytes())


# ---- External source adapters (normalize into the customer schema) ----

def from_sql(connection_url: str, query: str) -> pd.DataFrame:
    """Read from PostgreSQL/MySQL via SQLAlchemy connection URL."""
    from sqlalchemy import create_engine, text

    engine = create_engine(connection_url)
    with engine.connect() as conn:
        df = pd.read_sql(text(query), conn)
    return normalize_columns(df)


def from_rest_api(url: str, *, headers: dict[str, str] | None = None,
                  record_path: str | None = None) -> pd.DataFrame:
    """Read JSON from a REST/CRM endpoint."""
    import httpx

    resp = httpx.get(url, headers=headers, timeout=30)
    resp.raise_for_status()
    data: Any = resp.json()
    if record_path:
        for key in record_path.split("."):
            data = data[key]
    return normalize_columns(pd.json_normalize(data))


def from_ads_report(filename: str, content: bytes, platform: str) -> pd.DataFrame:
    """Normalize Meta/Google Ads or Google Analytics exports.

    These are kept as raw tabular frames (campaign-level metrics) since they
    feed uplift analysis rather than the customer table.
    """
    df = read_bytes(filename, content)
    df["_source_platform"] = platform
    return df
