# Architecture & Implementation Blueprint
## AI-Powered Lead Generation, Opportunity Intelligence & Sales Automation Platform

**Proposed Project Name:** `LeadPulse` (standalone directory: `d:\Work\LeadPulse`)  
**Prepared:** 2026-11-27  
**Status:** Ready for Phase 1 approval before writing source code.

---

## 1. Development Environment Inspection

| Component | Detected Status | Notes & Impact on Architecture |
|---|---|---|
| **OS** | Windows | Path handling via `pathlib`, PowerShell-friendly scripts, UTF-8 BOM CSV for Excel. |
| **Python** | `3.11.0` + `pip 25.1.1` + `uv 0.11.7` | Ideal for FastAPI backend, crawlers (`httpx`, `trafilatura`, `selectolax`), DNS/MX (`dnspython`), `phonenumbers`, `openpyxl`, and AI SDKs. |
| **Node.js** | `v24.22.1` + `npm 11.6.2` | Ideal for modern React + TypeScript + Vite + Tailwind frontend. (`pnpm` is not installed, so use standard `npm`.) |
| **PostgreSQL** | **PostgreSQL 17 & 12 installed & RUNNING** on `localhost:5432` (`postgresql-x64-17`) | Ready for production relational DB! (`psql.exe` is at `C:\Program Files\PostgreSQL\17\bin\psql.exe`, not on global PATH.) |
| **SQLite** | Built into Python (`3.38.4`) | Supports zero-config automated tests and local fallback if DB credentials are not yet configured. |
| **Docker / Redis** | **Not installed** | **Critical architectural decision:** Avoid Celery/Redis and Docker-only tools (`Twenty`, `Listmonk`, `Reacher`). Use a **native DB-backed async job queue** instead. |
| **Ollama (Local LLM)** | Not currently installed | Can be added anytime (`http://localhost:11434/v1`) via our OpenAI-compatible AI adapter. |
| **Git** | `2.48.1.windows.1` | Available for standalone repo initialization inside `d:\Work\LeadPulse`. |
| **Existing Workspaces** | `d:\Work\LMS` | Completely untouched; `LeadPulse` lives in a strictly separate folder, DB, and port configuration. |

---

## 2. Recommended Technology Stack

### Backend & Agents (Python 3.11+ managed with `uv`)
- **Web Framework:** **FastAPI** + **Pydantic v2** + **Uvicorn** (strict typed contracts, automatic OpenAPI docs, async I/O).
- **ORM & Migrations:** **SQLAlchemy 2.0** + **Alembic** (supports **PostgreSQL 17** via `psycopg[binary]` as primary DB, plus SQLite for zero-setup isolated tests).
- **Background Workers:** **Built-in DB-backed Worker** (`python -m app.worker`) claiming jobs with lease timeouts + exponential backoff (`SELECT ... FOR UPDATE SKIP LOCKED` on Postgres). Zero Redis/Docker dependency.
- **Website Crawling & Extraction:** `httpx` (async, redirect/IP inspection for SSRF defense) + `beautifulsoup4` / `selectolax` + `trafilatura` + `urllib.robotparser` (polite, rate-limited, no unauthorized scraping).
- **Contact Verification:** `email-validator`, `dnspython` (MX/SPF/DMARC lookup), `phonenumbers` (E.164 normalization), plus pluggable external verifiers.
- **AI Provider Abstraction:** Unified `AIProvider` interface supporting:
  - Google Gemini (`google-genai`)
  - OpenAI / OpenRouter / Groq / Together / **Ollama** (`openai` SDK with configurable `base_url`)
  - Anthropic (`anthropic` SDK)
  - Deterministic/heuristic fallback mode when no LLM key is configured (clearly labeled).
- **Exports:** Python `csv` (UTF-8 BOM), `openpyxl` (styled multi-sheet XLSX), `reportlab` (PDF project/campaign reports), `json`.
- **Auth & Security:** JWT access/refresh tokens (`PyJWT` + `argon2-cffi`/`passlib`), RBAC (`owner`, `admin`, `member`), AES-256-GCM encryption (`cryptography`) for stored API keys & OAuth tokens.

### Frontend (Node 24 + `npm`)
- **Framework:** **React 19 + TypeScript + Vite** (ultra-fast startup on Windows, zero SSR hydration complexity against FastAPI REST API).
- **Styling & UI:** **Tailwind CSS v4** + crisp component primitives (inspired by Linear/Attio-style productivity SaaS: clean typography, tabular numbers, clear empty states, progress pipelines).
- **Data & Visualization:** `@tanstack/react-table` (lead grid), `@dnd-kit` or clean status-column Kanban board, `recharts` (analytics charts), `lucide-react` icons.

