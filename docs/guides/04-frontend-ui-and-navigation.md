# Feature Guide 04: Frontend UI, Navigation & Editorial Design System

**Status:** Built & Verified (Phase 1)  
**Primary Source Files:**
- `frontend/src/App.tsx`
- `frontend/src/api/client.ts`
- `frontend/src/types/api.ts`
- `frontend/src/components/AuthScreen.tsx`
- `frontend/src/components/Sidebar.tsx`
- `frontend/src/components/TopBar.tsx`
- `frontend/src/components/PipelineStepper.tsx`
- `frontend/src/components/DashboardView.tsx`
- `frontend/src/components/ProjectsView.tsx`
- `frontend/src/components/ProjectModal.tsx`
- `frontend/src/components/IntegrationsView.tsx`
- `frontend/src/components/SettingsView.tsx`
- `frontend/src/components/UpcomingPhaseView.tsx`

---

## 1. Visual Design Direction

Inspired by **ElevenLabs editorial SaaS interfaces** (and initially prototyped in Google Stitch via `LeadPulse Editorial Light`):
- **Warm Editorial Canvas:** `#FAF9F6` off-white canvas paired with `#FFFFFF` elevated cards, subtle `#E6E4DD` hairline borders, `#F4F4F0` inner containers, and warm charcoal `#1C1B18` ink.
- **Atmospheric Accent Restraint:** Only a soft warm amber-to-sky pastel wash (`#FEF3C7` → `#E0F2FE`) in the top header and auth hero—avoiding dark-mode neon clutter.
- **Typography:** `Plus Jakarta Sans` headings, `Inter` body text, and `JetBrains Mono` (`tabular-nums`) for metric counters, status badges, and timestamps.

---

## 2. Navigation Architecture (10 Core Sections)

| Section | Sidebar Label | Phase | Current Functionality |
|---|---|---|---|
| `dashboard` | Dashboard | **P1** | Personalized greeting, 9-step interactive pipeline stepper, 4 real-DB KPI cards, project quick-switcher list, setup checklist |
| `projects` | Projects | **P1** | Filter (`All`/`Active`/`Archived`), search, Create/Edit modal, Duplicate, Archive/Restore, Delete, Switch Active Workspace |
| `lead-discovery` | Lead Discovery | P3 | Honest phase preview scoped to active project (zero fake leads) |
| `opportunity-intelligence` | Opportunity Intelligence | P4 | Honest phase preview scoped to active project |
| `lead-database` | Lead Database | P3/P5 | Honest phase preview scoped to active project |
| `pitch-studio` | Pitch Studio | P4 | Honest phase preview scoped to active project |
| `campaigns` | Campaigns | P5 | Honest phase preview scoped to active project |
| `analytics` | Analytics | P6 | Honest phase preview scoped to active project |
| `integrations` | Integrations | **P1** | Interactive Cloud AI Hub (7 presets), encrypted API key entry, model/base URL editor, live **Test Connection**, upcoming adapter overview |
| `settings` | Settings | **P1** | Account profile, isolated DB/worker runtime status, **Test Async Job** trigger & live status table, Project Audit Log |

---

## 3. Strict Data Honesty in the UI

- All KPIs on `DashboardView` (`Total Projects`, `Configured Integrations`, `Leads Discovered`, `Active Campaigns`) fetch directly from `GET /api/v1/projects/{id}/analytics/summary`.
- Unimplemented modules display `UpcomingPhaseView` with clear capability lists and direct shortcuts back to **Projects** and **Integrations**, never hardcoded sample leads or fake analytics.
- API error handling in `frontend/src/api/client.ts` parses both string `detail` errors and FastAPI/Pydantic array validation errors (`422`) into clear user-facing banners.
