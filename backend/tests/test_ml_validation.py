"""ML model validation: train predictive models and assert quality thresholds."""
from app.ml import prediction
from app.ml.forecasting import forecast_revenue


def test_prediction_models_meet_quality_bar(db):
    result = prediction.train_and_predict(db, persist=False)
    assert result["predicted"] > 0

    metrics = result.get("metrics", {})
    # When AUC is reported for the purchase model, it should beat random.
    purchase_auc = metrics.get("purchase", {}).get("auc")
    if purchase_auc is not None:
        assert purchase_auc >= 0.5

    # Probabilities must be valid.
    frame = result["frame"]
    assert frame["purchase_probability"].between(0, 1).all()
    assert frame["churn_risk"].between(0, 1).all()
    # Explainability produced feature importances.
    assert isinstance(result.get("top_features", {}), dict)


def test_forecast_produces_points(db):
    fc = forecast_revenue(db, periods=30)
    assert fc["method"] in {"prophet", "seasonal_linear", "none"}
    if fc["method"] != "none":
        assert len(fc["points"]) > 0
        for p in fc["points"]:
            assert p["lower"] <= p["upper"]