---

## 3. Relational Database Schema

Every domain entity is strictly isolated by `project_id` (foreign key to `projects.id` with `ON DELETE CASCADE`), and every project belongs to an `owner_id` / organization scope.

```mermaid
erDiagram
    USERS ||--o{ PROJECTS : "owns / accesses"
    PROJECTS ||--o{ WEBSITE_ANALYSES : "runs"
    PROJECTS ||--o{ ICPS : "defines"
    PROJECTS ||--o{ DISCOVERY_RUNS : "executes"
    PROJECTS ||--o{ LEADS : "isolates"
    PROJECTS ||--o{ CAMPAIGNS : "manages"
    PROJECTS ||--o{ SUPPRESSION_LIST : "enforces"
    PROJECTS ||--o{ INTEGRATION_CONFIGS : "encrypts"
    PROJECTS ||--o{ AUDIT_LOGS : "records"

    DISCOVERY_RUNS ||--o{ LEADS : "discovers"
    LEADS ||--o{ CONTACTS : "has"
    LEADS ||--o{ DECISION_MAKERS : "identifies"
    LEADS ||--o{ EVIDENCE_RECORDS : "cites"
    LEADS ||--o{ OPPORTUNITIES : "uncovers"
    LEADS ||--o{ LEAD_SCORES : "scores"
    LEADS ||--o{ PITCHES : "generates"
    LEADS ||--o{ LEAD_NOTES : "annotates"
    LEADS ||--o{ LEAD_TASKS : "reminds"

    CAMPAIGNS ||--o{ CAMPAIGN_STEPS : "sequences"
    CAMPAIGNS ||--o{ CAMPAIGN_ENROLLMENTS : "enrolls"
    LEADS ||--o{ CAMPAIGN_ENROLLMENTS : "enrolled_in"
    CAMPAIGN_ENROLLMENTS ||--o{ OUTREACH_MESSAGES : "produces"
    OUTREACH_MESSAGES ||--o{ OUTREACH_EVENTS : "tracks"
```

