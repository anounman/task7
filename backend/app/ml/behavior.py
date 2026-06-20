"""Behavior analysis: purchase cycles, repeat behavior, market basket,
product affinity, cross/up-sell opportunities, dormant detection."""
from __future__ import annotations

from itertools import combinations
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.ml.dataset import build_feature_frame, load_orders_frame


def market_basket(orders: pd.DataFrame, top_n: int = 10) -> list[dict[str, Any]]:
    """Co-occurrence based association rules (lift/confidence).

    Uses mlxtend apriori when available; otherwise a robust pairwise
    co-occurrence fallback so results never depend on a heavy optional dep.
    """
    if orders.empty or "category" not in orders.columns:
        return []

    # Build per-customer category baskets.
    baskets = (
        orders.dropna(subset=["category"])
        .groupby("customer_id")["category"]
        .apply(lambda s: sorted(set(s)))
    )
    baskets = [b for b in baskets if len(b) >= 2]
    n_baskets = len(baskets)
    if n_baskets == 0:
        return []

    try:
        from mlxtend.frequent_patterns import apriori, association_rules
        from mlxtend.preprocessing import TransactionEncoder

        te = TransactionEncoder()
        arr = te.fit_transform(baskets)
        bdf = pd.DataFrame(arr, columns=te.columns_)
        freq = apriori(bdf, min_support=0.02, use_colnames=True)
        if freq.empty:
            raise ValueError("no frequent itemsets")
        rules = association_rules(freq, metric="lift", min_threshold=1.0)
        rules = rules.sort_values("lift", ascending=False).head(top_n)
        return [
            {
                "antecedents": list(r["antecedents"]),
                "consequents": list(r["consequents"]),
                "support": round(float(r["support"]), 3),
                "confidence": round(float(r["confidence"]), 3),
                "lift": round(float(r["lift"]), 3),
            }
            for _, r in rules.iterrows()
        ]
    except Exception:
        # Pairwise co-occurrence fallback.
        counts: dict[str, int] = {}
        pair_counts: dict[tuple[str, str], int] = {}
        for b in baskets:
            for item in b:
                counts[item] = counts.get(item, 0) + 1
            for a, c in combinations(b, 2):
                key = tuple(sorted((a, c)))
                pair_counts[key] = pair_counts.get(key, 0) + 1
        rules = []
        for (a, c), pc in pair_counts.items():
            support = pc / n_baskets
            conf = pc / counts[a]
            lift = conf / (counts[c] / n_baskets)
            rules.append({
                "antecedents": [a], "consequents": [c],
                "support": round(support, 3), "confidence": round(conf, 3),
                "lift": round(lift, 3),
            })
        rules.sort(key=lambda x: x["lift"], reverse=True)
        return rules[:top_n]


def product_affinity(orders: pd.DataFrame, top_n: int = 12) -> list[dict[str, Any]]:
    """Product-pair affinity edges for a network graph."""
    if orders.empty or "product" not in orders.columns:
        return []
    baskets = (
        orders.dropna(subset=["product"])
        .groupby("customer_id")["product"]
        .apply(lambda s: sorted(set(s)))
    )
    pair_counts: dict[tuple[str, str], int] = {}
    for b in baskets:
        for a, c in combinations(b, 2):
            key = tuple(sorted((a, c)))
            pair_counts[key] = pair_counts.get(key, 0) + 1
    edges = [
        {"source": a, "target": c, "weight": w}
        for (a, c), w in sorted(pair_counts.items(), key=lambda x: -x[1])[:top_n]
    ]
    return edges


def analyze_behavior(db: Session, dormant_days: int = 180) -> dict[str, Any]:
    df = build_feature_frame(db)
    orders = load_orders_frame(db)
    if df.empty:
        return {"summary": {}, "market_basket": [], "affinity": []}

    repeat_customers = int((df["frequency"] >= 2).sum())
    one_time = int((df["frequency"] == 1).sum())
    dormant = int((df["recency_days"] > dormant_days).sum())
    avg_cycle = float(df["interpurchase_days"].median())

    # Cross/up-sell candidates: high health, narrow category breadth.
    cross_sell = int(((df["distinct_categories"] <= 1) & (df["frequency"] >= 2)).sum())
    up_sell = int(((df["avg_order_value"] < df["avg_order_value"].median()) &
                   (df["frequency"] >= 3)).sum())

    # Brand loyalty proxy: share of customers buying mostly one category.
    loyalty = float((df["distinct_categories"] <= 1).mean())

    summary = {
        "repeat_customers": repeat_customers,
        "one_time_buyers": one_time,
        "dormant_customers": dormant,
        "median_purchase_cycle_days": round(avg_cycle, 1),
        "cross_sell_candidates": cross_sell,
        "up_sell_candidates": up_sell,
        "brand_loyalty_share": round(loyalty, 3),
        "repeat_rate": round(repeat_customers / max(len(df), 1), 3),
    }
    return {
        "summary": summary,
        "market_basket": market_basket(orders),
        "affinity": product_affinity(orders),
    }
