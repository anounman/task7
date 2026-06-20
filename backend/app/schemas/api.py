"""Pydantic request/response schemas for the REST API."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


# ---- Auth ----
class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str | None = None
    role: str

    class Config:
        from_attributes = True


# ---- Customers ----
class CustomerOut(BaseModel):
    id: int
    external_id: str
    email: str | None = None
    name: str | None = None
    age: int | None = None
    gender: str | None = None
    country: str | None = None
    favorite_category: str | None = None
    clv: float = 0.0
    avg_order_value: float = 0.0
    health_score: float | None = None
    status: str = "active"
    last_purchase_date: datetime | None = None


class ImportResponse(BaseModel):
    imported: int
    updated: int
    data_quality: dict


# ---- Campaign ----
class CampaignRecommendRequest(BaseModel):
    segment: str | None = Field(None, description="Target segment name")
    product: str | None = Field(None, description="Product/category focus")
    goal: str | None = Field(None, description="Free-text marketing goal")


class CampaignAnalyzeRequest(BaseModel):
    campaign_id: int | None = None
    sales_before: float | None = None
    sales_after: float | None = None
    contacts: int | None = None
    conversions: int | None = None
    cost: float | None = None
    clicks: int | None = None
    opens: int | None = None
    margin: float = 0.4


# ---- Generic ----
class MessageResponse(BaseModel):
    message: str