### Key Tables & Columns
1. **`users`** (`id`, `email`, `password_hash`, `full_name`, `role` [`admin`|`member`], `is_active`, `created_at`)
2. **`projects`** (`id`, `owner_id`, `name`, `status` [`active`|`archived`], `website_url`, `business_description`, `product_details`, `industry`, `niche`, `geo_targets_json`, `scoring_weights_json`, `settings_json`, `created_at`, `updated_at`)
3. **`website_analyses`** (`id`, `project_id`, `source_type` [`url`|`manual`], `target_url`, `pages_crawled_json`, `business_model`, `functionalities_json`, `products_services_json`, `target_audience`, `value_propositions_json`, `problems_solved_json`, `industries_served_json`, `keywords_json`, `customer_segments_json`, `raw_summary_markdown`, `user_edited_json`, `approved_at`, `created_at`)
4. **`icps`** (`id`, `project_id`, `analysis_id`, `version`, `is_approved`, `approved_at`, `target_industries_json`, `company_types_json`, `company_sizes_json`, `geographies_json`, `business_categories_json`, `decision_maker_roles_json`, `characteristics_json`, `pain_points_json`, `buying_signals_json`, `exclusion_criteria_json`, `created_at`)
5. **`discovery_runs`** (`id`, `project_id`, `icp_id`, `provider`, `query_params_json`, `target_count` [default 20], `found_count`, `deduped_count`, `status` [`queued`|`running`|`completed`|`failed`|`cancelled`], `error_message`, `started_at`, `finished_at`)
6. **`leads`** (`id`, `project_id`, `discovery_run_id`, `dedupe_key`, `company_name`, `website_url`, `domain`, `industry`, `category`, `location_full`, `city`, `state`, `country`, `description`, `company_size`, `source_provider`, `source_url`, `pipeline_stage` [`discovered`|`qualified`|`contact_identified`|`pitch_generated`|`contacted`|`follow_up_required`|`interested`|`meeting_scheduled`|`converted`|`lost`], `tags_json`, `assigned_to_user_id`, `created_at`, `updated_at`) — Unique constraint `(project_id, dedupe_key)`.
7. **`contacts`** (`id`, `project_id`, `lead_id`, `contact_type` [`email`|`phone`|`social`], `value`, `label` [`personal`|`role`|`switchboard`|`unknown`], `decision_maker_id`, `verification_status` [`discovered`|`syntax_checked`|`domain_checked`|`provider_verified`|`delivery_confirmed`|`unknown`], `mx_valid`, `source_url`, `provider_name`, `verified_at`, `metadata_json`)
8. **`decision_makers`** (`id`, `project_id`, `lead_id`, `full_name`, `role_title`, `profile_url`, `source_url`, `confidence`, `verified_fact` [bool])
9. **`evidence_records`** (`id`, `project_id`, `lead_id`, `entity_type` [`lead`|`contact`|`opportunity`|`decision_maker`], `entity_id`, `fact_type`, `fact_classification` [`observed_fact`|`hypothesis`|`unknown`], `source_url`, `snippet`, `observed_at`)
10. **`opportunities`** (`id`, `project_id`, `lead_id`, `title`, `category`, `evidence_summary`, `source_url`, `explanation`, `confidence` [`high`|`medium`|`low`], `classification` [`observed_fact`|`hypothesis`], `how_product_helps`, `suggested_approach`, `pitching_angle`, `created_at`)
11. **`lead_scores`** (`id`, `project_id`, `lead_id`, `overall_score` [0–100], `priority` [`high`|`medium`|`low`|`disqualified`], `criteria_breakdown_json`, `weights_snapshot_json`, `explanation`, `primary_opportunity`, `scored_at`)
12. **`pitches`** (`id`, `project_id`, `lead_id`, `tone`, `channel_format`, `subject`, `body`, `sections_json`, `evidence_citations_json`, `fabrication_check_passed`, `status` [`draft`|`approved`|`archived`], `version`, `approved_at`, `created_at`, `updated_at`)
13. **`email_accounts`** (`id`, `project_id`, `user_id`, `provider` [`gmail_oauth`|`outlook_oauth`|`smtp`], `email_address`, `display_name`, `postal_address`, `encrypted_credentials`, `daily_limit`, `sent_today`, `status`, `last_synced_at`)
14. **`campaigns`** (`id`, `project_id`, `name`, `email_account_id`, `status` [`draft`|`pending_approval`|`scheduled`|`running`|`paused`|`completed`|`failed`], `approval_hash`, `approved_by_user_id`, `approved_at`, `scheduled_for`, `daily_send_limit`, `min_delay_seconds`, `created_at`)
15. **`campaign_steps`**, **`campaign_enrollments`**, **`outreach_messages`** (content hash, `approval_bound_hash`, `status`, `provider_message_id`, `sent_at`), **`outreach_events`** (`sent`, `delivered`, `bounced`, `replied`, `unsubscribed`)
16. **`suppression_list`** (`id`, `project_id` [nullable for global opt-out], `kind` [`email`|`domain`], `value`, `reason`, `source`, `created_at`)
17. **`lead_notes`**, **`lead_tasks`** (follow-up reminders), **`background_jobs`** (job type, payload, status, lease_until, attempts, progress_pct, progress_msg), **`integration_configs`** (AES-256-GCM encrypted provider keys per project), **`audit_logs`** (actor, project_id, action, target, metadata, ip, created_at).

---

## 4. API Contracts (`/api/v1`)

All endpoints return structured JSON with standard error envelopes (`{ "error": { "code", "message", "details" } }`) and enforce project-level ownership/RBAC checks.

