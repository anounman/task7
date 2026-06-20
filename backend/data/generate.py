"""Synthetic dataset generator for Dr. Theiss Naturwaren GmbH.

Produces realistic, deterministic customer / product / order / campaign data
across health, cosmetics, and wellness lines. Writes CSVs into this folder and
exposes ``generate_dataframes()`` for direct DB seeding.

Run:  python -m data.generate
"""
from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent
SEED = 42
REFERENCE_DATE = datetime(2026, 6, 1)

# --- Catalog modelled on Dr. Theiss product lines ---
CATALOG: dict[str, list[tuple[str, float]]] = {
    "Skincare": [
        ("Medipharma Hyaluron Day Cream", 19.95),
        ("Medipharma Hyaluron Eye Care", 16.50),
        ("Medipharma Olive Body Lotion", 9.95),
        ("Hyaluron Serum Concentrate", 24.95),
    ],
    "Oral Care": [
        ("Lacalut Aktiv Toothpaste", 4.49),
        ("Lacalut White Toothpaste", 4.99),
        ("Lacalut Mouthwash", 5.49),
    ],
    "Supplements": [
        ("Doppelherz Magnesium 400", 7.95),
        ("Doppelherz Omega-3", 12.95),
        ("Doppelherz Vitamin D3", 6.49),
        ("Doppelherz Immune Complex", 9.95),
    ],
    "Cold & Cough": [
        ("Olbas Inhaler", 5.95),
        ("Olbas Cough Pastilles", 3.49),
        ("Soledum Capsules", 8.95),
    ],
    "Herbal Wellness": [
        ("Valerian Night Tablets", 8.49),
        ("Herbal Calm Tea", 4.95),
        ("Ginkgo Memory Support", 11.95),
    ],
}

CATEGORY_GROUP = {
    "Skincare": "Cosmetics",
    "Oral Care": "Health",
    "Supplements": "Wellness",
    "Cold & Cough": "Health",
    "Herbal Wellness": "Wellness",
}

CITIES = [
    ("Homburg", "Germany"), ("Berlin", "Germany"), ("Munich", "Germany"),
    ("Hamburg", "Germany"), ("Cologne", "Germany"), ("Vienna", "Austria"),
    ("Zurich", "Switzerland"), ("Frankfurt", "Germany"), ("Stuttgart", "Germany"),
]
CHANNELS = ["email", "sms", "push", "meta_ads", "google_ads", "organic"]
PAYMENTS = ["credit_card", "paypal", "invoice", "sepa"]
DEVICES = ["mobile", "desktop", "tablet"]
GENDERS = ["female", "male", "other"]


def _rng() -> np.random.Generator:
    return np.random.default_rng(SEED)


