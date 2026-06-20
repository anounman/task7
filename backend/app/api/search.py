"""Search endpoint: customer lookup + customer-similarity search (embeddings).

Similarity uses the numeric RFM/behavior feature vector (free, local) to find
look-alike customers via cosine distance — no external embedding API needed.
"""
from __future__ import annotations

import numpy as np
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, get_current_user
from app.db.base import get_db
from app.db.repositories import CustomerRepository
from app.ml.dataset import RFM_FEATURES, build_feature_frame

router = APIRouter(prefix="/search", tags=["search"])


@router.get("")
def search(q: str = Query(..., min_length=1),
           db: Session = Depends(get_db),
           user: CurrentUser = Depends(get_current_user)):
    repo = CustomerRepository(db)
    matches = repo.search(q)
    return {"query": q, "results": [{
        "id": c.id, "external_id": c.external_id, "country": c.country,
        "favorite_category": c.favorite_category, "clv": c.clv,
        "health_score": c.health_score, "status": c.status,
    } for c in matches]}


@router.get("/similar/{customer_id}")
def similar_customers(customer_id: int, top_k: int = Query(5, le=25),
                      db: Session = Depends(get_db),
                      user: CurrentUser = Depends(get_current_user)):
    df = build_feature_frame(db)
    if df.empty or customer_id not in set(df["id"]):
        return {"customer_id": customer_id, "similar": []}
    features = [f for f in RFM_FEATURES if f in df.columns]
    X = df[features].fillna(0.0).to_numpy(dtype=float)
    # Standardize for fair cosine distance.
    mu, sd = X.mean(axis=0), X.std(axis=0) + 1e-9
    Xs = (X - mu) / sd
    idx = df.index[df["id"] == customer_id][0]
    target = Xs[df.index.get_loc(idx)]
    sims = Xs @ target / (np.linalg.norm(Xs, axis=1) * np.linalg.norm(target) + 1e-9)
    order = np.argsort(-sims)
    results = []
    for i in order:
        row = df.iloc[i]
        if int(row["id"]) == customer_id:
            continue
        results.append({"id": int(row["id"]), "external_id": row["external_id"],
                        "similarity": round(float(sims[i]), 3)})
        if len(results) >= top_k:
            break
    return {"customer_id": customer_id, "similar": results}