- **Auth:** `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `GET /auth/me`
- **Projects:** `GET /projects`, `POST /projects`, `GET /projects/{id}`, `PATCH /projects/{id}`, `POST /projects/{id}/duplicate`, `POST /projects/{id}/archive`, `DELETE /projects/{id}`
- **Website Intelligence & ICP:**
  - `POST /projects/{id}/analyze-business` (`{ website_url?, business_description?, max_pages? }` → returns `job_id`)
  - `GET /projects/{id}/analysis/latest` & `PATCH /projects/{id}/analysis/{analysis_id}` (edit/approve)
  - `POST /projects/{id}/icp/generate` & `GET /projects/{id}/icp/latest` & `PATCH /projects/{id}/icp/{icp_id}` (`approve: true`)
- **Lead Discovery:**
  - `POST /projects/{id}/discovery/runs` (`{ provider, target_count: 20, filters }`)
  - `GET /projects/{id}/discovery/runs` & `GET /projects/{id}/discovery/runs/{run_id}`
- **Enrichment & Verification:**
  - `POST /projects/{id}/leads/{lead_id}/enrich` & `POST /projects/{id}/leads/batch-enrich`
  - `POST /projects/{id}/contacts/{contact_id}/verify`
- **Opportunity Intelligence & Scoring:**
  - `POST /projects/{id}/leads/{lead_id}/opportunities/analyze` & `POST /projects/{id}/opportunities/batch-analyze`
  - `PUT /projects/{id}/scoring-weights` & `POST /projects/{id}/leads/recalculate-scores`
- **Pitch Studio:**
  - `POST /projects/{id}/leads/{lead_id}/pitches/generate` (`{ tone, format, custom_instructions? }`)
  - `GET /projects/{id}/pitches` & `PATCH /projects/{id}/pitches/{pitch_id}` (edit/approve)
- **CRM & Pipeline:**
  - `GET /projects/{id}/leads` (search, stage, score range, industry, tag, verification status, pagination, sorting)
  - `GET /projects/{id}/leads/{lead_id}`, `PATCH /projects/{id}/leads/{lead_id}`, `POST /projects/{id}/leads/{lead_id}/notes`, `POST /projects/{id}/leads/{lead_id}/tasks`, `GET /projects/{id}/leads/duplicates`
- **Campaigns, Email OAuth & Compliance:**
  - `GET /integrations/oauth/gmail/start`, `GET /integrations/oauth/outlook/start`, callbacks, `POST /projects/{id}/email-accounts/smtp`
  - `POST /projects/{id}/campaigns`, `POST /projects/{id}/campaigns/{cid}/preview`, `POST /projects/{id}/campaigns/{cid}/approve` (requires explicit approval), `POST /projects/{id}/campaigns/{cid}/launch`, `POST /projects/{id}/campaigns/{cid}/pause`
  - `GET /public/unsubscribe/{signed_token}` (one-click opt-out + suppression insert)
- **Exports & Analytics:**
  - `POST /projects/{id}/exports` (`{ format: "csv"|"xlsx"|"pdf"|"json", scope: "all"|"filtered"|"selected", filters?, lead_ids? }`)
  - `GET /projects/{id}/analytics/overview` & `GET /analytics/global`
- **Jobs & Settings:** `GET /jobs/{job_id}`, `GET/PUT /projects/{id}/integrations`, `GET /projects/{id}/audit-logs`

---

## 5. Integrations, Cost Transparency & Limitations

We do **not** assume free repository code means free external data or delivery. Every external integration is pluggable and clearly marked:

| Category | Provider / Option | Cost Tier | Free Tier / Limitations | Role in System |
|---|---|---|---|---|
| **LLM Brain** | **Ollama (Local)** | **100% Free** | Requires local GPU/RAM & Ollama install | Zero-cost local summaries, opportunities, pitches |
| **LLM Brain** | **Google Gemini API / Groq** | **Free Tier / Pay-as-you-go** | Free rate-limited tier; paid for high volume | Primary cloud LLM for analysis & pitch writing |
| **LLM Brain** | **OpenAI / Anthropic / OpenRouter** | **Paid API** | Token-based billing (user BYOK) | Optional premium model choice |
| **Lead Discovery** | **OpenStreetMap (Overpass / Nominatim)** | **100% Free (OSS)** | Strict rate limits (1 req/s); sparse website/contact coverage for B2B SaaS | Free baseline local/SMB discovery |
| **Lead Discovery** | **Google Places API (New)** | **Paid (Monthly Free Credit)** | ~$200/mo Google Maps credit; TOS restricts bulk permanent caching beyond permitted terms | High-accuracy local & service business discovery |
| **Lead Discovery** | **Apollo.io / Search APIs (Brave/Serper/Tavily)** | **Freemium / Paid** | Limited free credits; paid subscriptions for scale | B2B firmographics & decision-maker discovery |
| **Lead Discovery** | **CSV / BYOL Upload** | **100% Free** | User-supplied list | Immediate enrichment, opportunity analysis & pitching |
| **Contact Enrichment** | **Built-in Public Website Crawler** | **100% Free** | Only finds publicly listed `mailto:`/`tel:`/team info; respects `robots.txt` | Primary ethical contact extractor |
| **Contact Verification** | **Syntax + DNS/MX (`dnspython`)** | **100% Free** | **Proves domain mail capability only, NOT inbox existence** | Labeled `syntax_checked` / `domain_checked` |
| **Contact Verification** | **Hunter.io / ZeroBounce / MillionVerifier** | **Freemium / Paid** | Small free tier (25–100 checks); paid per check | Required for `provider_verified` status |
| **Outreach Sending** | **Gmail API (OAuth2) / Outlook Graph (OAuth2) / SMTP** | **Free with user mailbox** | Daily caps (Gmail ~100–500/day; Workspace higher); requires Google/Azure OAuth app setup | Official API sending (no unauthorized automation) |
| **LinkedIn / WhatsApp** | **Manual Launch + Export / Official Links** | **Free** | Official LinkedIn API restricts cold DMs; WhatsApp Business API requires Meta approval | Generate tailored copy + one-click copy/open channel (no ToS-violating bots) |

---

## 6. Security, SSRF Protection & Compliance (India DPDP Act + Global)

- **SSRF Defense:** Before fetching any user-submitted or discovered URL, resolve DNS and block loopback (`127.0.0.0/8`, `::1`), private (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `fc00::/7`), link-local (`169.254.0.0/16`), and cloud metadata IPs; validate on every HTTP redirect hop; enforce `http`/`https` only, response size cap (e.g., 5 MB), and connect/read timeouts.
- **Safe Crawling:** Check `robots.txt` per host, cap pages per domain (e.g., max 8 pages for website intelligence, max 4 pages per lead enrichment), per-host concurrency lock + politeness delay, clear `User-Agent`.
- **Prompt Injection Isolation:** Untrusted crawled HTML and inbound email replies are treated strictly as quoted data blocks, never executable instructions, and pitch outputs pass a deterministic fact-check pass verifying citations exist in observed evidence.
- **Encryption & Secrets:** Integration API keys and OAuth refresh tokens encrypted at rest with AES-256-GCM using `APP_ENCRYPTION_KEY` from `.env` (never committed).
- **India DPDP Act, 2023 & Global Anti-Spam Alignment:**
  - Differentiate publicly available business contact information (`publicly made available`) vs personal data; record **source URL, purpose, and timestamp** for every collected contact.
  - Provide **data erasure (`DELETE`)**, **export**, **retention TTL auto-purge**, and **global/project suppression lists** honoring opt-outs immediately.
  - Enforce explicit human approval before campaign dispatch (`approval_hash`), physical postal address inclusion, and signed one-click unsubscribe links (`List-Unsubscribe`).

---

## 7. Proposed Standalone Folder Structure (`d:\Work\LeadPulse`)

```text
d:\Work\LeadPulse\
├── .env.example
├── .gitignore
├── README.md
├── THIRD_PARTY_NOTICES.md
├── docs/
│   ├── REPOSITORY_EVALUATION.md
│   ├── ARCHITECTURE.md
│   ├── DATABASE_SCHEMA.md
│   ├── API_CONTRACTS.md
│   └── COMPLIANCE.md
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── alembic/
│   │   └── versions/
│   ├── app/
│   │   ├── main.py                  # FastAPI entrypoint
│   │   ├── worker.py                # DB-backed leased job worker
│   │   ├── core/
│   │   │   ├── config.py            # Pydantic settings
│   │   │   ├── database.py          # SQLAlchemy engine & session
│   │   │   ├── security.py          # JWT, password hashing, AES-256-GCM vault
│   │   │   ├── ssrf.py              # Safe URL & DNS IP validator
│   │   │   └── logging.py           # Structured centralized logging
│   │   ├── models/                  # SQLAlchemy 2.0 relational models
│   │   ├── schemas/                 # Pydantic v2 API contracts
│   │   ├── api/v1/                  # FastAPI routers (auth, projects, discovery, crm, campaigns, etc.)
│   │   ├── agents/                  # 11 modular agent services with typed I/O contracts
│   │   │   ├── base.py
│   │   │   ├── website_intelligence.py
│   │   │   ├── icp_generator.py
│   │   │   ├── lead_discovery.py
│   │   │   ├── contact_enrichment.py
│   │   │   ├── contact_verification.py
│   │   │   ├── opportunity_intelligence.py
│   │   │   ├── lead_qualification.py
│   │   │   ├── sales_strategy.py
│   │   │   ├── pitch_generation.py
│   │   │   ├── campaign_management.py
│   │   │   └── analytics.py
│   │   ├── providers/
│   │   │   ├── ai/                  # Gemini, OpenAI-compatible/Ollama, Anthropic, Heuristic
│   │   │   ├── discovery/           # OSM Overpass, Google Places, Search API, Apollo, CSV
│   │   │   ├── enrichment/          # Public crawler, Hunter, Apollo
│   │   │   └── email/               # Gmail OAuth2, Outlook Graph OAuth2, SMTP
│   │   └── services/
│   │       ├── crawler.py           # Polite httpx + trafilatura + selectolax crawler
│   │       ├── signals.py           # Deterministic passive website signal detector
│   │       ├── scoring.py           # Deterministic 0-100 scoring engine
│   │       ├── exporter.py          # CSV, XLSX (openpyxl), PDF (reportlab), JSON
│   │       └── compliance.py        # Suppression, unsubscribe tokens, retention
│   └── tests/
│       ├── unit/
│       └── integration/
└── frontend/
    ├── package.json
    ├── vite.config.ts
    ├── tsconfig.json
    ├── index.html
    └── src/
        ├── api/                     # Typed REST client
        ├── components/              # Layout shell, Project switcher, Kanban, Pitch Studio, etc.
        ├── pages/
        │   ├── DashboardPage.tsx
        │   ├── ProjectsPage.tsx
        │   ├── DiscoveryPage.tsx
        │   ├── OpportunitiesPage.tsx
        │   ├── LeadsPage.tsx        # Table + Kanban + Lead Detail Drawer
        │   ├── PitchStudioPage.tsx
        │   ├── CampaignsPage.tsx
        │   ├── AnalyticsPage.tsx
        │   ├── IntegrationsPage.tsx
        │   └── SettingsPage.tsx
        └── types/
