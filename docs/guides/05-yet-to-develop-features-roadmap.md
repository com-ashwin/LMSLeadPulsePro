# Feature Guide 05: Features Yet to Develop (Phases 2–6 Roadmap)

This document lists **every feature from the Master Project Specification that is NOT built yet**, organized by implementation phase so progress stays transparent and verifiable.

---

## Summary Status Overview

| Phase | Scope | Current State |
|---|---|---|
| **Phase 1** | Architecture, project setup, DB & migrations, auth, AES-256-GCM vault, DB worker, Cloud AI hub, multi-project CRUD, ElevenLabs-inspired SaaS shell, Vercel/GitHub setup | **COMPLETE** |
| **Phase 2** | Website Intelligence Crawler (`robots.txt` + SSRF-safe), Business Analysis Report (editable & approvable), Editable ICP Generation & Project Sync | **COMPLETE** |
| **Phase 3** | Pluggable Lead Discovery (20+ real leads), Contact Enrichment, 6-State Verification, Configurable 0–100 Scoring | **COMPLETE** |
| **Phase 4** | Opportunity Intelligence Engine, Multi-Tone AI Pitch Studio (8 tones × 7 formats), Export Engine (CSV/XLSX/PDF/JSON) *(Completes MVP)* | **COMPLETE** |
| **Phase 5** | 10-Stage CRM (Table + Kanban), Notes/Reminders/Timeline, OAuth2 Gmail & Outlook + SMTP Campaigns, Approval Gate, Suppression & Reply/Bounce Sync | **COMPLETE** |
| **Phase 6** | Full Analytics Dashboard Charts, India DPDP Retention/Erasure Controls, Full E2E Test Suite & Production Hardening | **COMPLETE** |

---

## Detailed Breakdown of Remaining Features

### Phase 2 — Website Intelligence & Ideal Customer Profile (Yet to Develop)
- **Website Crawling Engine (`services/crawler.py`):**
  - Async polite crawler (`httpx` + `beautifulsoup4` / `selectolax` + `trafilatura`) enforcing `robots.txt`, per-host concurrency locks/delays, redirect SSRF checks, response size caps (`5 MB`), and page limits (`max_pages=8`).
  - Targeted extraction across homepage, `/about`, `/products`, `/services`, `/pricing`, and `/contact` pages.
- **Website Intelligence Agent (`agents/website_intelligence.py`):**
  - Combines crawled text (or manual business description) with structured LLM extraction to identify: business model, core functionalities, products/services, target audience, value propositions, problems solved, industries served, business keywords, and customer segments.
  - New DB tables (`website_analyses`) + UI review screen where users **edit and explicitly approve** the analysis report before ICP generation.
- **ICP Generation Agent (`agents/icp_generator.py`):**
  - Generates structured, editable ICP (`icps` table): target industries, company types, company sizes, geographic locations, business categories, decision-maker roles, business characteristics, customer pain points, buying signals, and exclusion criteria.
  - Approval workflow blocking Lead Discovery until the user approves the ICP.

### Phase 3 — Lead Discovery, Enrichment, Verification & Scoring *(Completed in Phase 3)*
- **Pluggable Lead Discovery Engine (`providers/discovery/` & `agents/lead_discovery.py`):**
  - Unified `DiscoveryProvider` interface with adapters for:
    - **OpenStreetMap** (Overpass / Nominatim — free)
    - **Google Places API** (official API, paid/monthly credit)
    - **Search Engine APIs** (Brave / Serper / Tavily — optional)
    - **Apollo.io** (optional licensed B2B data)
    - **CSV / BYOL Upload** (free)
  - Pagination, cross-source deduplication (`(project_id, dedupe_key)`), rate limiting, retry backoff, source URL attribution, and initial **20-lead validation run** support.
  - Strict rule: never invent missing business details.
- **Contact Enrichment Service (`agents/contact_enrichment.py`):**
  - Extracts publicly listed emails (`mailto:`, structured schema, `/contact`, `/about`, `/team`), phone numbers (`phonenumbers` E.164), and publicly accessible decision-maker info.
  - Optional paid email-finder adapter (e.g., Hunter.io / Apollo).
- **Contact Verification Service (`agents/contact_verification.py`):**
  - Syntax validation (`email-validator`), DNS/MX record checks (`dnspython`), and optional external verification provider hook.
  - Enforces **6 separate statuses** with source URL & verification timestamp: `discovered`, `syntax_checked`, `domain_checked`, `provider_verified`, `delivery_confirmed`, `unknown`. Never marks MX-checked emails as deliverable.
