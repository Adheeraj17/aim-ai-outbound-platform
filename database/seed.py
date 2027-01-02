"""Idempotent database seed data strictly aligned with:
'AIM Computers - AI Calling Agent System Prompt and Script.docx'.

IMPORTANT:
- Contains ONLY the offerings and statements present in the uploaded document.
- Never invents fees, course durations, discounts, or guarantees.
- Default compliance campaign_mode is TEST_DISABLED.
"""
import os
import bcrypt
from sqlalchemy.orm import Session

from ai_engine.prompts import ALEX_SYSTEM_PROMPT
from database.config import get_settings
from database.models import (
    AIAgentConfig,
    ComplianceSettings,
    IntegrationConfig,
    KnowledgeBaseItem,
    User,
)


def hash_password(plain_password: str) -> str:
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


VERIFIED_KNOWLEDGE_BASE_ENTRIES = [
    {
        "category": "business_info",
        "title": "About AIM Computers",
        "content": (
            "AIM Computers is a Leading Computer Education & Software Solutions Provider. "
            "We offer practical computer education courses for students and working professionals, "
            "and custom software solutions and IT consulting for small and medium businesses."
        ),
        "language": "English",
        "tags": ["about", "aim computers", "education", "software solutions", "overview"],
    },
    {
        "category": "course",
        "title": "Basic Computer Skills & Office Automation",
        "content": (
            "Basic Computer Skills & Office Automation course covers MS Office, Internet, and Typing "
            "with 100% practical hands-on lab sessions."
        ),
        "language": "English",
        "tags": ["ms office", "office automation", "basic computer", "internet", "typing", "course"],
    },
    {
        "category": "course",
        "title": "Programming & Software Development",
        "content": (
            "Programming & Software Development courses cover Python, Java, C++, and Full-Stack Web Development "
            "with practical hands-on lab sessions taught by industry experts."
        ),
        "language": "English",
        "tags": ["python", "java", "c++", "cpp", "full-stack", "web development", "programming", "course"],
    },
    {
        "category": "course",
        "title": "Data Analytics & AI/ML Basics",
        "content": (
            "Data Analytics & AI/ML Basics course provides practical hands-on foundations in data analytics "
            "and artificial intelligence / machine learning basics."
        ),
        "language": "English",
        "tags": ["data analytics", "ai", "ml", "ai/ml", "machine learning", "course"],
    },
    {
        "category": "course",
        "title": "Hardware, Networking & Cybersecurity Fundamentals",
        "content": (
            "Hardware, Networking & Cybersecurity Fundamentals course covers essential computer hardware, "
            "networking concepts, and cybersecurity fundamentals with practical lab training."
        ),
        "language": "English",
        "tags": ["hardware", "networking", "cybersecurity", "security", "course"],
    },
    {
        "category": "course",
        "title": "Professional Certification Courses & Placement Support",
        "content": (
            "AIM Computers offers Professional Certification Courses with Job Assistance & Placement Support, "
            "100% practical lab sessions, flexible schedules for both working professionals and students, "
            "taught by industry experts."
        ),
        "language": "English",
        "tags": ["certification", "professional certification", "job assistance", "placement support", "course"],
    },
    {
        "category": "service",
        "title": "Custom Software & Web Application Development",
        "content": (
            "Custom Software & Web Application Development tailored specifically to your business workflow "
            "to streamline operations, save time, and boost revenue."
        ),
        "language": "English",
        "tags": ["custom software", "web application", "web app", "software", "business"],
    },
    {
        "category": "service",
        "title": "Mobile App Development (iOS & Android)",
        "content": (
            "Scalable, cost-effective Mobile App Development for both iOS and Android tailored to your business needs."
        ),
        "language": "English",
        "tags": ["mobile app", "ios", "android", "app development", "software"],
    },
    {
        "category": "service",
        "title": "Business Automation & Inventory/Billing Software",
        "content": (
            "Business Automation, Inventory Management Software, and Billing Software designed to streamline "
            "operations, save time, and boost revenue."
        ),
        "language": "English",
        "tags": ["business automation", "automation", "inventory", "billing", "software"],
    },
    {
        "category": "service",
        "title": "IT Consulting & Technical Support for SMBs",
        "content": (
            "IT Consulting & Technical Support specifically tailored for Small & Medium Businesses."
        ),
        "language": "English",
        "tags": ["it consulting", "technical support", "smb", "small business", "medium business"],
    },
    {
        "category": "faq",
        "title": "Pricing & Free Consultation Policy",
        "content": (
            "Exact details and pricing are tailored to each student's course goals or business software requirements. "
            "Alex schedules a quick, free consultation with our senior advisor to provide exact pricing and flexible options."
        ),
        "language": "English",
        "tags": ["fees", "pricing", "price", "cost", "consultation", "advisor"],
    },
]


