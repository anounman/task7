"""API tests via FastAPI TestClient: auth, RBAC, core endpoints."""


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_login_success_and_failure(client):
    ok = client.post("/auth/login",
                     json={"email": "analyst@theiss.example", "password": "analyst123"})
    assert ok.status_code == 200
    assert "access_token" in ok.json()

    bad = client.post("/auth/login",
                      json={"email": "analyst@theiss.example", "password": "wrong"})
    assert bad.status_code == 401


def test_protected_requires_auth(client):
    assert client.get("/customers").status_code == 401


def test_dashboard_and_analytics(client, analyst_headers):
    d = client.get("/dashboard", headers=analyst_headers)
    assert d.status_code == 200
    assert "kpis" in d.json()

    a = client.get("/analytics", headers=analyst_headers)
    assert a.status_code == 200
    assert a.json()["kpis"]["customers"] > 0


def test_segments_and_predictions(client, analyst_headers):
    s = client.get("/segments", headers=analyst_headers)
    assert s.status_code == 200

    p = client.post("/predictions/run", headers=analyst_headers)
    assert p.status_code == 200

    lst = client.get("/predictions?limit=5", headers=analyst_headers)
    assert lst.status_code == 200
    assert isinstance(lst.json(), list)


def test_campaign_recommend_rbac(client, analyst_headers, manager_headers):
    # Analyst lacks Marketing Manager role.
    forbidden = client.post("/campaign/recommend", json={"product": "Skincare"},
                            headers=analyst_headers)
    assert forbidden.status_code == 403

    ok = client.post("/campaign/recommend", json={"product": "Skincare"},
                     headers=manager_headers)
    assert ok.status_code == 200
    body = ok.json()
    assert body["requires_human_review"] is True
    assert body["best_weekday"]


def test_campaign_analyze(client, analyst_headers):
    r = client.post("/campaign/analyze",
                    json={"sales_before": 10000, "sales_after": 12000,
                          "contacts": 5000, "conversions": 250, "cost": 1000},
                    headers=analyst_headers)
    assert r.status_code == 200
    assert r.json()["revenue_uplift"] == 2000


def test_search_and_similarity(client, analyst_headers):
    r = client.get("/search?q=Germany", headers=analyst_headers)
    assert r.status_code == 200

    cust = client.get("/customers?limit=1", headers=analyst_headers).json()[0]
    sim = client.get(f"/search/similar/{cust['id']}", headers=analyst_headers)
    assert sim.status_code == 200
    assert "similar" in sim.json()


def test_customer_detail(client, analyst_headers):
    cust = client.get("/customers?limit=1", headers=analyst_headers).json()[0]
    detail = client.get(f"/customers/{cust['id']}", headers=analyst_headers)
    assert detail.status_code == 200
    body = detail.json()
    assert "purchase_history" in body
    assert "ai_summary" in body


def test_run_endpoint_streams_done(client):
    r = client.post("/api/run", data={"message": "analyze customers",
                                       "task_id": "marketing_intelligence"})
    assert r.status_code == 200
    text = r.text
    assert '"type": "done"' in text or '"type":"done"' in text
    assert "artifact" in text
