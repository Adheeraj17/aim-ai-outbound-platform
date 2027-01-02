"""Centralized environment-based configuration settings."""
from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    APP_ENV: str = "development"
    APP_NAME: str = "AIM COMPUTERS AI Outbound Calling Platform"
    APP_BASE_URL: str = "http://localhost:8000"
    FRONTEND_URL: str = "http://localhost:5173"
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    # Security
    JWT_SECRET_KEY: str = "dev-only-change-in-production-aim-computers-2026-secret-key"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 480
    RATE_LIMIT_PER_MINUTE: int = 120

    # Default admin bootstrap
    DEFAULT_ADMIN_EMAIL: str = "admin@aimcomputers.in"
    DEFAULT_ADMIN_PASSWORD: str = "ChangeMe@Aim2026!"
    DEFAULT_ADMIN_NAME: str = "AIM Computers Admin"

    # Database (TiDB Free MySQL via MYSQL_URL, PostgreSQL via DATABASE_URL, or SQLite fallback)
    DATABASE_URL: str = "sqlite:///./aim_calling_local.db"
    MYSQL_URL: str = ""
    MYSQL_SSL_REQUIRED: bool = True

    # Redis & Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"
    CELERY_ALWAYS_EAGER: bool = True

    # LLM
    LLM_PROVIDER: str = "groq"
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    OPENAI_MODEL: str = "gpt-4o-mini"

    # STT
    STT_PROVIDER: str = "sarvam"
    SARVAM_API_KEY: str = ""
    DEEPGRAM_API_KEY: str = ""

    # TTS
    TTS_PROVIDER: str = "sarvam"
    TTS_DEFAULT_VOICE: str = "meera"
    ELEVENLABS_API_KEY: str = ""
    ELEVENLABS_VOICE_ID: str = ""
    GOOGLE_TTS_API_KEY: str = ""

    # Telephony
    TELEPHONY_PROVIDER: str = "mock"
    TELEPHONY_WEBHOOK_BASE_URL: str = "http://localhost:8000"
    EXOTEL_ACCOUNT_SID: str = ""
    EXOTEL_API_KEY: str = ""
    EXOTEL_API_TOKEN: str = ""
    EXOTEL_SUBDOMAIN: str = "api.exotel.com"
    EXOTEL_CALLER_ID: str = ""
    EXOTEL_APP_ID: str = ""
    EXOTEL_WEBHOOK_SECRET: str = ""

    PLIVO_AUTH_ID: str = ""
    PLIVO_AUTH_TOKEN: str = ""
    PLIVO_CALLER_ID: str = ""

    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_CALLER_ID: str = ""

    # Bolna.ai (Indian AI Voice Calling Platform)
    BOLNA_API_KEY: str = ""
    BOLNA_AGENT_ID: str = ""
    BOLNA_FROM_PHONE: str = ""

    # WhatsApp (Meta Cloud API or Twilio WhatsApp for automatic bulk link delivery)
    WHATSAPP_PROVIDER: str = "meta"
    WHATSAPP_ACCESS_TOKEN: str = ""
    WHATSAPP_PHONE_NUMBER_ID: str = ""
    WHATSAPP_VERIFY_TOKEN: str = ""
    WHATSAPP_TEMPLATE_NAME: str = ""
    WHATSAPP_TEMPLATE_LANG: str = "en"
    TWILIO_WHATSAPP_FROM: str = ""

    # Free Automatic Email Dispatch
    # Render Free Tier blocks outbound SMTP ports (25/465/587), so HTTPS port 443 relays are checked first:
    # 1) EMAIL_WEBHOOK_URL (100% Free Google Apps Script Web App running on user's own Gmail)
    # 2) BREVO_API_KEY (Free 300 emails/day over HTTPS) or RESEND_API_KEY (Free 100 emails/day over HTTPS)
    # 3) Direct Gmail SMTP (works on localhost / non-SMTP-blocked hosts)
    EMAIL_WEBHOOK_URL: str = ""
    EMAIL_WEBHOOK_SECRET: str = ""
    BREVO_API_KEY: str = ""
    RESEND_API_KEY: str = ""
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_NAME: str = "AIM COMPUTERS — Alex AI Assistant"

    # Compliance
    DEFAULT_TIMEZONE: str = "Asia/Kolkata"
    TRAI_PERMITTED_START_HOUR: int = 9
    TRAI_PERMITTED_END_HOUR: int = 21
    ALLOW_MOCK_TELEPHONY_IN_DEV: bool = True

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
