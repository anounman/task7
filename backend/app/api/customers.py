"""Customer endpoints: import, list, and full customer profile detail."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, get_current_user, require_role
from app.core.security import Role
from app.db.base import get_db
from app.db import models
from app.db.repositories import (
    AuditLogRepository,
    CustomerRepository,
    OrderRepository,
    PredictionRepository,
)
from app.ml import cleaning, profiling
from app.ml.ingestion import read_bytes
from app.schemas.api import CustomerOut, ImportResponse
from app.services import gemini

router = APIRouter(prefix="/customers", tags=["customers"])


@router.post("/import", response_model=ImportResponse)
async def import_customers(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role(Role.MARKETING_MANAGER)),
):
    content = await file.read()
    try:
        df = read_bytes(file.filename or "upload.csv", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    report = cleaning.assess_quality(df)
    cleaned, actions = cleaning.clean(df)
    report["cleaning_actions"] = actions

    repo = CustomerRepository(db)
    imported = updated = 0
    for _, row in cleaned.iterrows():
        ext = str(row.get("customer_id") or row.get("external_id") or "").strip()
        if not ext:
            continue
        existing = repo.get_by_external_id(ext)
        fields = {c: row[c] for c in [
            "age", "gender", "country", "location", "favorite_category",
            "marketing_channel", "payment_method", "device_type",
        ] if c in cleaned.columns}
        repo.upsert(ext, email=row.get("email"), name=row.get("name"), **fields)
        if existing:
            updated += 1
        else:
            imported += 1
    db.commit()
    profiling.profile_customers(db, persist=True)
    AuditLogRepository(db).record("customers_import", actor=user.sub,
                                  resource="customers",
                                  detail=f"imported={imported} updated={updated}")
    db.commit()
    return ImportResponse(imported=imported, updated=updated, data_quality=report)


@router.get("", response_model=list[CustomerOut])
def list_customers(
    limit: int = Query(50, le=500),
    offset: int = 0,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    repo = CustomerRepository(db)
    customers = repo.list(limit=limit, offset=offset)
    # PII visible only to manager+; lower roles get masked values.
    from app.core.security import role_satisfies

    can_see_pii = role_satisfies(user.role, Role.ANALYST)
    out = []
    for c in customers:
        pii = repo.decrypt_pii(c) if can_see_pii else {"email": None, "name": None}
        out.append(CustomerOut(
            id=c.id, external_id=c.external_id, email=pii["email"], name=pii["name"],
            age=c.age, gender=c.gender, country=c.country,
            favorite_category=c.favorite_category, clv=c.clv,
            avg_order_value=c.avg_order_value, health_score=c.health_score,
            status=c.status, last_purchase_date=c.last_purchase_date,
        ))
    return out


@router.get("/{customer_id}")
def customer_detail(
    customer_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    repo = CustomerRepository(db)
    c = repo.get(customer_id)
    if not c:
        raise HTTPException(status_code=404, detail="Customer not found")

    orders = OrderRepository(db).for_customer(customer_id)
    pred = PredictionRepository(db).for_customer(customer_id)
    seg = (db.query(models.CustomerSegment)
           .filter(models.CustomerSegment.customer_id == customer_id).first())
    pii = repo.decrypt_pii(c)

    history = [{
        "date": o.order_date.strftime("%Y-%m-%d"),
        "amount": o.amount, "quantity": o.quantity,
        "product": o.product.name if o.product else None,
    } for o in orders]

    ai_summary = gemini.executive_summary({
        "customers": 1, "avg_clv": c.clv, "avg_health_score": c.health_score,
        "high_churn_customers": 1 if (pred and (pred.churn_risk or 0) > 0.6) else 0,
    })

    return {
        "id": c.id, "external_id": c.external_id,
        "name": pii["name"], "email": pii["email"],
        "age": c.age, "gender": c.gender, "country": c.country,
        "favorite_category": c.favorite_category,
        "clv": c.clv, "health_score": c.health_score,
        "avg_order_value": c.avg_order_value, "status": c.status,
        "segment": seg.segment_name if seg else None,
        "segment_confidence": seg.confidence if seg else None,
        "risk_score": pred.churn_risk if pred else None,
        "purchase_probability": pred.purchase_probability if pred else None,
        "predicted_next_purchase": pred.next_purchase_date.isoformat()
        if pred and pred.next_purchase_date else None,
        "expected_clv": pred.expected_clv if pred else None,
        "purchase_history": history,
        "behavior_timeline": history,
        "ai_summary": ai_summary,
    }
