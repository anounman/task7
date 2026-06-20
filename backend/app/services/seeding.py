"""Seed the database from the synthetic generator if it is empty.

Idempotent: only seeds when there are no customers. Also creates the default
admin/demo users so the REST API + RBAC are usable out of the box.
"""
from __future__ import annotations

from datetime import datetime

import pandas as pd

from app.core.logging import get_logger
from app.core.security import Role, hash_password
from app.db.base import SessionLocal
from app.db import models
from app.db.models import MarketingChannel
from app.db.repositories import UserRepository
from app.core.encryption import encrypt

log = get_logger("seeding")

DEMO_USERS = [
    ("admin@theiss.example", "admin123", "Platform Admin", Role.ADMIN),
    ("manager@theiss.example", "manager123", "Marketing Manager", Role.MARKETING_MANAGER),
    ("analyst@theiss.example", "analyst123", "Data Analyst", Role.ANALYST),
    ("exec@theiss.example", "exec123", "Executive", Role.EXECUTIVE),
    ("viewer@theiss.example", "viewer123", "Read Only", Role.READ_ONLY),
]


def _seed_users(db) -> None:
    repo = UserRepository(db)
    for email, pw, name, role in DEMO_USERS:
        if repo.get_by_email(email) is None:
            db.add(models.User(
                email=email, full_name=name, role=role.value,
                hashed_password=hash_password(pw), is_active=True,
            ))


def seed_if_empty() -> None:
    from data.generate import generate_dataframes

    db = SessionLocal()
    try:
        _seed_users(db)
        if db.query(models.Customer).count() > 0:
            db.commit()
            log.info("seed_skipped_customers_exist")
            return

        frames = generate_dataframes()

        # Categories
        cat_map: dict[str, models.Category] = {}
        for _, row in frames["categories"].iterrows():
            cat = models.Category(name=row["name"], description=row.get("group"))
            db.add(cat)
            db.flush()
            cat_map[row["name"]] = cat

        # Products
        prod_map: dict[str, models.Product] = {}
        for _, row in frames["products"].iterrows():
            prod = models.Product(
                sku=row["sku"], name=row["name"], price=float(row["price"]),
                category_id=cat_map[row["category"]].id,
            )
            db.add(prod)
            db.flush()
            prod_map[row["sku"]] = prod

        # Marketing channels
        for ch in ["email", "sms", "push", "meta_ads", "google_ads"]:
            db.add(MarketingChannel(name=ch, cost_per_contact=0.05, avg_conversion_rate=0.03))

        # Customers
        cust_map: dict[str, models.Customer] = {}
        for _, row in frames["customers"].iterrows():
            cust = models.Customer(
                external_id=row["customer_id"],
                email_enc=encrypt(row["email"]),
                name_enc=encrypt(row["name"]),
                age=int(row["age"]) if not pd.isna(row["age"]) else None,
                gender=row["gender"], location=row["location"], country=row["country"],
                favorite_category=row["favorite_category"],
                marketing_channel=row["marketing_channel"],
                payment_method=row["payment_method"], device_type=row["device_type"],
                email_opens=int(row["email_opens"]), email_clicks=int(row["email_clicks"]),
                website_visits=int(row["website_visits"]),
                session_duration=float(row["session_duration"]),
                cart_abandonment=int(row["cart_abandonment"]),
                coupon_usage=int(row["coupon_usage"]),
            )
            db.add(cust)
            db.flush()
            cust_map[row["customer_id"]] = cust

        # Orders
        for _, row in frames["orders"].iterrows():
            cust = cust_map.get(row["customer_id"])
            if cust is None:
                continue
            prod = prod_map.get(row["sku"])
            db.add(models.Order(
                customer_id=cust.id,
                product_id=prod.id if prod else None,
                order_date=datetime.strptime(row["order_date"], "%Y-%m-%d"),
                quantity=int(row["quantity"]), amount=float(row["amount"]),
                channel=row["channel"],
            ))

        # Campaigns + results
        camp_id_map: dict[int, models.Campaign] = {}
        for _, row in frames["campaigns"].iterrows():
            camp = models.Campaign(
                name=row["name"], channel=row["channel"], segment=row["segment"],
                product_focus=row["product_focus"], status=row["status"],
                budget=float(row["budget"]),
                start_date=datetime.strptime(row["start_date"], "%Y-%m-%d"),
                end_date=datetime.strptime(row["end_date"], "%Y-%m-%d"),
            )
            db.add(camp)
            db.flush()
            camp_id_map[int(row["campaign_id"])] = camp

        for _, row in frames["campaign_results"].iterrows():
            camp = camp_id_map.get(int(row["campaign_id"]))
            if camp is None:
                continue
            contacts = int(row["contacts"]) or 1
            conv = int(row["conversions"])
            cost = float(row["cost"])
            sales_after = float(row["sales_after"])
            sales_before = float(row["sales_before"])
            incremental = sales_after - sales_before
            db.add(models.CampaignResult(
                campaign_id=camp.id,
                sales_before=sales_before, sales_after=sales_after,
                revenue_uplift=incremental,
                conversion_rate=conv / contacts,
                click_through_rate=int(row["clicks"]) / contacts,
                open_rate=int(row["opens"]) / contacts,
                cac=cost / max(conv, 1),
                roas=sales_after / cost if cost else 0.0,
                incremental_revenue=incremental,
                incremental_profit=incremental * 0.4 - cost,
                roi=(incremental * 0.4 - cost) / cost if cost else 0.0,
            ))

        db.commit()
        log.info("seed_complete", customers=len(frames["customers"]),
                 orders=len(frames["orders"]))
    finally:
        db.close()
