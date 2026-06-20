"""Prediction endpoints: list customer predictions or retrain models."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, get_current_user, require_role
from app.core.security import Role
from app.db.base import get_db
from app.db import models
from app.db.repositories import AuditLogRepository
from app.ml import prediction

router = APIRouter(prefix="/predictions", tags=["predictions"])


@router.get("")
def list_predictions(limit: int = Query(50, le=500), offset: int = 0,
                     db: Session = Depends(get_db),
                     user: CurrentUser = Depends(get_current_user)):
    rows = (db.query(models.Prediction)
            .order_by(models.Prediction.churn_risk.desc())
            .limit(limit).offset(offset).all())
    return [{
        "customer_id": r.customer_id,
        "purchase_probability": r.purchase_probability,
        "churn_risk": r.churn_risk,
        "campaign_response_prob": r.campaign_response_prob,
        "next_purchase_date": r.next_purchase_date.isoformat() if r.next_purchase_date else None,
        "expected_revenue": r.expected_revenue,
        "expected_clv": r.expected_clv,
        "upsell_potential": r.upsell_potential,
        "confidence": r.confidence,
        "explanation": r.explanation,
    } for r in rows]


@router.post("/run")
def run_predictions(db: Session = Depends(get_db),
                    user: CurrentUser = Depends(require_role(Role.ANALYST))):
    result = prediction.train_and_predict(db, persist=True)
    result.pop("frame", None)
    AuditLogRepository(db).record("prediction_run", actor=user.sub, resource="predictions")
    db.commit()
    return result
