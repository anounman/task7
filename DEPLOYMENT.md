# Deployment guide (free tiers)

Everything except the Gemini API runs free. This guide covers three paths:
local Docker, free cloud, and a quick mock-only demo.

---

## 0. Prerequisites

- A **Gemini API key** (free tier from Google AI Studio). Optional — the app
  works without it using deterministic fallbacks, but the natural-language
  insights are richer with it.

---

## 1. Local (Docker Compose)

```bash
cp .env.example .env       # set GEMINI_API_KEY
docker compose up --build
```

- Frontend: http://localhost:3000
- Backend:  http://localhost:8000/docs

Data (SQLite + seed) persists in the `backend_data` Docker volume.

---

## 2. Free cloud deployment

A clean split: **frontend on Vercel**, **backend on Render or Hugging Face
Spaces**, optional **free Postgres on Neon/Supabase**.

### 2a. Backend → Render (free web service)

1. Push this repo to GitHub.
2. Render → New → **Web Service** → connect the repo.
3. Environment: **Docker**, Dockerfile path `Dockerfile.backend`.
4. Add environment variables:
   - `GEMINI_API_KEY` = your key
   - `SECRET_KEY` = a long random string
   - `CORS_ORIGINS` = your Vercel URL (e.g. `https://your-app.vercel.app`)
   - `DATABASE_URL` = (optional) your Neon/Supabase Postgres URL; omit for SQLite
5. Render injects `PORT`; the image already binds to it.

> Free instances sleep when idle and use an ephemeral disk. For persistence
> across restarts, set `DATABASE_URL` to a free Postgres (below).

### 2b. Backend → Hugging Face Spaces (Docker SDK) — alternative

1. Create a **Docker** Space.
2. Add a `Dockerfile` that builds from `Dockerfile.backend`, or push the repo
   and point the Space at it.
3. Set `GEMINI_API_KEY`, `SECRET_KEY`, `CORS_ORIGINS` as Space secrets.
4. Spaces expose port `7860` — set `PORT=7860` (the CMD honors `$PORT`).

### 2c. Free Postgres → Neon or Supabase (optional)

1. Create a free project, copy the connection string.
2. Convert to SQLAlchemy form:
   `postgresql+psycopg2://USER:PASSWORD@HOST/DBNAME`
3. Set it as `DATABASE_URL` on the backend. Tables auto-create and seed on boot.

### 2d. Frontend → Vercel

1. Vercel → New Project → import the repo, set **Root Directory** to `frontend`.
2. Add an environment variable:
   - `NEXT_PUBLIC_API_URL` = `https://<your-backend-host>/api/run`
3. Deploy. Vercel auto-detects Next.js.

> `NEXT_PUBLIC_API_URL` is inlined at build time — set it before/at build, and
> redeploy if you change the backend URL.

---

## 3. Mock-only demo (zero backend)

For a presentation with no backend running:

```bash
cd frontend
NEXT_PUBLIC_USE_MOCK=1 npm run dev
```

Use the **"Dev samples"** menu in the composer to play the
"Customer intelligence run" and "Campaign uplift" scenarios — every panel
populates from bundled mock events.

---

## 4. Security checklist for production

- [ ] Set a strong `SECRET_KEY` and a generated `ENCRYPTION_KEY` (Fernet key).
- [ ] Set `RUN_API_KEY` to gate `POST /api/run` if the UI is public.
- [ ] Restrict `CORS_ORIGINS` to your real frontend origin.
- [ ] Rotate the default demo user passwords (see README) or disable them.
- [ ] Put the backend behind HTTPS (Render/Spaces/Vercel provide this).
- [ ] Review rate limits (`DEFAULT_RATE_LIMIT`) for your traffic.

---

## 5. Troubleshooting

| Symptom | Fix |
|---------|-----|
| UI shows "Mock fallback active" | `NEXT_PUBLIC_API_URL` is wrong/unreachable. Point it at `/api/run`. |
| CORS error in browser console | Add the frontend origin to `CORS_ORIGINS`. |
| `/reports/*` returns 500 | Install `reportlab` / `python-pptx` (in requirements.txt). |
| Prophet/XGBoost not installed | Fine — the app falls back automatically. |
| Backend slow on first request | First run trains ML models + seeds data; subsequent runs are fast. |
