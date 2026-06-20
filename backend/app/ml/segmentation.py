"""Customer segmentation via KMeans with business-friendly labels.

Clusters customers on scaled RFM + behavioral features, auto-selects K by
silhouette score, then maps each cluster to a named marketing segment using
the cluster centroid profile. Confidence combines silhouette quality with each
customer's proximity to its centroid.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_samples, silhouette_score
from sklearn.preprocessing import StandardScaler
from sqlalchemy.orm import Session

from app.db import models
from app.ml.dataset import RFM_FEATURES, build_feature_frame


def _label_cluster(stats: dict[str, float]) -> str:
    """Map a centroid's relative feature levels (0..1) to a segment name."""
    recency = stats["recency_days"]      # high = bad (long since purchase)
    freq = stats["frequency"]
    monetary = stats["monetary"]
    aov = stats["avg_order_value"]
    coupon = stats["coupon_usage"]

    if recency > 0.75 and freq < 0.35:
        return "Churn Risk" if monetary > 0.4 else "Inactive Customers"
    if recency > 0.55 and freq < 0.5:
        return "At Risk"
    if freq > 0.7 and monetary > 0.7:
        return "VIP Customers"
    if monetary > 0.65 and aov > 0.6:
        return "High Value"
    if freq > 0.6:
        return "Frequent Buyers"
    if coupon > 0.6 and aov < 0.45:
        return "Price Sensitive"
    if freq < 0.3 and recency < 0.4:
        return "New Customers"
    return "Occasional Buyers"


def segment_customers(db: Session, k_range: tuple[int, int] = (3, 8),
                      persist: bool = True) -> dict[str, Any]:
    df = build_feature_frame(db)
    if df.empty or len(df) < (k_range[0] + 1):
        return {"segments": [], "distribution": {}, "silhouette": 0.0, "frame": df}

    features = [f for f in RFM_FEATURES if f in df.columns]
    X = df[features].fillna(0.0).to_numpy(dtype=float)
    scaler = StandardScaler()
    Xs = scaler.fit_transform(X)

    # Choose K by silhouette.
    best_k, best_score, best_model = k_range[0], -1.0, None
    max_k = min(k_range[1], len(df) - 1)
    for k in range(k_range[0], max_k + 1):
        model = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = model.fit_predict(Xs)
        if len(set(labels)) < 2:
            continue
        score = silhouette_score(Xs, labels)
        if score > best_score:
            best_k, best_score, best_model = k, score, model

    if best_model is None:
        best_model = KMeans(n_clusters=k_range[0], random_state=42, n_init=10).fit(Xs)
        best_score = 0.0

    labels = best_model.predict(Xs)
    df = df.copy()
    df["cluster"] = labels

    # Per-sample silhouette -> confidence.
    try:
        sil = silhouette_samples(Xs, labels)
    except Exception:
        sil = np.zeros(len(df))
    df["confidence"] = np.clip((sil + 1) / 2, 0.05, 0.99).round(3)

    # Normalized centroid stats per cluster for labeling.
    norm_df = pd.DataFrame(
        (X - X.min(axis=0)) / (np.ptp(X, axis=0) + 1e-9), columns=features
    )
    norm_df["cluster"] = labels
    cluster_label: dict[int, str] = {}
    used: dict[str, int] = {}
    for cid, grp in norm_df.groupby("cluster"):
        stats = grp[features].mean().to_dict()
        base = _label_cluster(stats)
        # Disambiguate duplicate labels.
        if base in used:
            used[base] += 1
            label = f"{base} {used[base]}"
        else:
            used[base] = 1
            label = base
        cluster_label[int(cid)] = label

    df["segment_name"] = df["cluster"].map(cluster_label)

    if persist:
        seg_tbl = db.query(models.CustomerSegment)
        seg_tbl.delete()
        for _, row in df.iterrows():
            db.add(models.CustomerSegment(
                customer_id=int(row["id"]),
                segment_name=row["segment_name"],
                cluster_id=int(row["cluster"]),
                confidence=float(row["confidence"]),
            ))
        db.commit()

    dist = df["segment_name"].value_counts().to_dict()
    segments = []
    for name, grp in df.groupby("segment_name"):
        segments.append({
            "name": name,
            "size": int(len(grp)),
            "avg_clv": round(float(grp.get("monetary", pd.Series([0])).mean()), 2),
            "avg_recency_days": round(float(grp["recency_days"].mean()), 1),
            "avg_frequency": round(float(grp["frequency"].mean()), 2),
            "confidence": round(float(grp["confidence"].mean()), 3),
        })
    segments.sort(key=lambda s: s["size"], reverse=True)

    return {
        "segments": segments,
        "distribution": {k: int(v) for k, v in dist.items()},
        "silhouette": round(float(best_score), 3),
        "k": int(best_k),
        "frame": df,
    }
