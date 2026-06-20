"""Customer profiling: RFM scoring, CLV, basket size, health score, seasonality."""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.db import models
from app.ml.dataset import build_feature_frame, load_orders_frame


def _score_quintile(series: pd.Series, reverse: bool = False) -> pd.Series:
    """Map a series to 1..5 scores using rank-based quantile binning."""
    ranks = series.rank(method="first")
    try:
        bins = pd.qcut(ranks, 5, labels=[1, 2, 3, 4, 5]).astype(int)
    except ValueError:
        # Not enough distinct values; fall back to a coarse split.
        bins = pd.cut(ranks, 5, labels=[1, 2, 3, 4, 5]).astype(int)
    return (6 - bins) if reverse else bins


def compute_rfm(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["r_score"] = _score_quintile(out["recency_days"], reverse=True)
    out["f_score"] = _score_quintile(out["frequency"])
    out["m_score"] = _score_quintile(out["monetary"])
    out["rfm_score"] = out["r_score"] + out["f_score"] + out["m_score"]
    return out


def compute_clv(df: pd.DataFrame) -> pd.Series:
    """Heuristic CLV = AOV * purchase_freq_per_year * expected_lifespan_years."""
    aov = df["avg_order_value"].clip(lower=0)
    cycle = df["interpurchase_days"].replace(0, np.nan).fillna(90)
    freq_per_year = (365.0 / cycle).clip(0, 24)
    # Lifespan proxy: more frequent & recent => longer expected lifespan.
    lifespan = np.clip(3.0 - df["recency_days"] / 365.0, 0.5, 4.0)
    return (aov * freq_per_year * lifespan).round(2)


def compute_health_score(df: pd.DataFrame) -> pd.Series:
    """0..100 composite of recency, frequency, engagement, monetary."""
    def norm(s: pd.Series, reverse=False) -> pd.Series:
        s = s.astype(float)
        rng = s.max() - s.min()
        if rng == 0:
            base = pd.Series(0.5, index=s.index)
        else:
            base = (s - s.min()) / rng
        return (1 - base) if reverse else base

    recency = norm(df["recency_days"], reverse=True)
    freq = norm(df["frequency"])
    monetary = norm(df["monetary"])
    engagement = norm(df["email_opens"] + df["email_clicks"] + df["website_visits"])
    abandon_penalty = norm(df["cart_abandonment"], reverse=True)
    score = (0.3 * recency + 0.25 * freq + 0.2 * monetary +
             0.15 * engagement + 0.1 * abandon_penalty)
    return (score * 100).round(1)


def seasonality(orders: pd.DataFrame) -> dict[str, Any]:
    if orders.empty:
        return {"monthly_revenue": {}, "peak_month": None}
    by_month = orders.groupby(orders["order_date"].dt.month)["amount"].sum()
    monthly = {int(m): round(float(v), 2) for m, v in by_month.items()}
    peak = int(by_month.idxmax()) if not by_month.empty else None
    return {"monthly_revenue": monthly, "peak_month": peak}


def profile_customers(db: Session, persist: bool = True) -> dict[str, Any]:
    """Compute profiles for all customers; optionally persist derived metrics."""
    df = build_feature_frame(db)
    orders = load_orders_frame(db)
    if df.empty:
        return {"profiled": 0, "summary": {}, "rfm": {}}

    df = compute_rfm(df)
    df["clv"] = compute_clv(df)
    df["health_score"] = compute_health_score(df)

    if persist:
        id_to_row = df.set_index("id")
        customers = db.query(models.Customer).all()
        for c in customers:
            if c.id in id_to_row.index:
                row = id_to_row.loc[c.id]
                c.rfm_recency = int(row["recency_days"])
                c.rfm_frequency = int(row["frequency"])
                c.rfm_monetary = float(row["monetary"])
                c.avg_order_value = float(row["avg_order_value"])
                c.clv = float(row["clv"])
                c.health_score = float(row["health_score"])
        db.commit()

    # Preferred products / categories (top-level)
    pref_categories, pref_products = {}, {}
    if not orders.empty:
        pref_categories = (
            orders.groupby("category")["amount"].sum().sort_values(ascending=False)
            .head(5).round(2).to_dict()
        )
        pref_products = (
            orders.groupby("product")["quantity"].sum().sort_values(ascending=False)
            .head(5).astype(int).to_dict()
        )

    summary = {
        "customers": int(len(df)),
        "avg_clv": round(float(df["clv"].mean()), 2),
        "avg_health_score": round(float(df["health_score"].mean()), 1),
        "avg_order_value": round(float(df["avg_order_value"].mean()), 2),
        "avg_recency_days": round(float(df["recency_days"].mean()), 1),
        "avg_frequency": round(float(df["frequency"].mean()), 2),
        "total_revenue": round(float(df["monetary"].sum()), 2),
        "preferred_categories": pref_categories,
        "preferred_products": pref_products,
        "seasonality": seasonality(orders),
    }
    return {"profiled": int(len(df)), "summary": summary, "frame": df}
