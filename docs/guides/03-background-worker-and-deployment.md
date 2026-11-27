# Feature Guide 03: DB-Backed Background Worker, Database & Deployment

**Status:** Built & Verified (Phase 1)  
**Primary Source Files:**
- `backend/app/worker.py`
- `backend/app/core/config.py`
- `backend/app/core/database.py`
- `backend/app/models/platform.py` (`BackgroundJob`)
- `backend/app/api/v1/jobs.py`
- `backend/alembic/versions/0001_phase1_initial.py`
- `vercel.json`
- `backend/main.py`

---

## 1. Native DB-Backed Job Queue (No Redis / No Docker)

Traditional Python stacks often require Redis + Celery, which adds infrastructure friction on Windows and small deployments. LeadPulse implements a durable **relational DB-backed job queue** inside `app/worker.py`:

### How Job Claiming & Leasing Work
1. **Enqueue (`enqueue_job`)**: Inserts a row into `background_jobs` with `status="queued"`, `progress_pct=0`, `attempts=0`, `max_attempts=3`.
2. **Claim (`claim_next_job`)**:
   - Queries for jobs where `status == "queued"` and `run_after <= now`, **OR** `status == "running"` with an expired `lease_until < now` (crash recovery!).
   - On **PostgreSQL**, uses `SELECT ... FOR UPDATE SKIP LOCKED` so multiple concurrent worker instances never claim the same job.
   - Sets `status="running"`, `locked_by=<worker_id>`, `lease_until=now + 300s`, increments `attempts`.
3. **Execute & Retry (`process_one_job`)**:
   - Looks up the async handler in `job_registry` (currently `system.ping`; Phases 2–5 register crawling, discovery, enrichment, opportunity, and campaign handlers).
   - On success: marks `status="succeeded"`, `progress_pct=100`, stores `result_json`.
   - On failure: retries with exponential backoff (`min(300, 10 * 2^(attempts - 1))` seconds) until `attempts == max_attempts`, then marks `status="failed"` with `error_message`.

### Dual Execution Modes
- **Local / Persistent Server Mode (`ENABLE_EMBEDDED_WORKER=true`):**
  - FastAPI's `lifespan` starts `run_worker_loop()` automatically inside `uvicorn`, or you can run a dedicated worker process via `uv run python -m app.worker`.
- **Serverless Mode (`VERCEL=1` or `ENABLE_EMBEDDED_WORKER=false`):**
  - Infinite polling loops are disabled automatically on Vercel so serverless functions exit cleanly.
  - Diagnostic jobs like `POST /api/v1/projects/{id}/jobs/ping` execute inline and persist `succeeded` status immediately.

---

## 2. Database Portability (SQLite Dev ↔ PostgreSQL 17 Production)

- **Zero-Config Development Default:** `sqlite:///./data/leadpulse.db` inside `d:\Work\LeadPulse\backend\data\` with SQLite `PRAGMA foreign_keys=ON` and `WAL` mode enabled automatically.
- **PostgreSQL Production Mode:** Set `DATABASE_URL` in `.env` or Vercel environment variables.
  - `Settings._normalize_postgres_url` automatically rewrites `postgres://...` and `postgresql://...` URLs (common in Supabase/Neon/Vercel) to `postgresql+psycopg://...` so SQLAlchemy 2.0 uses the installed `psycopg` v3 driver cleanly.
- **Schema Migrations:** Managed via Alembic (`backend/alembic/versions/0001_phase1_initial.py`), with `Base.metadata.create_all(bind=engine)` ensuring zero-friction startup on fresh DBs.

---

## 3. Vercel Multi-Service Deployment (`vercel.json`)

LeadPulse uses **Vercel Services** to host both apps from one repository under a single domain:

```json
{
  "services": {
    "frontend": { "root": "frontend/", "framework": "vite" },
    "backend": { "root": "backend/", "framework": "fastapi", "entrypoint": "main:app" }
  },
  "rewrites": [
    { "source": "/api/(.*)", "destination": { "service": "backend" } },
    { "source": "/(.*)", "destination": { "service": "frontend" } }
  ]
}
```

### Vercel Serverless Caveats
1. **Must Attach Cloud PostgreSQL (`DATABASE_URL`):** Vercel's local filesystem is ephemeral (`/tmp/leadpulse.db` is used only as a fallback if unconfigured and wipes on cold starts). Use **Supabase**, **Neon**, or **Vercel Postgres**.
2. **Long-Running Jobs in Phases 2–5:** Vercel Hobby functions have strict request timeouts (10–60s) and cannot sustain background polling workers. Long crawls, bulk discovery, and email sending in later phases should either run bounded per-request or host the backend + worker on a persistent container service (Render, Railway, Fly.io) while keeping the frontend on Vercel.
