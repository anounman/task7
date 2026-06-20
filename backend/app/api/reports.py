"""Report endpoints: generate and download executive/ROI/segmentation reports."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, get_current_user, require_role
from app.core.security import Role
from app.db.base import get_db
from app.db.repositories import AuditLogRepository
from app.services import reports

router = APIRouter(prefix="/reports", tags=["reports"])

_MEDIA = {
    "pdf": "application/pdf",
    "csv": "text/csv",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}


def _serve(path, fmt: str):
    return FileResponse(path, media_type=_MEDIA[fmt], filename=path.name)


@router.get("/executive.pdf")
def executive_pdf(db: Session = Depends(get_db),
                  user: CurrentUser = Depends(get_current_user)):
    try:
        path = reports.export_executive_pdf(db)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {exc}")
    AuditLogRepository(db).record("report_pdf", actor=user.sub, resource="reports")
    db.commit()
    return _serve(path, "pdf")


@router.get("/customers.csv")
def customers_csv(db: Session = Depends(get_db),
                  user: CurrentUser = Depends(get_current_user)):
    return _serve(reports.export_csv(db), "csv")


@router.get("/segmentation.xlsx")
def segmentation_xlsx(db: Session = Depends(get_db),
                      user: CurrentUser = Depends(get_current_user)):
    return _serve(reports.export_excel(db), "xlsx")


@router.get("/summary.pptx")
def summary_pptx(db: Session = Depends(get_db),
                 user: CurrentUser = Depends(require_role(Role.ANALYST))):
    try:
        path = reports.export_pptx(db)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"PPTX generation failed: {exc}")
    return _serve(path, "pptx")
