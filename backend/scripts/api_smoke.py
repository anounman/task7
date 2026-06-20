"""Smoke test the REST API via FastAPI TestClient."""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def main():
    r = client.get("/health")
    print("health:", r.status_code, r.json())

    r = client.post("/auth/login", json={"email": "analyst@theiss.example",
                                         "password": "analyst123"})
    print("login:", r.status_code)
    token = r.json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}

    for path in ["/analytics", "/dashboard", "/segments", "/predictions?limit=3",
                 "/insights", "/search?q=Germany", "/customers?limit=2"]:
        rr = client.get(path, headers=h)
        print(f"GET {path}: {rr.status_code}")

    rr = client.get("/customers?limit=1", headers=h)
    cid = rr.json()[0]["id"]
    print("customer detail:", client.get(f"/customers/{cid}", headers=h).status_code)

    rr = client.post("/campaign/recommend", json={"segment": None, "product": "Skincare"},
                     headers={"Authorization": f"Bearer {_mgr_token()}"})
    print("campaign/recommend:", rr.status_code, rr.json().get("best_weekday"))


def _mgr_token():
    r = client.post("/auth/login", json={"email": "manager@theiss.example",
                                         "password": "manager123"})
    return r.json()["access_token"]


if __name__ == "__main__":
    main()
