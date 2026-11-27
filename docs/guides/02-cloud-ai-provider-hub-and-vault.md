# Feature Guide 02: Cloud AI Provider Hub & Encrypted Key Vault

**Status:** Built & Verified (Phase 1)  
**Primary Source Files:**
- `backend/app/providers/ai/base.py`
- `backend/app/providers/ai/gemini_provider.py`
- `backend/app/providers/ai/openai_compat_provider.py`
- `backend/app/providers/ai/anthropic_provider.py`
- `backend/app/providers/ai/factory.py`
- `backend/app/api/v1/integrations.py`
- `frontend/src/components/IntegrationsView.tsx`

---

## 1. Design Philosophy: Online Cloud First, Local Optional

Because running local LLMs (such as Ollama) requires significant RAM, disk space, and CPU/GPU power, LeadPulse is built **provider-independent** and prioritizes **online cloud APIs** while keeping local endpoints available as an optional preset.

### Supported Presets (`AI_PROVIDER_CATALOG`)
| Provider ID | Name | Mode | SDK / Protocol | Default Model |
|---|---|---|---|---|
| `gemini` | Google Gemini | `cloud` | Official `google-genai` SDK (`client.interactions.create`) | `gemini-3.8-flash` |
| `groq` | Groq Cloud | `cloud` | `AsyncOpenAI` (`https://api.groq.com/openai/v1`) | `llama-3.3-70b-versatile` |
| `openrouter` | OpenRouter | `cloud` | `AsyncOpenAI` (`https://openrouter.ai/api/v1`) | `google/gemini-3.8-flash` |
| `openai` | OpenAI | `cloud` | `AsyncOpenAI` (`https://api.openai.com/v1`) | `gpt-4.1-mini` |
| `anthropic` | Anthropic Claude | `cloud` | `AsyncAnthropic` (`messages.create`) | `claude-sonnet-4-5` |
| `openai_compatible` | Custom OpenAI-Compatible Cloud API | `cloud` | `AsyncOpenAI` (DeepSeek, Together, Mistral, Azure gateways, etc.) | `gpt-4o-mini` |
| `ollama` | Ollama (Optional Local LLM) | `local_optional` | `AsyncOpenAI` (`http://localhost:11434/v1`) | `llama3.2` |

---

## 2. Unified `BaseAIProvider` Contract

Every AI agent in Phases 2–6 interacts only with `BaseAIProvider.generate(AIRequest)` (`base.py`), never directly with vendor-specific SDKs:

- **`AIRequest`**: `prompt`, `system_instruction`, optional `json_schema`, `temperature`, `max_tokens`.
- **`AIResponse`**: `text`, optional `parsed_json` (validated when `json_schema` is passed), `provider`, `model`, `usage` token counters.

### Gemini Provider Implementation Notes (`gemini_provider.py`)
- Uses the current `google-genai` SDK (`from google import genai`) and `client.interactions.create(..., store=False)`.
- When structured JSON is requested, passes `response_format={"type": "text", "mime_type": "application/json", "schema": request.json_schema}` and parses `interaction.output_text`.

### Resolution Precedence (`resolve_project_ai_provider` in `factory.py`)
1. First looks up the active `IntegrationConfig` row in the database for `(project_id, category="ai")` — so different projects can use different cloud AI keys or models.
2. Decrypts `encrypted_api_key` in memory right before creating the provider client.
3. Falls back to environment variables (`GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`) if no project override exists.

---

## 3. AES-256-GCM Credential Vault (`security.py` & `integrations.py`)

- Plaintext API keys are **never stored in the database** and **never returned to the frontend** after saving.
- `encrypt_secret(plaintext)` derives a 256-bit key from `APP_ENCRYPTION_KEY`, generates a fresh 12-byte random nonce per write, encrypts with `AESGCM`, and prefixes the ciphertext as `v1:<base64>`.
- API responses expose only `has_api_key: true` and `masked_api_key` (e.g., `AIza...4321`).

---

## 4. Live Connection Testing (`POST /api/v1/projects/{id}/integrations/ai/test`)

Users can validate their API key, model name, and endpoint directly in the **Integrations** tab before running any expensive pipeline jobs:
- Sends a minimal 16-token ping (`"Reply with exactly: OK"`).
- Measures round-trip `latency_ms`.
- Persists `last_tested_at`, `last_test_status` (`passed` | `failed`), and `last_test_message` on the saved configuration and logs an audit event.
