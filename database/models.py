"""Complete SQLAlchemy ORM schema for AIM COMPUTERS AI Outbound Calling Platform."""
from datetime import datetime, date, timezone
from typing import Optional
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


LEAD_STATUSES = [
    "New",
    "Consent Pending",
    "Eligible",
    "Call Scheduled",
    "Calling",
    "Interested",
    "Not Interested",
    "Callback Requested",
    "Visit Scheduled",
    "Converted",
    "Invalid Number",
    "Do Not Call",
]

CUSTOMER_TYPES = [
    "Student",
    "Parent",
    "Business Owner",
    "Working Professional",
    "Other",
]

SUPPORTED_LANGUAGES = [
    "Telugu",
    "English",
    "Telugu-English",
    "Hindi",
]

CALL_OUTCOMES = [
    "Answered",
    "No Answer",
    "Busy",
    "Failed",
    "Interested",
    "Not Interested",
    "Callback Requested",
    "Visit Requested",
    "Wrong Number",
    "Opted Out",
]

APPOINTMENT_TYPES = [
    "Course Counselling",
    "Institute Visit",
    "Course Admission Discussion",
    "Software Consultation",
    "Technical Discussion",
    "Callback",
]


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="admin", nullable=False)  # admin, manager, operator, viewer
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    full_name: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    phone_number: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    customer_type: Mapped[str] = mapped_column(String(50), default="Student", nullable=False, index=True)
    preferred_language: Mapped[str] = mapped_column(String(40), default="Telugu", nullable=False, index=True)
    interested_course: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    business_requirements: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    lead_source: Mapped[str] = mapped_column(String(100), default="Manual Entry", nullable=False)

    # Consent & TRAI DND tracking
    consent_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)  # pending, verified, revoked, unknown
    consent_timestamp: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    consent_evidence: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    dnd_status: Mapped[str] = mapped_column(String(32), default="unknown", nullable=False)  # unknown, clear, registered_dnd, override_consented

    preferred_callback_time: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="Consent Pending", nullable=False, index=True)
    is_admission_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    admission_verified_by: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    admission_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    call_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_called_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    calls: Mapped[list["CallRecord"]] = relationship("CallRecord", back_populates="lead", cascade="all, delete-orphan")
    appointments: Mapped[list["Appointment"]] = relationship("Appointment", back_populates="lead", cascade="all, delete-orphan")
    campaign_links: Mapped[list["CampaignLead"]] = relationship("CampaignLead", back_populates="lead", cascade="all, delete-orphan")


class DoNotCallEntry(Base):
    __tablename__ = "do_not_call_list"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    phone_number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(50), default="customer_opt_out", nullable=False)  # customer_opt_out, admin_manual, trai_dnd, wrong_number
    lead_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("leads.id", ondelete="SET NULL"), nullable=True)
    created_by: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AIAgentConfig(Base):
    __tablename__ = "ai_agent_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(80), default="Alex", nullable=False)
    organization: Mapped[str] = mapped_column(String(150), default="AIM COMPUTERS", nullable=False)
    role_description: Mapped[str] = mapped_column(String(255), default="AI Voice Calling Assistant", nullable=False)
    primary_system_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    default_language: Mapped[str] = mapped_column(String(40), default="Telugu", nullable=False)
    voice_provider: Mapped[str] = mapped_column(String(50), default="sarvam", nullable=False)
    voice_id: Mapped[str] = mapped_column(String(100), default="meera", nullable=False)
    speaking_speed: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    temperature: Mapped[float] = mapped_column(Float, default=0.35, nullable=False)
    max_tokens: Mapped[int] = mapped_column(Integer, default=220, nullable=False)
    interruption_sensitivity: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)  # low, medium, high
    silence_timeout_seconds: Mapped[int] = mapped_column(Integer, default=8, nullable=False)
    max_call_duration_seconds: Mapped[int] = mapped_column(Integer, default=420, nullable=False)
    enable_auto_language_detection: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    enable_whatsapp_offer: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    enable_recording_consent_prompt: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    objective: Mapped[str] = mapped_column(Text, nullable=False)
    segment_type: Mapped[str] = mapped_column(String(50), default="education", nullable=False)  # education, software, general, custom
    target_course: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    language: Mapped[str] = mapped_column(String(40), default="Telugu", nullable=False)
    custom_script_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False, index=True)  # draft, scheduled, running, paused, completed, stopped
    execution_mode: Mapped[str] = mapped_column(String(32), default="test_mock", nullable=False)  # test_mock, production

    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    calling_start_hour: Mapped[int] = mapped_column(Integer, default=9, nullable=False)
    calling_end_hour: Mapped[int] = mapped_column(Integer, default=21, nullable=False)
    max_concurrent_calls: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    max_attempts_per_lead: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    retry_interval_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    daily_call_limit: Mapped[int] = mapped_column(Integer, default=100, nullable=False)

    ai_agent_config_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("ai_agent_configs.id", ondelete="SET NULL"), nullable=True)
    created_by: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    campaign_leads: Mapped[list["CampaignLead"]] = relationship("CampaignLead", back_populates="campaign", cascade="all, delete-orphan")
    calls: Mapped[list["CallRecord"]] = relationship("CallRecord", back_populates="campaign")