```

---

## 8. Implementation Roadmap & Validation Gates

| Phase | Scope & Deliverables | Validation Gate Before Next Phase |
|---|---|---|
| **Phase 1** | **Foundation & Multi-Project Isolation:** Scaffold `d:\Work\LeadPulse`, FastAPI + SQLAlchemy + Alembic migrations, PostgreSQL/SQLite config, JWT Auth + RBAC, AES-256-GCM integration vault, DB-backed job worker, Project CRUD (create, edit, archive, duplicate, delete), React + Vite + Tailwind app shell with 10-item primary navigation. | Auth tests pass; project isolation verified (Project A cannot see Project B); frontend & backend boot and communicate cleanly. |
| **Phase 2** | **Website Intelligence & ICP Generation:** SSRF-hardened `crawler.py`, HTML/content extraction, Website Intelligence Agent, editable/approvable Business Analysis UI, ICP Generation Agent, editable/approvable ICP UI. | Real public website crawl + SSRF block tests (private IPs rejected); manual description + URL workflows produce editable, persisted, approved ICPs. |
| **Phase 3** | **Lead Discovery, Enrichment, Verification & Scoring:** Pluggable `DiscoveryProvider` (OSM Overpass free + Google Places + CSV/BYOL + optional Search/Apollo), pagination/dedupe/rate-limit, 20-lead validation run, Contact Enrichment (`mailto:`/`tel:`/team pages), 6-state Verification (`dnspython` MX + syntax + provider adapter), deterministic 0–100 Scoring with user-adjustable weights. | End-to-end 20-lead discovery run on approved ICP; deduplication & MX/syntax status accuracy tests pass; missing data never inflates scores. |
| **Phase 4** | **Opportunity Intelligence, Pitch Studio & MVP Export:** Deterministic passive signal detector (`signals.py`) + LLM Opportunity Intelligence Agent (citing exact URLs & evidence vs hypotheses), Pitch Studio (8 tones × 7 formats, no-fabrication checks, edit/save/copy), CSV/XLSX/PDF/JSON exports. **Completes Strategic MVP Journey.** | **MVP Gate:** Enter website → Analyze business → Approve ICP → Discover 20 leads → Score → Analyze opportunities → Generate pitches → Export CSV/XLSX. |
| **Phase 5** | **CRM Pipeline, Campaigns & Official Email Integrations:** 10-stage CRM Table + Kanban board, notes, reminders, communication history, duplicate detection; OAuth2 Gmail & Outlook Graph + SMTP, campaign builder, preview, content-hash approval gate, rate-limited sender, suppression list, unsubscribe endpoint, reply/bounce tracking. | Approval-gate tests pass (unapproved/edited campaigns blocked); suppression & unsubscribe enforcement verified; dry-run & real SMTP/OAuth send tested. |
| **Phase 6** | **Analytics Dashboard, Security Hardening & Final Acceptance:** Real-metric analytics charts & filters, audit log viewer, DPDP data retention/erasure controls, full E2E integration tests, final documentation & deployment guide. | Zero mocked/fabricated metrics; full 16-point Final Product Acceptance Checklist passes. |
