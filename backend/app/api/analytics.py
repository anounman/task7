"""Analytics endpoint: KPI snapshot and stored metric series."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, get_current_user
from app.db.base import get_db
from app.services import analytics_service

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("")
def get_analytics(db: Session = Depends(get_db),
                  user: CurrentUser = Depends(get_current_user)):
    return {
        "kpis": analytics_service.kpi_snapshot(db),
        "segment_distribution": analytics_service.segment_distribution(db),
        "monthly_revenue": analytics_service.monthly_revenue(db),
        "country_revenue": analytics_service.country_revenue(db),
    }
