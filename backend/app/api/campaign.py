"""Campaign endpoints: recommend (with human-approval flag) and analyze uplift."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, get_current_user, require_role
from app.core.security import Role
from app.db.base import get_db
from app.db import models
from app.db.repositories import AuditLogRepository
from app.ml import recommend, uplift
from app.schemas.api import CampaignAnalyzeRequest, CampaignRecommendRequest

router = APIRouter(prefix="/campaign", tags=["campaign"])


@router.post("/recommend")
def recommend_campaign(payload: CampaignRecommendRequest,
                       db: Session = Depends(get_db),
                       user: CurrentUser = Depends(require_role(Role.MARKETING_MANAGER))):
    rec = recommend.recommend_campaign(
        db, segment=payload.segment, product=payload.product,
        goal=payload.goal, use_llm=True,
    )
    rec["schedule"] = recommend.schedule_recommendation(rec)
    recommend.persist_recommendation(db, rec)
    AuditLogRepository(db).record("campaign_recommend", actor=user.sub,
                                  resource="campaign", detail=rec.get("segment"))
    db.commit()
    return rec


@router.post("/analyze")
def analyze_campaign(payload: CampaignAnalyzeRequest,
                     db: Session = Depends(get_db),
                     user: CurrentUser = Depends(require_role(Role.ANALYST))):
    if payload.campaign_id is not None:
        camp = db.get(models.Campaign, payload.campaign_id)
        if not camp:
            raise HTTPException(status_code=404, detail="Campaign not found")
        result = (db.query(models.CampaignResult)
                  .filter(models.CampaignResult.campaign_id == camp.id).first())
        start = camp.start_date or datetime.utcnow()
        if result:
            metrics = uplift.evaluate_metrics(
                sales_before=result.sales_before, sales_after=result.sales_after,
                contacts=1000, conversions=int(result.conversion_rate * 1000),
                cost=camp.budget or 1500.0,
                clicks=int(result.click_through_rate * 1000),
                opens=int(result.open_rate * 1000),
            )
        else:
            metrics = uplift.evaluate_campaign_window(db, start)
    else:
        if payload.sales_before is None or payload.sales_after is None:
            raise HTTPException(status_code=400,
                                detail="Provide campaign_id or sales_before/after")
        metrics = uplift.evaluate_metrics(
            sales_before=payload.sales_before, sales_after=payload.sales_after,
            contacts=payload.contacts or 1000, conversions=payload.conversions or 0,
            cost=payload.cost or 0.0, clicks=payload.clicks or 0,
            opens=payload.opens or 0, margin=payload.margin,
        )
    AuditLogRepository(db).record("campaign_analyze", actor=user.sub, resource="campaign")
    db.commit()
    return metrics
