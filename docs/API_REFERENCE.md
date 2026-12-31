# REST & WebSocket API Reference

Interactive Swagger/OpenAPI documentation is available live at `http://localhost:8000/docs` when the backend is running.

## Authentication & Security
- `POST /api/auth/login` — Authenticate with email/password, returns JWT access token
- `GET /api/auth/me` — Current user profile
- `GET /api/auth/users` / `POST /api/auth/users` / `PUT /api/auth/users/{id}` — RBAC staff management (`admin`)
- `GET /api/auth/audit-logs` — Security & compliance audit trail

## Dashboard & Analytics
- `GET /api/dashboard/overview?period=daily|weekly|monthly` — All 14 live DB KPIs + trend chart + recent calls
- `GET /api/analytics/summary` — Campaign, course, language, and outcome analytics
- `GET /api/analytics/export?format=csv|xlsx` — Downloadable analytics reports

## Leads
- `GET /api/leads` — Search & filter by status, customer type, language, course, consent
- `POST /api/leads` — Create lead (validates phone, detects duplicates, checks DNC)
- `POST /api/leads/import` — Bulk import `.csv` or `.xlsx` (never auto-calls)
- `GET /api/leads/export?format=csv|xlsx` — Export leads
- `GET /api/leads/duplicates` — Detect duplicate phone numbers
- `GET /api/leads/{id}` / `PUT /api/leads/{id}` / `DELETE /api/leads/{id}`
- `POST /api/leads/{id}/verify-consent` — Record verifiable consent evidence & timestamp
- `POST /api/leads/{id}/confirm-admission` — Manually verify an actual admission conversion
- `POST /api/leads/{id}/mark-dnc` — Add lead number permanently to DNC list

## Campaigns
- `GET /api/campaigns` / `POST /api/campaigns` / `GET /api/campaigns/{id}` / `PUT /api/campaigns/{id}`
- `POST /api/campaigns/{id}/leads` — Attach leads (automatically filters ineligible leads)
- `POST /api/campaigns/{id}/start` — Start campaign (enforces compliance mode & TRAI gates)
- `POST /api/campaigns/{id}/pause` / `resume` / `stop` / `retry-failed`

## AI Outbound Calling & Voice
- `GET /api/calling/active` — Monitor active calls
- `POST /api/calling/initiate` — Initiate compliant outbound call (prevents duplicate concurrent calls with HTTP 409)
- `POST /api/calling/{call_id}/turn` — Process customer utterance (with `interrupted_agent` support)
- `POST /api/calling/{call_id}/silence` — Process silence event (never treated as consent)
- `POST /api/calling/{call_id}/complete` — Finalize call, generate AI summary, update lead & DNC
- `POST /api/calling/voice/synthesize` — TTS synthesis via configured Indian voice provider
- `POST /api/calling/voice/transcribe` — STT transcription via configured provider
- `POST /api/calling/{call_id}/send-whatsapp` — Send opt-in WhatsApp details (HTTP 403 without permission)
- `WS /api/calling/ws/voice/{call_id}` — Bidirectional real-time voice/text streaming WebSocket

## Call History, Appointments, Knowledge Base, Agent, Integrations, Compliance, Webhooks
- `GET /api/calls` / `GET /api/calls/{id}` / `GET /api/calls/export?format=csv|xlsx`
- `GET /api/appointments` / `POST /api/appointments` (HTTP 409 on double booking) / `PUT /api/appointments/{id}`
- `GET /api/knowledge-base` / `POST` / `PUT` / `DELETE` / `GET /api/knowledge-base/retrieve?q=...`
- `GET /api/agent-settings` / `PUT /api/agent-settings` / `POST /api/agent-settings/reset-prompt`
- `GET /api/integrations` / `PUT /api/integrations/{id}` / `POST /api/integrations/{id}/test`
- `GET /api/compliance/settings` / `PUT /api/compliance/settings` / `GET|POST /api/compliance/dnc` / `POST /api/compliance/retention-cleanup`
- `POST /api/webhooks/{provider}/voice` & `POST /api/webhooks/{provider}/status`
