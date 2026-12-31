# AIM COMPUTERS — Alex AI Outbound Calling Platform

Production-oriented AI-powered outbound calling platform built for **AIM COMPUTERS** (Computer Training Institute & Software Development Services, Near BHASHYAM School, Tanuku, Andhra Pradesh, India • Contact: `9849896951` • [Website](https://aim-computers-website-production.up.railway.app)).

## Architecture & Project Structure

```text
aim-ai-outbound-platform/
├── frontend/          # React 18 + TypeScript + Vite + Tailwind CSS + Recharts Admin Dashboard
├── backend/           # FastAPI REST & WebSocket APIs, JWT Auth, RBAC, Rate Limiting, Audit Logs
├── database/          # PostgreSQL / SQLAlchemy 2.0 ORM, Alembic Migrations, Verified Seed Data
├── ai_engine/         # Alex Conversation Engine, Telugu/English/Tenglish NLU, KB RAG, LLM/STT/TTS Adapters
├── telephony/         # Exotel, Plivo, Twilio, WhatsApp, Mock Adapters + Indian TRAI/DLT Compliance Engine
├── workers/           # Celery + Redis Campaign Queue Processor, Duplicate Call Locks, Retry Engine
├── tests/             # Pytest Backend, Compliance, AI, Concurrency, and End-to-End Tests
├── docker/            # Production Dockerfiles & Nginx Reverse Proxy Config
├── docs/              # Architecture, API Reference, and Indian TRAI Compliance Guides
├── docker-compose.yml # Full Stack: PostgreSQL + Redis + Backend + Celery Worker + Frontend
├── render.yaml        # $0 Free-Tier Render Deployment Blueprint
└── .env.example       # Complete Documented Environment Variable Template
```

## Quick Local Setup (Without Docker)

### 1. Configure Environment
```powershell
Copy-Item .env.example .env
# Edit .env — for quick local dev without PostgreSQL installed, uncomment:
# DATABASE_URL=sqlite:///./aim_calling_local.db
```

### 2. Install & Start Backend (FastAPI)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt

# Run Alembic database migrations (optional if using auto-init on startup)
$env:PYTHONPATH="."
alembic upgrade head

# Start FastAPI server (auto-seeds default admin & verified AIM COMPUTERS KB)
uvicorn backend.main:app --reload --port 8000
```
- API Docs: `http://localhost:8000/docs`
- Default local dev admin login (from `.env.example` — change immediately in production):
  - Email: `admin@aimcomputers.in`
  - Password: `ChangeMe@Aim2026!`

### 3. Install & Start Frontend (React + TypeScript)
```powershell
cd frontend
npm install
npm run dev
```
- Admin Dashboard: `http://localhost:5173`

## Running with Docker Compose (PostgreSQL + Redis + Celery + Nginx)
```powershell
Copy-Item .env.example .env
docker compose up --build
```
- Dashboard: `http://localhost:3000`
- Backend API & Swagger: `http://localhost:8000/docs`

## Running Automated Tests

### Backend + End-to-End Tests (Pytest)
```powershell
$env:PYTHONPATH="."
.\.venv\Scripts\pytest.exe -v tests/
```

### Frontend Component & UI Tests (Vitest)
```powershell
cd frontend
npm test
```

## Environment Variables Reference

| Variable | Required For | Description |
| :--- | :--- | :--- |
| `DATABASE_URL` | Core | PostgreSQL (`postgresql+psycopg2://...`) or SQLite URL |
| `JWT_SECRET_KEY` | Security | Strong random secret signing JWT sessions |
| `DEFAULT_ADMIN_EMAIL` / `PASSWORD` | Bootstrap | Initial administrator login credentials |
| `REDIS_URL` / `CELERY_BROKER_URL` | Workers | Redis broker for background campaign dialer workers |
| `CELERY_ALWAYS_EAGER` | Local Dev | Set `true` to execute tasks in-process without Redis |
| `LLM_PROVIDER` / `GROQ_API_KEY` | AI Engine | `groq` (recommended) or `openai_compatible` + API key |
| `OPENAI_API_KEY` / `OPENAI_BASE_URL` | AI Engine | OpenAI or OpenAI-compatible LLM endpoint |
| `STT_PROVIDER` / `SARVAM_API_KEY` | Speech-to-Text | `sarvam` (Telugu/Indian English) or `deepgram` |
| `DEEPGRAM_API_KEY` | Speech-to-Text | Deepgram Nova streaming STT key |
| `TTS_PROVIDER` / `TTS_DEFAULT_VOICE` | Text-to-Speech | `sarvam` (`meera` voice), `elevenlabs`, or `google` |
| `ELEVENLABS_API_KEY` / `VOICE_ID` | Text-to-Speech | ElevenLabs multilingual voice credentials |
| `GOOGLE_TTS_API_KEY` | Text-to-Speech | Google Cloud TTS API key |
| `TELEPHONY_PROVIDER` | Outbound Calls | `mock` (dev only), `exotel` (India recommended), `plivo`, `twilio` |
| `TELEPHONY_WEBHOOK_BASE_URL` | Webhooks | Public HTTPS URL of your FastAPI backend |
| `EXOTEL_ACCOUNT_SID` / `API_KEY` / `API_TOKEN` / `CALLER_ID` / `APP_ID` / `WEBHOOK_SECRET` | Exotel | Indian TRAI/DLT-compliant telephony credentials |
| `PLIVO_AUTH_ID` / `AUTH_TOKEN` / `CALLER_ID` | Plivo | Alternative Indian telephony credentials |
| `TWILIO_ACCOUNT_SID` / `AUTH_TOKEN` / `CALLER_ID` | Twilio | Twilio Voice credentials |
| `WHATSAPP_PROVIDER` / `WHATSAPP_ACCESS_TOKEN` / `WHATSAPP_PHONE_NUMBER_ID` | WhatsApp | Optional Meta WhatsApp Cloud API (opt-in gated) |

## Free-Tier Production Deployment (Render)
1. Push this repository to GitHub.
2. In **Render (Free Tier)**, create a Blueprint from `render.yaml` (or deploy `backend` as a Free Python Web Service and `frontend` as a Free Static Site).
3. Configure a $0 free-tier Postgres database (e.g., Render Free Postgres or Supabase/Neon Free Postgres) and set `DATABASE_URL` in Render Environment Variables.
4. Set `TELEPHONY_WEBHOOK_BASE_URL` to your public Render HTTPS backend URL, and add your `GROQ_API_KEY`, `SARVAM_API_KEY`, and `EXOTEL_*` secrets in Render's Environment Variables panel.

## Safe First Real Test Call Checklist
1. First test thoroughly in **TEST_MOCK_ONLY** mode using the **AI Calling** console in the dashboard.
2. Obtain **Groq API Key** (LLM) and **Sarvam AI API Key** (Telugu/Indian English STT + TTS), add them to `.env`, and verify them on the **Integrations** page.
3. Complete Indian **TRAI DLT Principal Entity + Telemarketer registration**, provision an **Exotel** account with an approved **140 / 1600** caller ID, and verify connectivity on the **Integrations** page.
4. Enter your TRAI DLT IDs, caller ID, and provider verification in **Compliance & Consent** to unlock `PRODUCTION_ENABLED`.
5. Add **your own phone number** as a single test lead, explicitly mark **Consent Verified** (with your own consent evidence), create a test call to your own number during **9:00 AM – 9:00 PM IST**, and verify audio quality, interruption handling, opt-out suppression, and transcript accuracy before launching any customer campaign.