DEFAULT_INTEGRATIONS = [
    # Telephony
    {
        "category": "telephony",
        "provider_name": "bolna",
        "display_name": "Bolna.ai (Indian +91 AI Voice Calling)",
        "is_active_provider": False,
        "required_env_vars": ["BOLNA_API_KEY", "BOLNA_AGENT_ID"],
        "config_public": {"region": "India", "supports_telugu": True, "supports_outbound_ai": True},
    },
    {
        "category": "telephony",
        "provider_name": "exotel",
        "display_name": "Exotel (India TRAI/DLT Compliant)",
        "is_active_provider": False,
        "required_env_vars": ["EXOTEL_ACCOUNT_SID", "EXOTEL_API_KEY", "EXOTEL_API_TOKEN", "EXOTEL_CALLER_ID"],
        "config_public": {"region": "India", "supports_140_1600_series": True, "supports_ws_streaming": True, "subdomain": "api.exotel.com"},
    },
    {
        "category": "telephony",
        "provider_name": "plivo",
        "display_name": "Plivo Voice (India)",
        "is_active_provider": False,
        "required_env_vars": ["PLIVO_AUTH_ID", "PLIVO_AUTH_TOKEN", "PLIVO_CALLER_ID"],
        "config_public": {"region": "India", "supports_ws_streaming": True},
    },
    {
        "category": "telephony",
        "provider_name": "twilio",
        "display_name": "Twilio Programmable Voice",
        "is_active_provider": False,
        "required_env_vars": ["TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_CALLER_ID"],
        "config_public": {"region": "Global", "supports_media_streams": True},
    },
    {
        "category": "telephony",
        "provider_name": "mock",
        "display_name": "Mock Telephony Adapter (Dev / Test Only)",
        "is_active_provider": True,
        "required_env_vars": [],
        "config_public": {"mode": "test_only", "note": "Does not place real phone calls. Clearly marked as TEST CALL."},
    },
    # LLM
    {
        "category": "llm",
        "provider_name": "groq",
        "display_name": "Groq Cloud LLM",
        "is_active_provider": True,
        "required_env_vars": ["GROQ_API_KEY"],
        "config_public": {"model": "llama-3.3-70b-versatile", "low_latency": True},
    },
    {
        "category": "llm",
        "provider_name": "openai_compatible",
        "display_name": "OpenAI / OpenAI-Compatible API",
        "is_active_provider": False,
        "required_env_vars": ["OPENAI_API_KEY"],
        "config_public": {"base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini"},
    },
    # STT
    {
        "category": "stt",
        "provider_name": "sarvam",
        "display_name": "Sarvam AI Saarika (Telugu & Indian English STT)",
        "is_active_provider": True,
        "required_env_vars": ["SARVAM_API_KEY"],
        "config_public": {"languages": ["te-IN", "en-IN"], "code_mixed_telugu_english": True},
    },
    {
        "category": "stt",
        "provider_name": "deepgram",
        "display_name": "Deepgram Nova Streaming STT",
        "is_active_provider": False,
        "required_env_vars": ["DEEPGRAM_API_KEY"],
        "config_public": {"model": "nova-2", "streaming": True},
    },
    # TTS
    {
        "category": "tts",
        "provider_name": "sarvam",
        "display_name": "Sarvam AI Bulbul (Natural Telugu & Indian English TTS)",
        "is_active_provider": True,
        "required_env_vars": ["SARVAM_API_KEY"],
        "config_public": {"voice": "meera", "languages": ["te-IN", "en-IN"]},
    },
    {
        "category": "tts",
        "provider_name": "elevenlabs",
        "display_name": "ElevenLabs Multilingual Voice TTS",
        "is_active_provider": False,
        "required_env_vars": ["ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID"],
        "config_public": {"model": "eleven_multilingual_v2"},
    },
    {
        "category": "tts",
        "provider_name": "google",
        "display_name": "Google Cloud Text-to-Speech (te-IN / en-IN)",
        "is_active_provider": False,
        "required_env_vars": ["GOOGLE_TTS_API_KEY"],
        "config_public": {"voice_te": "te-IN-Standard-A", "voice_en": "en-IN-Neural2-A"},
    },
    # WhatsApp
    {
        "category": "whatsapp",
        "provider_name": "meta",
        "display_name": "Meta WhatsApp Cloud API (Auto-Send Call Links)",
        "is_active_provider": True,
        "required_env_vars": ["WHATSAPP_ACCESS_TOKEN", "WHATSAPP_PHONE_NUMBER_ID"],
        "config_public": {"requires_customer_permission": True, "supports_auto_csv_dispatch": True},
    },
    {
        "category": "whatsapp",
        "provider_name": "twilio_whatsapp",
        "display_name": "Twilio WhatsApp Messaging API (Auto-Send)",
        "is_active_provider": False,
        "required_env_vars": ["TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_WHATSAPP_FROM"],
        "config_public": {"requires_customer_permission": True, "supports_auto_csv_dispatch": True},
    },
]


