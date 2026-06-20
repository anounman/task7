# Customer Intelligence & Marketing Optimization Agent

An AI-powered Customer Data Platform (CDP) & marketing-intelligence suite for
**Dr. Theiss Naturwaren GmbH** (Homburg, Germany). It ingests customer data,
profiles and segments customers, predicts behavior, recommends campaigns with
the optimal time to launch, and measures real business uplift — surfacing every
step through a streaming, task-agnostic **agent-console UI**.

The platform **recommends actions but never autonomously spends advertising
budget** — every campaign recommendation is flagged for human approval.

- **LLM:** Google **Gemini** only, via **LangChain** (the single paid API).
- **Orchestration:** **LangGraph** multi-agent workflow with shared state,
  retries, confidence propagation, and a human-approval checkpoint.
- **Everything else is free:** local scikit-learn / XGBoost / LightGBM /
  Prophet ML, SQLite (or free Postgres), and free hosting targets.

---

## Architecture

```
frontend/   Next.js agent-console shell (reusable-web-ui) — chat + trace +
            artifact + evaluation + human-review panels. Talks to ONE endpoint:
            POST /api/run  (multipart in, NDJSON event stream out).

backend/    FastAPI app (Clean Architecture: routers -> services ->
            repositories -> SQLAlchemy). Runs a LangGraph multi-agent graph and
            streams trace/artifact/evaluation/human_review events.
```

### Multi-agent workflow (LangGraph)

```
Planner -> Data Ingestion & Cleaning -> Customer Profiling -> Behavior Analysis
        -> Segmentation -> Prediction & Forecasting -> Campaign Recommendation
        -> Human Approval Checkpoint -> Campaign Evaluation (Uplift)
        -> AI Marketing Advisor (Insights) -> Analytics & Dashboard
```

Each node emits a safe trace event and contributes results + a confidence score
to the shared state. Nodes are intent-gated (the planner reads the user's
message) and retry on transient failure.

### Artifacts rendered in the console

`data_quality`, `segments`, `predictions`, `forecast`,
`campaign_recommendation`, `uplift_report`, `dashboard`, and `insights` — all
rendered with interactive charts (recharts) inside the artifact panel. Unknown
types fall back safely to JSON.

---

## Quick start (Docker, recommended)

```bash
cp .env.example .env          # add your GEMINI_API_KEY (optional for demo)
docker compose up --build
```

- UI:       http://localhost:3000
- API docs: http://localhost:8000/docs
- Health:   http://localhost:8000/health

The database is seeded automatically with a synthetic Dr. Theiss dataset
(600 customers, ~5k orders, products, campaigns) on first boot.

> Without a `GEMINI_API_KEY`, the platform still works end-to-end — Gemini
> narration falls back to deterministic templates while all ML runs locally.

## Quick start (local dev, no Docker)

Backend:

```bash
cd backend
python -m venv .venv && .venv/Scripts/activate      # Windows
# source .venv/bin/activate                          # macOS/Linux
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Frontend (separate terminal):

```bash
cd frontend
npm install
echo "NEXT_PUBLIC_API_URL=http://localhost:8000/api/run" > .env.local
npm run dev
```

Open http://localhost:3000 and try:
> *"Analyze our customers and recommend the best skincare campaign and measure recent uplift."*

Offline demo (no backend): `NEXT_PUBLIC_USE_MOCK=1 npm run dev`, then use the
"Dev samples" menu in the composer toolbar.

---

## Demo accounts (RBAC)

| Email | Password | Role |
|-------|----------|------|
| admin@theiss.example | admin123 | Admin |
| manager@theiss.example | manager123 | Marketing Manager |
| analyst@theiss.example | analyst123 | Analyst |
| exec@theiss.example | exec123 | Executive |
| viewer@theiss.example | viewer123 | Read-only |

> The console UI calls `POST /api/run` (open by default; set `RUN_API_KEY` to
> gate it). The full REST API enforces JWT + role-based access control.

## REST API (selected)

| Method | Path | Role |
|--------|------|------|
| POST | `/api/run` | streaming agent workflow (UI) |
| POST | `/auth/login` | — |
| POST | `/customers/import` | Marketing Manager+ |
| GET | `/customers`, `/customers/{id}` | any |
| GET | `/segments`, `/predictions`, `/analytics`, `/dashboard`, `/insights` | any |
| POST | `/campaign/recommend` | Marketing Manager+ |
| POST | `/campaign/analyze` | Analyst+ |
| GET | `/search`, `/search/similar/{id}` | any |
| GET | `/reports/executive.pdf`, `/reports/customers.csv`, `/reports/segmentation.xlsx`, `/reports/summary.pptx` | any / Analyst+ |

Full interactive docs at `/docs`.

---

## Tech stack

- **Frontend:** Next.js 14, React 18, TypeScript, TailwindCSS, Framer Motion, recharts
- **Backend:** FastAPI, SQLAlchemy, Pydantic, structlog, slowapi
- **AI/ML:** LangGraph, LangChain, Gemini (`langchain-google-genai`),
  scikit-learn, XGBoost, LightGBM, Prophet, SHAP, mlxtend, pandas, numpy, scipy
- **Auth/Security:** JWT (python-jose), bcrypt, Fernet PII encryption, RBAC,
  rate limiting, audit logging
- **Reports:** reportlab (PDF), openpyxl (Excel), python-pptx (PowerPoint)
- **Infra:** Docker, docker-compose; SQLite or free Postgres

See [`DEPLOYMENT.md`](DEPLOYMENT.md) for free hosting (Vercel + Render / HF Spaces).

## Tests

```bash
cd backend
pip install -r requirements.txt
pytest                      # unit + integration + API + ML validation
locust -f tests/locustfile.py   # optional load test
```

## Notes on "free" + graceful degradation

Heavy ML libraries (XGBoost, LightGBM, Prophet, SHAP, mlxtend) and report
libraries are **optional at runtime** — the code falls back to scikit-learn /
deterministic methods if they are not installed, so a minimal install still
runs the full workflow. This keeps free-tier deployments lightweight.