class CampaignLead(Base):
    __tablename__ = "campaign_leads"
    __table_args__ = (
        UniqueConstraint("campaign_id", "lead_id", name="uq_campaign_lead"),
        Index("ix_campaign_lead_status", "campaign_id", "queue_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    campaign_id: Mapped[int] = mapped_column(Integer, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False)
    lead_id: Mapped[int] = mapped_column(Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False)
    queue_status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False)  # queued, locked, calling, completed, retry_scheduled, failed, skipped_ineligible, cancelled
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    next_retry_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    locked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    locked_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    campaign: Mapped["Campaign"] = relationship("Campaign", back_populates="campaign_leads")
    lead: Mapped["Lead"] = relationship("Lead", back_populates="campaign_links")


class CallRecord(Base):
    __tablename__ = "call_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lead_id: Mapped[int] = mapped_column(Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True)
    campaign_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True, index=True)
    phone_number: Mapped[str] = mapped_column(String(32), nullable=False, index=True)

    provider_name: Mapped[str] = mapped_column(String(50), default="mock_telephony", nullable=False)
    provider_call_sid: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    is_test_call: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    direction: Mapped[str] = mapped_column(String(20), default="outbound", nullable=False)

    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    answered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    call_status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False, index=True)  # queued, initiated, ringing, in_progress, answered, no_answer, busy, failed, completed
    outcome: Mapped[Optional[str]] = mapped_column(String(40), nullable=True, index=True)
    detected_language: Mapped[str] = mapped_column(String(40), default="Telugu", nullable=False)

    transcript: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    detected_intents: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    sentiment: Mapped[str] = mapped_column(String(20), default="neutral", nullable=False)
    interest_level: Mapped[str] = mapped_column(String(20), default="none", nullable=False)  # high, medium, low, none
    follow_up_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    next_callback_time: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    whatsapp_permission_granted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    recording_consent_granted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    recording_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    recording_retention_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cost_estimate_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    lead: Mapped["Lead"] = relationship("Lead", back_populates="calls")
    campaign: Mapped[Optional["Campaign"]] = relationship("Campaign", back_populates="calls")


class Appointment(Base):
    __tablename__ = "appointments"
    __table_args__ = (
        Index("ix_appointment_slot", "scheduled_date", "scheduled_time", "assigned_staff"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lead_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("leads.id", ondelete="SET NULL"), nullable=True, index=True)
    call_record_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("call_records.id", ondelete="SET NULL"), nullable=True)
    customer_name: Mapped[str] = mapped_column(String(180), nullable=False)
    phone_number: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    appointment_type: Mapped[str] = mapped_column(String(60), nullable=False)
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    scheduled_time: Mapped[str] = mapped_column(String(10), nullable=False)  # HH:MM (24-hour)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="scheduled", nullable=False, index=True)  # scheduled, confirmed, rescheduled, completed, cancelled, no_show
    assigned_staff: Mapped[str] = mapped_column(String(120), default="AIM Counselling Desk", nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    lead: Mapped[Optional["Lead"]] = relationship("Lead", back_populates="appointments")


class KnowledgeBaseItem(Base):
    __tablename__ = "knowledge_base_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # course, service, faq, location, contact, business_info, promotion, timings, fees, availability
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(40), default="English", nullable=False)
    tags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    verified_by_owner: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class IntegrationConfig(Base):
    __tablename__ = "integration_configs"
    __table_args__ = (
        UniqueConstraint("category", "provider_name", name="uq_integration_cat_provider"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # telephony, llm, stt, tts, whatsapp
    provider_name: Mapped[str] = mapped_column(String(64), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active_provider: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_configured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_tested_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_test_status: Mapped[str] = mapped_column(String(40), default="not_configured", nullable=False)  # not_configured, verified, failed
    last_test_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    config_public: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    required_env_vars: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    usage_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class ComplianceSettings(Base):
    __tablename__ = "compliance_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    # Default MUST be TEST_DISABLED until admin completes TRAI/DLT & provider verification
    campaign_mode: Mapped[str] = mapped_column(String(32), default="TEST_DISABLED", nullable=False)  # TEST_DISABLED, TEST_MOCK_ONLY, PRODUCTION_ENABLED
    trai_dlt_entity_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    trai_telemarketer_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    registered_number_series: Mapped[str] = mapped_column(String(32), default="unregistered", nullable=False)  # unregistered, 140_series, 1600_series
    registered_caller_id: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    auto_dialer_declared: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    dnd_scrubbing_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    require_verifiable_consent: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    require_recording_consent: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    recording_retention_days: Mapped[int] = mapped_column(Integer, default=90, nullable=False)
    lead_data_retention_days: Mapped[int] = mapped_column(Integer, default=365, nullable=False)
    permitted_start_hour_ist: Mapped[int] = mapped_column(Integer, default=9, nullable=False)
    permitted_end_hour_ist: Mapped[int] = mapped_column(Integer, default=21, nullable=False)
    max_calls_per_lead_per_week: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    ai_disclosure_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    provider_approval_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_by: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    user_email: Mapped[str] = mapped_column(String(255), default="system", nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    resource_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
