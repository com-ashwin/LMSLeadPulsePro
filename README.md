# LMSLeadPulsePro (LeadPulse)

Standalone, modular AI-Powered Lead Generation, Opportunity Intelligence & Sales Automation Platform.

## Documentation & Feature Guides
- **[Complete Feature-Wise System Guides](docs/guides/README.md)** — Deep dives into Auth & Multi-Project Isolation, Cloud AI Hub & Encrypted Vault, DB-Backed Background Worker & Vercel Deployment, Frontend UI, and Remaining Roadmap (Phases 2–6).
- **[Architecture & Blueprint](docs/ARCHITECTURE.md)**
- **[Open-Source Repository Evaluation](docs/REPOSITORY_EVALUATION.md)**
- **[Third-Party Notices](THIRD_PARTY_NOTICES.md)**

## Isolation & Architecture Guarantees
- Lives independently under `d:\Work\LeadPulse` with its own `backend/.venv`, `frontend/node_modules`, configuration, and database.
- Zero Docker or Redis required: uses an embedded/standalone DB-backed leased job queue (`SQLAlchemy 2.0` + `PostgreSQL` or local `SQLite`).
- Online-first AI integration layer supporting **Google Gemini**, **Groq**, **OpenRouter**, **OpenAI**, **Anthropic**, and custom OpenAI-compatible cloud APIs (plus optional local **Ollama**).
- Ready for **Vercel Services** (`vercel.json`) when backed by a cloud PostgreSQL database (`DATABASE_URL`).

## Quick Start (Local Development)

### 1. Backend
```powershell
cd d:\Work\LeadPulse\backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --host 127.0.0.1 --port 8100 --reload
```

### 2. Frontend
```powershell
cd d:\Work\LeadPulse\frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`.
