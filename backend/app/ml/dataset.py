"""Build analysis-ready pandas frames from the database.

Centralizes the customer + order feature table used by profiling,
segmentation, and prediction so feature definitions stay consistent.
"""
from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models


def load_orders_frame(db: Session) -> pd.DataFrame:
    rows = db.execute(
        select(
            models.Order.customer_id,
            models.Order.order_date,
            models.Order.amount,
            models.Order.quantity,
            models.Product.name.label("product"),
            models.Category.name.label("category"),
        )
        .join(models.Product, models.Order.product_id == models.Product.id, isouter=True)
        .join(models.Category, models.Product.category_id == models.Category.id, isouter=True)
    ).all()
    df = pd.DataFrame(rows, columns=["customer_id", "order_date", "amount",
                                     "quantity", "product", "category"])
    if not df.empty:
        df["order_date"] = pd.to_datetime(df["order_date"])
    return df


def load_customers_frame(db: Session) -> pd.DataFrame:
    rows = db.execute(
        select(
            models.Customer.id,
            models.Customer.external_id,
            models.Customer.age,
            models.Customer.gender,
            models.Customer.country,
            models.Customer.favorite_category,
            models.Customer.marketing_channel,
            models.Customer.device_type,
            models.Customer.email_opens,
            models.Customer.email_clicks,
            models.Customer.website_visits,
            models.Customer.session_duration,
            models.Customer.cart_abandonment,
            models.Customer.coupon_usage,
        )
    ).all()
    return pd.DataFrame(rows, columns=[
        "id", "external_id", "age", "gender", "country", "favorite_category",
        "marketing_channel", "device_type", "email_opens", "email_clicks",
        "website_visits", "session_duration", "cart_abandonment", "coupon_usage",
    ])


def build_feature_frame(db: Session, reference_date: datetime | None = None) -> pd.DataFrame:
    """One row per customer with RFM + behavioral + engagement features."""
    reference_date = reference_date or datetime.utcnow()
    customers = load_customers_frame(db)
    orders = load_orders_frame(db)
    if customers.empty:
        return customers

    if orders.empty:
        agg = pd.DataFrame({"customer_id": customers["id"]})
        agg["frequency"] = 0
        agg["monetary"] = 0.0
        agg["recency_days"] = 9999
        agg["avg_order_value"] = 0.0
        agg["distinct_categories"] = 0
        agg["avg_quantity"] = 0.0
        agg["interpurchase_days"] = np.nan
        agg["tenure_days"] = 0
    else:
        grp = orders.groupby("customer_id")
        agg = grp.agg(
            frequency=("amount", "count"),
            monetary=("amount", "sum"),
            avg_order_value=("amount", "mean"),
            avg_quantity=("quantity", "mean"),
            last_order=("order_date", "max"),
            first_order=("order_date", "min"),
            distinct_categories=("category", "nunique"),
        ).reset_index()
        agg["recency_days"] = (pd.Timestamp(reference_date) - agg["last_order"]).dt.days
        agg["tenure_days"] = (agg["last_order"] - agg["first_order"]).dt.days.clip(lower=0)
        # Mean gap between consecutive orders per customer.
        gaps = (
            orders.sort_values(["customer_id", "order_date"])
            .groupby("customer_id")["order_date"]
            .apply(lambda s: s.diff().dt.days.dropna().mean())
        )
        agg = agg.merge(gaps.rename("interpurchase_days"), on="customer_id", how="left")

    df = customers.merge(agg, left_on="id", right_on="customer_id", how="left")
    df = df.drop(columns=[c for c in ["customer_id"] if c in df.columns])

    # Fill non-purchasers.
    for col, val in {
        "frequency": 0, "monetary": 0.0, "avg_order_value": 0.0, "avg_quantity": 0.0,
        "distinct_categories": 0, "recency_days": 9999, "tenure_days": 0,
    }.items():
        if col in df.columns:
            df[col] = df[col].fillna(val)
    if "interpurchase_days" in df.columns:
        df["interpurchase_days"] = df["interpurchase_days"].fillna(
            df["interpurchase_days"].median() if df["interpurchase_days"].notna().any() else 60
        )
    df["age"] = df["age"].fillna(df["age"].median() if df["age"].notna().any() else 40)
    return df


RFM_FEATURES = [
    "recency_days", "frequency", "monetary", "avg_order_value", "avg_quantity",
    "distinct_categories", "interpurchase_days", "email_opens", "email_clicks",
    "website_visits", "cart_abandonment", "coupon_usage", "age",
]
