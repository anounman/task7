"""Unit tests for ML components: cleaning, profiling, segmentation, uplift."""
import numpy as np
import pandas as pd

from app.ml import cleaning, profiling, recommend, segmentation, uplift
from app.ml.dataset import build_feature_frame


def test_data_quality_detects_issues():
    df = pd.DataFrame({
        "customer_id": ["C1", "C1", "C2", "C3"],   # duplicate C1
        "email": ["a@b.com", "bad-email", "", "c@d.com"],
        "age": [30, 30, 240, 45],                  # 240 invalid/outlier
    })
    report = cleaning.assess_quality(df)
    assert report["duplicate_count"] == 1
    assert report["invalid_email_count"] >= 1
    assert report["invalid_age_count"] >= 1
    assert 0.0 <= report["quality_score"] <= 1.0


def test_cleaning_removes_duplicates_and_fills():
    df = pd.DataFrame({
        "customer_id": ["C1", "C1", "C2"],
        "age": [30, 30, np.nan],
    })
    cleaned, actions = cleaning.clean(df)
    assert actions["duplicates_removed"] == 1
    assert cleaned["age"].isna().sum() == 0


def test_rfm_scores_in_range(db):
    frame = build_feature_frame(db)
    assert not frame.empty
    rfm = profiling.compute_rfm(frame)
    assert rfm["r_score"].between(1, 5).all()
    assert rfm["f_score"].between(1, 5).all()
    assert rfm["rfm_score"].between(3, 15).all()


def test_clv_and_health_non_negative(db):
    frame = build_feature_frame(db)
    clv = profiling.compute_clv(frame)
    health = profiling.compute_health_score(frame)
    assert (clv >= 0).all()
    assert health.between(0, 100).all()


def test_uplift_metrics_math():
    m = uplift.evaluate_metrics(
        sales_before=10000, sales_after=12000, contacts=5000,
        conversions=250, cost=1000, clicks=400, opens=1500, margin=0.4,
    )
    assert m["revenue_uplift"] == 2000
    assert m["uplift_pct"] == 20.0
    assert m["conversion_rate"] == 0.05
    assert m["roas"] == 12.0
    # incremental_profit = 2000*0.4 - 1000 = -200 ; roi = -0.2
    assert m["incremental_profit"] == -200
    assert round(m["roi"], 2) == -0.2
    assert isinstance(m["significant"], bool)


def test_uplift_significance_with_windows():
    before = [100, 110, 90, 105, 95]
    after = [200, 210, 190, 205, 195]
    m = uplift.evaluate_metrics(
        sales_before=sum(before), sales_after=sum(after),
        contacts=1000, conversions=50, cost=500,
        before_daily=before, after_daily=after,
    )
    assert m["p_value"] is not None
    assert m["significant"] is True


def test_segmentation_produces_named_segments(db):
    result = segmentation.segment_customers(db, persist=False)
    assert result["segments"]
    assert result["distribution"]
    total = sum(result["distribution"].values())
    assert total > 0
    for seg in result["segments"]:
        assert 0.0 <= seg["confidence"] <= 1.0


def test_campaign_recommendation_requires_human_review(db):
    rec = recommend.recommend_campaign(db, product="Skincare", use_llm=False)
    assert rec["requires_human_review"] is True
    assert rec["best_weekday"]
    assert 0 <= rec["best_hour"] <= 23
    assert rec["expected_revenue"] >= 0
    assert 0.0 <= rec["confidence"] <= 1.0
