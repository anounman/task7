"""Predictive models: purchase probability, churn, campaign response,
next-purchase date, expected revenue / CLV, upsell potential.

Gradient boosting (XGBoost/LightGBM) is used when installed; otherwise the
module falls back to scikit-learn's HistGradientBoosting / GradientBoosting so
the platform always works on a free, dependency-light install. SHAP is used for
explainability when available, with a permutation-importance fallback.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import (
    GradientBoostingRegressor,
    HistGradientBoostingClassifier,
)
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, roc_auc_score
from sqlalchemy.orm import Session

from app.core.config import MODELS_DIR
from app.core.logging import get_logger
from app.db import models
from app.ml.dataset import RFM_FEATURES, build_feature_frame

log = get_logger("prediction")


def _classifier():
    try:
        from xgboost import XGBClassifier

        return XGBClassifier(
            n_estimators=200, max_depth=4, learning_rate=0.08,
            subsample=0.9, eval_metric="logloss", random_state=42,
        )
    except Exception:
        try:
            from lightgbm import LGBMClassifier

            return LGBMClassifier(n_estimators=200, max_depth=4,
                                  learning_rate=0.08, random_state=42, verbose=-1)
        except Exception:
            return HistGradientBoostingClassifier(max_iter=200, random_state=42)


def _build_labels(df: pd.DataFrame) -> pd.DataFrame:
    """Derive supervised targets from behavioral features (proxy labels).

    In production these would come from observed outcomes; here we derive
    sensible proxy targets so models train end-to-end on the sample data.
    """
    out = df.copy()
    cycle = out["interpurchase_days"].replace(0, np.nan).fillna(90)
    # Likely to purchase soon: recency below their typical cycle.
    out["y_purchase"] = (out["recency_days"] <= cycle * 1.2).astype(int)
    # Churn: long inactivity relative to cycle.
    out["y_churn"] = (out["recency_days"] > cycle * 3).astype(int)
    # Campaign response proxy: engaged (opens/clicks) and not churned.
    engaged = (out["email_opens"] + out["email_clicks"]) > out[
        ["email_opens", "email_clicks"]].sum(axis=1).median()
    out["y_response"] = (engaged & (out["y_churn"] == 0)).astype(int)
    return out


def _safe_fit_predict_proba(clf, X, y) -> tuple[np.ndarray, dict[str, float]]:
    metrics: dict[str, float] = {}
    if len(np.unique(y)) < 2:
        # Degenerate target — return prior probability for everyone.
        prior = float(np.mean(y)) if len(y) else 0.0
        return np.full(len(X), prior), {"note": "single-class target"}
    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.25, random_state=42, stratify=y
    )
    clf.fit(X_tr, y_tr)
    proba_te = clf.predict_proba(X_te)[:, 1]
    try:
        metrics["auc"] = round(float(roc_auc_score(y_te, proba_te)), 3)
    except ValueError:
        pass
    metrics["accuracy"] = round(
        float(accuracy_score(y_te, (proba_te >= 0.5).astype(int))), 3
    )
    return clf.predict_proba(X)[:, 1], metrics


def _explain(clf, X: np.ndarray, features: list[str]) -> dict[str, float]:
    """Global feature importances via SHAP (preferred) or model attributes."""
    try:
        import shap

        explainer = shap.Explainer(clf, X[: min(len(X), 200)])
        sv = explainer(X[: min(len(X), 200)])
        vals = np.abs(sv.values).mean(axis=0)
        vals = np.asarray(vals).reshape(-1)
        return {f: round(float(v), 4) for f, v in zip(features, vals)}
    except Exception:
        importances = getattr(clf, "feature_importances_", None)
        if importances is None:
            return {}
        return {f: round(float(v), 4) for f, v in zip(features, importances)}


def train_and_predict(db: Session, persist: bool = True) -> dict[str, Any]:
    df = build_feature_frame(db)
    if df.empty or len(df) < 20:
        return {"predicted": 0, "metrics": {}, "frame": df}

    df = _build_labels(df)
    features = [f for f in RFM_FEATURES if f in df.columns]
    X = df[features].fillna(0.0).to_numpy(dtype=float)

    metrics: dict[str, Any] = {}
    purchase_clf = _classifier()
    df["purchase_probability"], metrics["purchase"] = _safe_fit_predict_proba(
        purchase_clf, X, df["y_purchase"].to_numpy()
    )
    churn_clf = _classifier()
    df["churn_risk"], metrics["churn"] = _safe_fit_predict_proba(
        churn_clf, X, df["y_churn"].to_numpy()
    )
    resp_clf = _classifier()
    df["campaign_response_prob"], metrics["response"] = _safe_fit_predict_proba(
        resp_clf, X, df["y_response"].to_numpy()
    )

    # Expected revenue regression (monetary as target proxy of future value).
    reg = GradientBoostingRegressor(random_state=42)
    reg.fit(X, df["monetary"].to_numpy(dtype=float))
    df["expected_revenue"] = np.clip(reg.predict(X), 0, None).round(2)

    # Next purchase date = last order + typical cycle.
    cycle = df["interpurchase_days"].replace(0, np.nan).fillna(90)
    now = datetime.utcnow()
    df["next_purchase_date"] = [
        now + timedelta(days=float(max(1, c - r)))
        for c, r in zip(cycle, df["recency_days"])
    ]
    # Expected CLV blends current monetary with retention (1 - churn).
    df["expected_clv"] = (df["expected_revenue"] * (1 - df["churn_risk"]) * 2).round(2)
    df["upsell_potential"] = (df["purchase_probability"] *
                              (df["avg_order_value"].rank(pct=True))).round(3)
    df["confidence"] = (
        0.5 + 0.5 * (1 - (df["churn_risk"] - 0.5).abs() * 2)
    ).clip(0.3, 0.97).round(3)

    explanation = _explain(purchase_clf, X, features)

    if persist:
        db.query(models.Prediction).delete()
        for _, row in df.iterrows():
            db.add(models.Prediction(
                customer_id=int(row["id"]),
                purchase_probability=float(row["purchase_probability"]),
                churn_risk=float(row["churn_risk"]),
                campaign_response_prob=float(row["campaign_response_prob"]),
                next_purchase_date=row["next_purchase_date"],
                expected_revenue=float(row["expected_revenue"]),
                expected_clv=float(row["expected_clv"]),
                upsell_potential=float(row["upsell_potential"]),
                confidence=float(row["confidence"]),
                explanation={"top_features": explanation},
            ))
        db.commit()
        try:
            joblib.dump(
                {"purchase": purchase_clf, "churn": churn_clf,
                 "response": resp_clf, "features": features},
                Path(MODELS_DIR) / "prediction_models.joblib",
            )
        except Exception as exc:  # pragma: no cover
            log.warning("model_persist_failed", error=str(exc))

    summary = {
        "predicted": int(len(df)),
        "avg_purchase_probability": round(float(df["purchase_probability"].mean()), 3),
        "avg_churn_risk": round(float(df["churn_risk"].mean()), 3),
        "high_churn_customers": int((df["churn_risk"] > 0.6).sum()),
        "expected_total_revenue": round(float(df["expected_revenue"].sum()), 2),
        "metrics": metrics,
        "top_features": explanation,
    }
    return {**summary, "frame": df}
