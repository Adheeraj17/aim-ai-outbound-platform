# Architecture Documentation — AIM COMPUTERS AI Outbound Calling Platform

## System Overview

The platform separates concerns cleanly across six dedicated layers:

1. **Frontend (`frontend/`)** — React 18, TypeScript, Vite, Tailwind CSS, Recharts. Communicates with FastAPI via REST (`/api/*`) and WebSocket (`/api/calling/ws/voice/{call_id}`). Never holds API secrets.
2. **Backend API (`backend/`)** — FastAPI application with JWT Bearer authentication, RBAC (`admin`, `manager`, `operator`, `viewer`), sliding-window rate limiting, security headers, audit logs, and OpenAPI documentation (`/docs`).
3. **Database Layer (`database/`)** — PostgreSQL-ready SQLAlchemy 2.0 ORM with Alembic migrations (`database/alembic/versions/001_initial_schema.py`). Supports SQLite transparently for zero-setup local dev and automated pytest suites.
4. **AI Conversation Engine (`ai_engine/`)** —
   - **Alex System Prompt (`prompts.py`)**: Telugu, English, Telugu-English, and Hindi scripts with honest AI identity disclosure and strict anti-hallucination rules.
   - **Language Detection (`language.py`)**: Automatic detection of Telugu script, Romanized Telugu/Tenglish, Hindi, and English.
   - **NLU (`nlu.py`)**: Intent detection (fees, duration, address, WhatsApp, callback, visit, opt-out, busy, asking if human, business software), customer segmentation, and sentiment.
   - **Knowledge Base Retrieval (`knowledge_base.py`)**: Grounded retrieval over owner-managed DB entries.
   - **Provider Abstractions**: `llm_providers.py` (Groq, OpenAI-compatible), `stt_providers.py` (Sarvam AI Saarika, Deepgram, Mock), `tts_providers.py` (Sarvam AI Bulbul v1/v2 for Telugu/Indian English, ElevenLabs, Google Cloud TTS, Mock).
5. **Telephony & Indian Compliance (`telephony/`)** —
   - **Compliance Engine (`compliance.py`)**: Normalizes Indian numbers (`+91[6-9]\d{9}`), checks permanent DNC suppression, verifiable consent, TRAI DND status, IST calling hours (9 AM–9 PM), weekly frequency caps, and the 7-point TRAI/DLT Production Readiness Gate (default `TEST_DISABLED`).
   - **Provider Adapters**: Exotel (recommended for Indian 140/1600 series + Voicebot WebSocket), Plivo, Twilio, WhatsApp Cloud API (opt-in gated), and Mock Telephony (strictly dev/test labeled).
6. **Campaign Workers (`workers/`)** — Celery + Redis queue processor (`dialer.py`) enforcing atomic duplicate-call locks, max concurrent calls, daily limits, max attempts, retry intervals, and automatic DNC cancellation upon customer opt-out.
