"""Normalized SQLAlchemy ORM models for the Customer Data Platform.

Tables: Users, Customers, Orders, Products, Categories, Campaigns,
CampaignResults, CustomerSegments, Predictions, Recommendations,
MarketingChannels, Analytics, AuditLogs, Settings.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow
    )


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str | None] = mapped_column(String(255))
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(50), default="analyst")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Category(Base, TimestampMixin):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(Text)

    products: Mapped[list["Product"]] = relationship(back_populates="category")


class Product(Base, TimestampMixin):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sku: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255), index=True)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"))
    price: Mapped[float] = mapped_column(Float, default=0.0)

    category: Mapped[Category | None] = relationship(back_populates="products")


class Customer(Base, TimestampMixin):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    external_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    # PII (encrypted at rest by the repository layer)
    email_enc: Mapped[str | None] = mapped_column(Text)
    name_enc: Mapped[str | None] = mapped_column(Text)

    age: Mapped[int | None] = mapped_column(Integer)
    gender: Mapped[str | None] = mapped_column(String(20))
    location: Mapped[str | None] = mapped_column(String(120))
    country: Mapped[str | None] = mapped_column(String(80), index=True)

    marketing_channel: Mapped[str | None] = mapped_column(String(60))
    payment_method: Mapped[str | None] = mapped_column(String(60))
    device_type: Mapped[str | None] = mapped_column(String(40))
    favorite_category: Mapped[str | None] = mapped_column(String(120))

    # Engagement signals
    email_opens: Mapped[int] = mapped_column(Integer, default=0)
    email_clicks: Mapped[int] = mapped_column(Integer, default=0)
    website_visits: Mapped[int] = mapped_column(Integer, default=0)
    session_duration: Mapped[float] = mapped_column(Float, default=0.0)
    cart_abandonment: Mapped[int] = mapped_column(Integer, default=0)
    coupon_usage: Mapped[int] = mapped_column(Integer, default=0)

    status: Mapped[str] = mapped_column(String(40), default="active", index=True)
    last_purchase_date: Mapped[datetime | None] = mapped_column(DateTime)

    # Derived metrics (filled by profiling agent)
    clv: Mapped[float] = mapped_column(Float, default=0.0)
    rfm_recency: Mapped[int | None] = mapped_column(Integer)
    rfm_frequency: Mapped[int | None] = mapped_column(Integer)
    rfm_monetary: Mapped[float | None] = mapped_column(Float)
    avg_order_value: Mapped[float] = mapped_column(Float, default=0.0)
    health_score: Mapped[float | None] = mapped_column(Float)

    orders: Mapped[list["Order"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )


class Order(Base, TimestampMixin):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id"), index=True
    )
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"))
    order_date: Mapped[datetime] = mapped_column(DateTime, index=True)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    amount: Mapped[float] = mapped_column(Float, default=0.0)
    channel: Mapped[str | None] = mapped_column(String(60))
    campaign_id: Mapped[int | None] = mapped_column(ForeignKey("campaigns.id"))

    customer: Mapped[Customer] = relationship(back_populates="orders")
    product: Mapped[Product | None] = relationship()


class MarketingChannel(Base, TimestampMixin):
    __tablename__ = "marketing_channels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)  # email/sms/push/meta/google
    cost_per_contact: Mapped[float] = mapped_column(Float, default=0.0)
    avg_conversion_rate: Mapped[float] = mapped_column(Float, default=0.0)


class Campaign(Base, TimestampMixin):
    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    channel: Mapped[str | None] = mapped_column(String(60))
    segment: Mapped[str | None] = mapped_column(String(120))
    product_focus: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(40), default="planned")
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime)
    budget: Mapped[float] = mapped_column(Float, default=0.0)
    start_date: Mapped[datetime | None] = mapped_column(DateTime)
    end_date: Mapped[datetime | None] = mapped_column(DateTime)

    results: Mapped[list["CampaignResult"]] = relationship(
        back_populates="campaign", cascade="all, delete-orphan"
    )


class CampaignResult(Base, TimestampMixin):
    __tablename__ = "campaign_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id"), index=True)
    sales_before: Mapped[float] = mapped_column(Float, default=0.0)
    sales_after: Mapped[float] = mapped_column(Float, default=0.0)
    revenue_uplift: Mapped[float] = mapped_column(Float, default=0.0)
    conversion_rate: Mapped[float] = mapped_column(Float, default=0.0)
    click_through_rate: Mapped[float] = mapped_column(Float, default=0.0)
    open_rate: Mapped[float] = mapped_column(Float, default=0.0)
    cac: Mapped[float] = mapped_column(Float, default=0.0)
    roas: Mapped[float] = mapped_column(Float, default=0.0)
    incremental_revenue: Mapped[float] = mapped_column(Float, default=0.0)
    incremental_profit: Mapped[float] = mapped_column(Float, default=0.0)
    roi: Mapped[float] = mapped_column(Float, default=0.0)
    p_value: Mapped[float | None] = mapped_column(Float)
    significant: Mapped[bool] = mapped_column(Boolean, default=False)

    campaign: Mapped[Campaign] = relationship(back_populates="results")


class CustomerSegment(Base, TimestampMixin):
    __tablename__ = "customer_segments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    segment_name: Mapped[str] = mapped_column(String(120), index=True)
    cluster_id: Mapped[int | None] = mapped_column(Integer)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)


class Prediction(Base, TimestampMixin):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    purchase_probability: Mapped[float | None] = mapped_column(Float)
    churn_risk: Mapped[float | None] = mapped_column(Float)
    campaign_response_prob: Mapped[float | None] = mapped_column(Float)
    next_purchase_date: Mapped[datetime | None] = mapped_column(DateTime)
    expected_revenue: Mapped[float | None] = mapped_column(Float)
    expected_clv: Mapped[float | None] = mapped_column(Float)
    upsell_potential: Mapped[float | None] = mapped_column(Float)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    explanation: Mapped[dict | None] = mapped_column(JSON)


class Recommendation(Base, TimestampMixin):
    __tablename__ = "recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    segment: Mapped[str | None] = mapped_column(String(120))
    audience: Mapped[str | None] = mapped_column(String(255))
    product: Mapped[str | None] = mapped_column(String(120))
    channel: Mapped[str | None] = mapped_column(String(60))
    best_weekday: Mapped[str | None] = mapped_column(String(20))
    best_hour: Mapped[int | None] = mapped_column(Integer)
    best_month: Mapped[str | None] = mapped_column(String(20))
    expected_conversion: Mapped[float | None] = mapped_column(Float)
    expected_revenue: Mapped[float | None] = mapped_column(Float)
    expected_roi: Mapped[float | None] = mapped_column(Float)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    reasoning: Mapped[str | None] = mapped_column(Text)
    requires_human_review: Mapped[bool] = mapped_column(Boolean, default=True)
    approved: Mapped[bool] = mapped_column(Boolean, default=False)


class Analytics(Base, TimestampMixin):
    __tablename__ = "analytics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    metric: Mapped[str] = mapped_column(String(120), index=True)
    value: Mapped[float] = mapped_column(Float, default=0.0)
    dimension: Mapped[str | None] = mapped_column(String(120))
    payload: Mapped[dict | None] = mapped_column(JSON)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, index=True)
    actor: Mapped[str | None] = mapped_column(String(255))
    action: Mapped[str] = mapped_column(String(120))
    resource: Mapped[str | None] = mapped_column(String(120))
    detail: Mapped[str | None] = mapped_column(Text)
    ip_address: Mapped[str | None] = mapped_column(String(64))


class Setting(Base, TimestampMixin):
    __tablename__ = "settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    value: Mapped[str | None] = mapped_column(Text)
