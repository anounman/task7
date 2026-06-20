"""AI marketing insights endpoint (natural-language advisor)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, get_current_user
from app.db.base import get_db
from app.ml import behavior, profiling
from app.services import gemini

router = APIRouter(prefix="/insights", tags=["insights"])


@router.get("")
def get_insights(db: Session = Depends(get_db),
                 user: CurrentUser = Depends(get_current_user)):
    profile = profiling.profile_customers(db, persist=False).get("summary", {})
    behavior_sum = behavior.analyze_behavior(db).get("summary", {})
    context = {**profile, **behavior_sum}
    narrative = gemini.marketing_insights(context)
    return {"insights": narrative, "context": context,
            "llm_used": gemini.available()}
