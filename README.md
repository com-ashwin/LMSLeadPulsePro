# LeadPulse — AI-Powered Lead Generation, Opportunity Intelligence & Sales Automation Platform

Standalone, modular B2B Lead Generation and Opportunity Intelligence SaaS platform.

## Isolation & Architecture Guarantees
- Lives independently under `d:\Work\LeadPulse` with its own `backend/.venv`, `frontend/node_modules`, configuration, and database.
- Zero Docker or Redis required: uses an embedded/standalone DB-backed leased job queue (`SQLAlchemy 2.0` + `PostgreSQL 17` or local `SQLite`).
- Online-first AI integration layer supporting **Google Gemini**, **Groq**, **OpenRouter**, **OpenAI**, **Anthropic**, and custom OpenAI-compatible cloud APIs (plus optional local **Ollama**).

## Quick Start (Development)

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

Open `http://localhost:5173`.
