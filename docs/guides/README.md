# LeadPulse Documentation & Feature Guides

Welcome to the feature-by-feature guide for **LeadPulse (`LMSLeadPulsePro`)** — an isolated, provider-independent AI Lead Generation, Opportunity Intelligence, and Sales Automation platform.

---

## Guide Index

| Guide | Topic | Implementation Status |
|---|---|---|
| [01 — Auth, Security & Multi-Project Isolation](01-authentication-and-multi-project-isolation.md) | User accounts, JWT, Argon2, SSRF guardrails, and per-project data isolation | **Built & Tested (Phase 1)** |
| [02 — Cloud AI Provider Hub & Encrypted Vault](02-cloud-ai-provider-hub-and-vault.md) | Online LLMs (Gemini, Groq, OpenRouter, OpenAI, Anthropic, Custom), Ollama option, AES-256-GCM key storage | **Built & Tested (Phase 1)** |
| [03 — Background Worker, Database & Vercel Deployment](03-background-worker-and-deployment.md) | DB-backed leased job queue (zero Redis/Docker), SQLite vs PostgreSQL 17, Vercel Services setup | **Built & Tested (Phase 1)** |
| [04 — Frontend UI, Navigation & Design System](04-frontend-ui-and-navigation.md) | ElevenLabs-inspired editorial React UI, 10 navigation sections, active project switcher | **Built & Tested (Phase 1)** |
| [05 — Features Yet to Develop (Phases 2–6)](05-yet-to-develop-features-roadmap.md) | Complete checklist of remaining engines, agents, CRM, email OAuth, exports, and analytics | **Pending (Phases 2–6)** |

---

## Core Architecture References

- [Architecture & Blueprint](../ARCHITECTURE.md)
- [Open-Source Repository Evaluation](../REPOSITORY_EVALUATION.md)
- [Third-Party Notices](../../THIRD_PARTY_NOTICES.md)