- **Lead Qualification & Scoring Engine (`services/scoring.py` & `agents/lead_qualification.py`):**
  - Deterministic + AI-assisted 0–100 scoring across 8 user-configurable criteria (`icp_match`, `industry_relevance`, `business_compatibility`, `opportunity_strength`, `company_size_compatibility`, `geographic_compatibility`, `contact_availability`, `data_confidence`).
  - Displays overall score, per-factor breakdown, plain-language explanation, and priority tier. Missing data never adds positive score.

### Phase 4 — Opportunity Intelligence, Pitch Studio & MVP Exports *(Completed in Phase 4)*
- **Opportunity Intelligence Engine (`services/signals.py` & `agents/opportunity_intelligence.py`):**
  - Passive website & UX inspection (SSL/HTTPS state, mobile viewport, slow response, missing online booking/enquiry/lead-capture form, outdated copyright/tech hints, missing analytics/chat/self-service cues).
  - Generates structured opportunities citing: title, **observed website evidence**, **source URL**, explanation, confidence level, **differentiation between observed fact vs hypothesis vs unknown**, how the user's product helps, suggested approach, and pitching angle.
- **AI Pitching Studio (`agents/pitch_generation.py` & `agents/sales_strategy.py`):**
  - Generates personalized pitches grounded strictly in observed business + opportunity evidence with a **no-fabrication check** (never inventing past interactions, client achievements, or metrics).
  - **8 Tones:** Professional, Friendly, Conversational, Consultative, Persuasive, Premium Enterprise, Direct & Concise, Custom.
  - **7 Formats:** Cold email, Follow-up email, LinkedIn connection request, LinkedIn message, WhatsApp business message, Business proposal, Meeting request.
  - Full edit, regenerate, save, approve, copy, and export UI inside Pitch Studio.
- **Export Engine (`services/exporter.py`):**
  - Export all, filtered, or selected leads (including contacts, sources, scores, opportunities, pitches) to **CSV** (UTF-8 BOM), **Excel/XLSX** (`openpyxl` multi-tab styled workbook), **PDF** (`reportlab` project/campaign summaries), and **JSON**.
  - *(Completing Phase 4 achieves the Strategic End-to-End MVP.)*

### Phase 5 — Lead CRM, Outreach Campaigns & Official Email Integrations *(Completed in Phase 5)*
- **CRM & Pipeline Module:**
  - **10 Lead Statuses:** `discovered`, `qualified`, `contact_identified`, `pitch_generated`, `contacted`, `follow_up_required`, `interested`, `meeting_scheduled`, `converted`, `lost`.
  - Both **Table view** and **Kanban board** view, plus Lead Detail drawer with search, filtering, sorting, notes, tags, follow-up reminders, communication history, duplicate detection, and multi-user lead assignment.
- **Multi-Channel Outreach & Campaign Management (`providers/email/` & `agents/campaign_management.py`):**
  - Manual outreach tools: one-click pitch copy, download, channel deep-links, manual status logging.
  - Official OAuth2 integrations: **Gmail API** and **Microsoft Graph (Outlook)** + encrypted SMTP fallback.
  - Campaign builder with personalized per-lead previews, **7 campaign statuses** (`draft`, `pending_approval`, `scheduled`, `running`, `paused`, `completed`, `failed`), **content-hash-bound explicit approval gate**, multi-step follow-up sequences, daily/hourly sending limits, duplicate prevention, delivery/bounce/reply tracking.
  - Compliance controls (`services/compliance.py`): signed one-click unsubscribe links (`List-Unsubscribe`), physical postal address requirement, and project/global suppression lists.

### Phase 6 — Analytics Dashboard, Compliance Hardening & Production Polish *(Completed in Phase 6)*
- **Analytics Dashboard (`agents/analytics.py` & Recharts UI):**
  - Real charts and filters (by project, industry, location, campaign, date range) covering total projects, leads discovered, qualified leads, high-priority prospects, verified contacts, emails sent, delivery/bounce rates, replies, interested prospects, meetings, conversions, and lost opportunities.
- **Security, Compliance & DPDP Controls:**
  - Data retention schedules & automatic purge sweeps, right-to-erasure / export endpoints aligned with India's **DPDP Act, 2023** and global anti-spam standards (GDPR/CAN-SPAM/CASL).
  - Full E2E integration test suite covering the 16-point Final Product Acceptance Checklist.