def seed_initial_data(db: Session, refresh_document_kb: bool = False) -> None:
    """Populate initial required records idempotently."""
    settings = get_settings()

    # 1. Default Admin User
    admin = db.query(User).filter(User.email == settings.DEFAULT_ADMIN_EMAIL).first()
    if not admin:
        admin = User(
            email=settings.DEFAULT_ADMIN_EMAIL,
            full_name=settings.DEFAULT_ADMIN_NAME,
            password_hash=hash_password(settings.DEFAULT_ADMIN_PASSWORD),
            role="admin",
            is_active=True,
        )
        db.add(admin)

    # 2. Default AI Agent Config (Alex)
    agent = db.query(AIAgentConfig).first()
    if not agent:
        agent = AIAgentConfig(
            name="Alex",
            organization="AIM Computers",
            role_description="AI Assistant for AIM Computers",
            primary_system_prompt=ALEX_SYSTEM_PROMPT,
            default_language="English",
            voice_provider=settings.TTS_PROVIDER,
            voice_id=settings.TTS_DEFAULT_VOICE,
            speaking_speed=1.0,
            temperature=0.35,
            max_tokens=220,
            interruption_sensitivity="medium",
            silence_timeout_seconds=8,
            max_call_duration_seconds=420,
            enable_auto_language_detection=True,
            enable_whatsapp_offer=True,
            enable_recording_consent_prompt=False,
        )
        db.add(agent)
    elif refresh_document_kb:
        agent.primary_system_prompt = ALEX_SYSTEM_PROMPT
        agent.organization = "AIM Computers"
        agent.default_language = "English"
        agent.enable_recording_consent_prompt = False

    # 3. Default Compliance Settings (MUST default to TEST_DISABLED)
    compliance = db.query(ComplianceSettings).first()
    if not compliance:
        compliance = ComplianceSettings(
            campaign_mode="TEST_DISABLED",
            registered_number_series="unregistered",
            auto_dialer_declared=False,
            dnd_scrubbing_enabled=True,
            require_verifiable_consent=True,
            require_recording_consent=True,
            recording_retention_days=90,
            lead_data_retention_days=365,
            permitted_start_hour_ist=settings.TRAI_PERMITTED_START_HOUR,
            permitted_end_hour_ist=settings.TRAI_PERMITTED_END_HOUR,
            max_calls_per_lead_per_week=3,
            ai_disclosure_required=True,
            provider_approval_verified=False,
        )
        db.add(compliance)

    # 4. Verified Knowledge Base Entries from uploaded document
    if refresh_document_kb:
        db.query(KnowledgeBaseItem).delete()
        db.flush()
    if db.query(KnowledgeBaseItem).count() == 0:
        for entry in VERIFIED_KNOWLEDGE_BASE_ENTRIES:
            db.add(KnowledgeBaseItem(**entry, is_active=True, verified_by_owner=True))

    # 5. Integration Registry rows
    for cfg in DEFAULT_INTEGRATIONS:
        existing = (
            db.query(IntegrationConfig)
            .filter(
                IntegrationConfig.category == cfg["category"],
                IntegrationConfig.provider_name == cfg["provider_name"],
            )
            .first()
        )
        if not existing:
            env_vars = cfg["required_env_vars"]
            is_mock = cfg["provider_name"] == "mock"
            configured = True if is_mock else (len(env_vars) > 0 and all(bool(getattr(settings, k, "") or os.getenv(k, "")) for k in env_vars))
            db.add(
                IntegrationConfig(
                    category=cfg["category"],
                    provider_name=cfg["provider_name"],
                    display_name=cfg["display_name"],
                    is_active_provider=cfg["is_active_provider"],
                    is_configured=configured,
                    is_verified=is_mock,
                    last_test_status="verified" if is_mock else ("not_configured" if not configured else "pending_test"),
                    last_test_message=(
                        "Mock adapter ready for local development testing only (no real calls)."
                        if is_mock
                        else ("Integration Not Configured: set required environment variables." if not configured else "Credentials detected; run connectivity test.")
                    ),
                    config_public=cfg["config_public"],
                    required_env_vars=env_vars,
                )
            )

    db.commit()
