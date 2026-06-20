"""Segmentation endpoints: read stored segments or recompute via ML."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, get_current_user, require_role
from app.core.security import Role
from app.db.base import get_db
from app.db.repositories import AuditLogRepository, SegmentRepository
from app.ml import segmentation

router = APIRouter(prefix="/segments", tags=["segments"])


@router.get("")
def get_segments(db: Session = Depends(get_db),
                 user: CurrentUser = Depends(get_current_user)):
    dist = SegmentRepository(db).distribution()
    if not dist:
        # Compute on demand if not yet segmented.
        result = segmentation.segment_customers(db, persist=True)
        return {"segments": result["segments"], "distribution": result["distribution"],
                "silhouette": result["silhouette"]}
    return {"distribution": {name: count for name, count in dist}}


@router.post("/run")
def run_segmentation(db: Session = Depends(get_db),
                     user: CurrentUser = Depends(require_role(Role.ANALYST))):
    result = segmentation.segment_customers(db, persist=True)
    AuditLogRepository(db).record("segmentation_run", actor=user.sub, resource="segments")
    db.commit()
    return {k: v for k, v in result.items() if k != "frame"}