def generate_dataframes(n_customers: int = 600) -> dict[str, pd.DataFrame]:
    rng = _rng()

    # --- Categories & products ---
    cat_rows, prod_rows = [], []
    sku = 1000
    for cat_name, items in CATALOG.items():
        cat_rows.append({"name": cat_name, "group": CATEGORY_GROUP[cat_name]})
        for pname, price in items:
            prod_rows.append(
                {"sku": f"SKU-{sku}", "name": pname, "category": cat_name, "price": price}
            )
            sku += 1
    categories = pd.DataFrame(cat_rows)
    products = pd.DataFrame(prod_rows)

    # --- Customers ---
    cust_rows = []
    # Behavioral archetypes drive realistic RFM spread.
    archetypes = rng.choice(
        ["vip", "loyal", "occasional", "new", "dormant"],
        size=n_customers,
        p=[0.08, 0.27, 0.35, 0.15, 0.15],
    )
    for i in range(n_customers):
        arche = archetypes[i]
        gender = rng.choice(GENDERS, p=[0.62, 0.34, 0.04])
        city, country = CITIES[rng.integers(0, len(CITIES))]
        fav = rng.choice(list(CATALOG.keys()))
        cust_rows.append({
            "customer_id": f"CUST-{10000 + i}",
            "name": f"Customer {10000 + i}",
            "email": f"customer{10000 + i}@example.com",
            "age": int(np.clip(rng.normal(44, 14), 18, 85)),
            "gender": gender,
            "location": city,
            "country": country,
            "favorite_category": fav,
            "marketing_channel": rng.choice(CHANNELS),
            "payment_method": rng.choice(PAYMENTS),
            "device_type": rng.choice(DEVICES, p=[0.6, 0.3, 0.1]),
            "email_opens": int(rng.integers(0, 80)),
            "email_clicks": int(rng.integers(0, 30)),
            "website_visits": int(rng.integers(0, 200)),
            "session_duration": round(float(rng.uniform(20, 600)), 1),
            "cart_abandonment": int(rng.integers(0, 8)),
            "coupon_usage": int(rng.integers(0, 12)),
            "_archetype": arche,
        })
    customers = pd.DataFrame(cust_rows)

    # --- Orders ---
    order_rows = []
    arche_params = {
        # (orders_lambda, recency_days_max, cycle_days_mean)
        "vip": (32, 20, 28),
        "loyal": (16, 45, 42),
        "occasional": (6, 150, 90),
        "new": (2, 35, 60),
        "dormant": (4, 400, 75),
    }
    for _, c in customers.iterrows():
        n_orders_l, recency_max, cycle_mean = arche_params[c["_archetype"]]
        n_orders = max(1, int(rng.poisson(n_orders_l)))
        last_days_ago = int(rng.integers(1, recency_max + 1))
        last_date = REFERENCE_DATE - timedelta(days=last_days_ago)
        # Walk backwards in time by purchase cycle.
        date = last_date
        # Bias products toward favorite category.
        fav_products = products[products["category"] == c["favorite_category"]]
        for _o in range(n_orders):
            if rng.random() < 0.65 and not fav_products.empty:
                prod = fav_products.iloc[rng.integers(0, len(fav_products))]
            else:
                prod = products.iloc[rng.integers(0, len(products))]
            qty = int(rng.integers(1, 4))
            # Seasonal lift for Cold & Cough in winter months.
            seasonal = 1.3 if (prod["category"] == "Cold & Cough" and date.month in (11, 12, 1, 2)) else 1.0
            amount = round(float(prod["price"]) * qty * seasonal, 2)
            order_rows.append({
                "customer_id": c["customer_id"],
                "sku": prod["sku"],
                "product": prod["name"],
                "category": prod["category"],
                "order_date": date.strftime("%Y-%m-%d"),
                "quantity": qty,
                "amount": amount,
                "channel": c["marketing_channel"],
            })
            gap = max(5, int(rng.normal(cycle_mean, cycle_mean * 0.35)))
            date = date - timedelta(days=gap)
            if date < REFERENCE_DATE - timedelta(days=730):
                break
    orders = pd.DataFrame(order_rows)

    # --- Campaigns + results (historical, for uplift demos) ---
    camp_rows, result_rows = [], []
    seg_pool = ["VIP Customers", "At Risk", "Beauty Buyers", "Health Product Enthusiasts"]
    for k in range(6):
        channel = rng.choice(["email", "sms", "meta_ads", "google_ads"])
        start = REFERENCE_DATE - timedelta(days=int(rng.integers(40, 400)))
        sales_before = round(float(rng.uniform(8000, 20000)), 2)
        uplift_pct = float(rng.uniform(-0.03, 0.28))
        sales_after = round(sales_before * (1 + uplift_pct), 2)
        contacts = int(rng.integers(2000, 15000))
        conversions = int(contacts * rng.uniform(0.01, 0.07))
        cost = round(float(rng.uniform(800, 5000)), 2)
        camp_rows.append({
            "campaign_id": k + 1,
            "name": f"Campaign {k + 1} - {seg_pool[k % len(seg_pool)]}",
            "channel": channel,
            "segment": seg_pool[k % len(seg_pool)],
            "product_focus": rng.choice(list(CATALOG.keys())),
            "status": "completed",
            "budget": cost,
            "start_date": start.strftime("%Y-%m-%d"),
            "end_date": (start + timedelta(days=14)).strftime("%Y-%m-%d"),
        })
        result_rows.append({
            "campaign_id": k + 1,
            "sales_before": sales_before,
            "sales_after": sales_after,
            "contacts": contacts,
            "conversions": conversions,
            "clicks": int(contacts * rng.uniform(0.02, 0.12)),
            "opens": int(contacts * rng.uniform(0.15, 0.45)),
            "cost": cost,
        })
    campaigns = pd.DataFrame(camp_rows)
    campaign_results = pd.DataFrame(result_rows)

    customers = customers.drop(columns=["_archetype"])
    return {
        "categories": categories,
        "products": products,
        "customers": customers,
        "orders": orders,
        "campaigns": campaigns,
        "campaign_results": campaign_results,
    }


def write_csvs(out_dir: Path = DATA_DIR) -> dict[str, Path]:
    frames = generate_dataframes()
    paths = {}
    for name, df in frames.items():
        path = out_dir / f"{name}.csv"
        df.to_csv(path, index=False)
        paths[name] = path
    # A "messy" customer export for data-quality demos (dupes, missing, outliers).
    messy = frames["customers"].copy().head(40)
    messy.loc[messy.index[:5], "age"] = np.nan
    messy.loc[messy.index[5:8], "email"] = ""
    messy.loc[messy.index[10], "age"] = 240  # outlier
    messy = pd.concat([messy, messy.iloc[[0, 1]]], ignore_index=True)  # duplicates
    messy_path = out_dir / "customers_messy_sample.csv"
    messy.to_csv(messy_path, index=False)
    paths["customers_messy_sample"] = messy_path
    return paths


if __name__ == "__main__":
    written = write_csvs()
    for name, p in written.items():
        print(f"wrote {name}: {p}")
