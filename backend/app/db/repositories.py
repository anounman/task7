"""Repository pattern: thin data-access objects over SQLAlchemy sessions.

Keeps ORM/query logic out of services and routers (Clean Architecture).
Customer PII is encrypted/decrypted transparently here.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Generic, TypeVar

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.encryption import decrypt, encrypt
from app.db import models

T = TypeVar("T")


class BaseRepository(Generic[T]):
    model: type

    def __init__(self, db: Session):
        self.db = db

    def get(self, id_: int) -> T | None:
        return self.db.get(self.model, id_)

    def list(self, limit: int = 100, offset: int = 0) -> list[T]:
        stmt = select(self.model).limit(limit).offset(offset)
        return list(self.db.execute(stmt).scalars().all())

    def count(self) -> int:
        return self.db.execute(select(func.count()).select_from(self.model)).scalar_one()

    def add(self, obj: T) -> T:
        self.db.add(obj)
        self.db.flush()
        return obj

    def commit(self) -> None:
        self.db.commit()


class UserRepository(BaseRepository[models.User]):
    model = models.User

    def get_by_email(self, email: str) -> models.User | None:
        stmt = select(models.User).where(models.User.email == email)
        return self.db.execute(stmt).scalar_one_or_none()


class CustomerRepository(BaseRepository[models.Customer]):
    model = models.Customer

    def get_by_external_id(self, external_id: str) -> models.Customer | None:
        stmt = select(models.Customer).where(
            models.Customer.external_id == str(external_id)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def upsert(self, external_id: str, *, email: str | None = None,
               name: str | None = None, **fields: Any) -> models.Customer:
        obj = self.get_by_external_id(external_id)
        if obj is None:
            obj = models.Customer(external_id=str(external_id))
            self.db.add(obj)
        if email is not None:
            obj.email_enc = encrypt(email)
        if name is not None:
            obj.name_enc = encrypt(name)
        for k, v in fields.items():
            if hasattr(obj, k):
                setattr(obj, k, v)
        self.db.flush()
        return obj

    @staticmethod
    def decrypt_pii(customer: models.Customer) -> dict[str, str | None]:
        return {
            "email": decrypt(customer.email_enc),
            "name": decrypt(customer.name_enc),
        }

    def search(self, query: str, limit: int = 25) -> list[models.Customer]:
        like = f"%{query.lower()}%"
        stmt = (
            select(models.Customer)
            .where(
                func.lower(models.Customer.external_id).like(like)
                | func.lower(models.Customer.location).like(like)
                | func.lower(models.Customer.country).like(like)
                | func.lower(models.Customer.favorite_category).like(like)
            )
            .limit(limit)
        )
        return list(self.db.execute(stmt).scalars().all())


class OrderRepository(BaseRepository[models.Order]):
    model = models.Order

    def for_customer(self, customer_id: int) -> list[models.Order]:
        stmt = (
            select(models.Order)
            .where(models.Order.customer_id == customer_id)
            .order_by(models.Order.order_date)
        )
        return list(self.db.execute(stmt).scalars().all())

    def in_window(self, start: datetime, end: datetime) -> list[models.Order]:
        stmt = select(models.Order).where(
            models.Order.order_date >= start, models.Order.order_date < end
        )
        return list(self.db.execute(stmt).scalars().all())


class ProductRepository(BaseRepository[models.Product]):
    model = models.Product

    def get_by_sku(self, sku: str) -> models.Product | None:
        stmt = select(models.Product).where(models.Product.sku == sku)
        return self.db.execute(stmt).scalar_one_or_none()


class CategoryRepository(BaseRepository[models.Category]):
    model = models.Category

    def get_by_name(self, name: str) -> models.Category | None:
        stmt = select(models.Category).where(models.Category.name == name)
        return self.db.execute(stmt).scalar_one_or_none()


class CampaignRepository(BaseRepository[models.Campaign]):
    model = models.Campaign


class CampaignResultRepository(BaseRepository[models.CampaignResult]):
    model = models.CampaignResult


class SegmentRepository(BaseRepository[models.CustomerSegment]):
    model = models.CustomerSegment

    def clear(self) -> None:
        self.db.query(models.CustomerSegment).delete()

    def distribution(self) -> list[tuple[str, int]]:
        stmt = (
            select(models.CustomerSegment.segment_name, func.count())
            .group_by(models.CustomerSegment.segment_name)
        )
        return list(self.db.execute(stmt).all())


class PredictionRepository(BaseRepository[models.Prediction]):
    model = models.Prediction

    def for_customer(self, customer_id: int) -> models.Prediction | None:
        stmt = (
            select(models.Prediction)
            .where(models.Prediction.customer_id == customer_id)
            .order_by(models.Prediction.created_at.desc())
        )
        return self.db.execute(stmt).scalars().first()


class RecommendationRepository(BaseRepository[models.Recommendation]):
    model = models.Recommendation


class AnalyticsRepository(BaseRepository[models.Analytics]):
    model = models.Analytics


class AuditLogRepository(BaseRepository[models.AuditLog]):
    model = models.AuditLog

    def record(self, action: str, *, actor: str | None = None,
               resource: str | None = None, detail: str | None = None,
               ip_address: str | None = None) -> models.AuditLog:
        log = models.AuditLog(
            action=action, actor=actor, resource=resource,
            detail=detail, ip_address=ip_address,
        )
        self.db.add(log)
        self.db.flush()
        return log


class SettingRepository(BaseRepository[models.Setting]):
    model = models.Setting

    def get_value(self, key: str, default: str | None = None) -> str | None:
        stmt = select(models.Setting).where(models.Setting.key == key)
        obj = self.db.execute(stmt).scalar_one_or_none()
        return obj.value if obj else default
