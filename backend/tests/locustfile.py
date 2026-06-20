"""Load test for the platform. Run against a live backend:

    locust -f tests/locustfile.py --host http://localhost:8000

Then open http://localhost:8089 to drive load.
"""
from locust import HttpUser, between, task


class MarketingAnalyst(HttpUser):
    wait_time = between(1, 4)
    token: str | None = None

    def on_start(self):
        resp = self.client.post("/auth/login", json={
            "email": "analyst@theiss.example", "password": "analyst123"})
        if resp.status_code == 200:
            self.token = resp.json().get("access_token")

    @property
    def _headers(self):
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    @task(3)
    def dashboard(self):
        self.client.get("/dashboard", headers=self._headers, name="/dashboard")

    @task(2)
    def analytics(self):
        self.client.get("/analytics", headers=self._headers, name="/analytics")

    @task(2)
    def segments(self):
        self.client.get("/segments", headers=self._headers, name="/segments")

    @task(1)
    def predictions(self):
        self.client.get("/predictions?limit=20", headers=self._headers, name="/predictions")

    @task(1)
    def search(self):
        self.client.get("/search?q=Germany", headers=self._headers, name="/search")


class AgentRunner(HttpUser):
    wait_time = between(5, 15)

    @task
    def run_agent(self):
        self.client.post("/api/run", data={
            "message": "Analyze customers and recommend a campaign",
            "task_id": "marketing_intelligence",
        }, name="/api/run")
