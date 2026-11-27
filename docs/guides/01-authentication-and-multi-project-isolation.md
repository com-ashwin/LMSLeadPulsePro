# Feature Guide 01: Authentication, Security & Multi-Project Isolation

**Status:** Built & Verified (Phase 1)  
**Primary Source Files:**
- `backend/app/core/security.py`
- `backend/app/core/ssrf.py`
- `backend/app/api/deps.py`
- `backend/app/api/v1/auth.py`
- `backend/app/api/v1/projects.py`
- `backend/app/models/user.py`
- `backend/app/models/project.py`

---

## 1. How Authentication Works

LeadPulse uses stateless **JWT Bearer authentication** paired with **Argon2** password hashing:

1. **Registration (`POST /api/v1/auth/register`):**
   - Validates email (`EmailStr` — rejects invalid or RFC-reserved special-use domains such as `.local`), full name (`min_length=2`), and password (`min_length=8`).
   - Normalizes email to lowercase and checks uniqueness in `users`.
   - Automatically promotes the **first registered user** (`user_count == 0`) to `role="admin"`; subsequent users default to `role="member"`.
   - Hashes the password using `argon2.PasswordHasher()` (`hash_password`).
   - Records an audit log entry (`user.registered`) and returns `{ access_token, refresh_token, token_type: "bearer", user }`.

2. **Login & Refresh (`POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`):**
   - Verifies the Argon2 password hash via `verify_password` and rejects inactive accounts (`403`).
   - Issues short-lived **access tokens** (`type="access"`, default 60 minutes) and **refresh tokens** (`type="refresh"`, default 7 days) signed via `PyJWT` (`HS256`).
   - `decode_token(token, expected_type=...)` strictly checks `payload["type"]` so a refresh token cannot be misused as an access token.

3. **Request Identity (`get_current_user` in `deps.py`):**
   - Extracts `Authorization: Bearer <token>`, validates signature & expiry, loads the `User` row, and checks `user.is_active`.

---

## 2. How Multi-Project Isolation Works

Users can run completely separate products, brands, or client campaigns inside one LeadPulse deployment without leaking data between projects.

### Database Isolation Model
- Every workspace lives in **`projects`** (`id`, `owner_id`, `name`, `status` [`active` | `archived`], `website_url`, `business_description`, `product_details`, `industry`, `niche`, `geo_targets`, `target_company_sizes`, `target_industries`, `discovery_settings`, `scoring_weights`, `opportunity_settings`, `pitch_templates`, `icp_profile`, `settings_json`).
- Membership & roles live in **`project_members`** (`UniqueConstraint("project_id", "user_id")`, `role`: `owner` | `admin` | `member`).
- Every child resource (`integration_configs`, `background_jobs`, `audit_logs`, and upcoming Phase 2–6 tables) references `project_id` with `ON DELETE CASCADE`.

### Authorization Enforcement (`deps.py`)
- **`get_project_with_access(project_id, user, db)`**:
  - Checks whether `project.owner_id == user.id` OR a matching `ProjectMember` row exists.
  - Returns **HTTP 404** (not 403) when unauthorized or missing, preventing attackers from enumerating valid project UUIDs.
- **`require_project_admin`**:
  - Ensures the caller's role in that project is `owner` or `admin` before allowing edits, archival, deletion, or integration key updates.

### Supported Project Lifecycle Actions (`projects.py`)
| Action | Endpoint | Behavior |
|---|---|---|
| List / Search / Filter | `GET /api/v1/projects?status=&search=` | Returns only projects owned by or shared with the caller; filters by `active`/`archived` and searches name, industry, niche, description. |
| Create | `POST /api/v1/projects` | Validates optional `website_url` via SSRF validator, initializes default `discovery_settings` (`target_count: 20`) and `DEFAULT_SCORING_WEIGHTS`, creates `owner` membership, writes audit event. |
| Update | `PATCH /api/v1/projects/{id}` | Partially updates business details, geo/industry targets, scoring weights, or ICP fields; re-validates `website_url`. |
| Duplicate | `POST /api/v1/projects/{id}/duplicate` | Deep-copies business metadata, targets, weights, and templates into a new isolated project named `"<Name> (Copy)"` (without copying old leads or secrets). |
| Archive / Restore | `POST /api/v1/projects/{id}/archive` & `/restore` | Toggles `status` between `active` and `archived`. |
| Delete | `DELETE /api/v1/projects/{id}` | Cascades deletion of project-scoped child records and writes a deletion audit log entry. |

---

## 3. SSRF & Input Safety (`ssrf.py`)

Before saving or crawling any website URL, `validate_public_http_url(raw_url, resolve_dns=...)`:
- Normalizes bare domains to `https://...` and allows **only `http` or `https`** schemes (blocks `file://`, `ftp://`, `javascript:`, etc.).
- Blocks internal hostnames (`localhost`, `metadata.google.internal`, `169.254.169.254`, `*.local`, `*.internal`).
- Parses IP literals and (when `resolve_dns=True` during live crawling in Phase 2) resolves DNS records and rejects any loopback, private (`10.x`, `172.16-31.x`, `192.168.x`), link-local (`169.254.x`), multicast, reserved, or unspecified IP.
