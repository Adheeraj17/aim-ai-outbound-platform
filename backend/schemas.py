"""Pydantic v2 request and response schemas for all API modules."""
from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field


# --- Auth & Users ---
class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4, max_length=128)


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(default="operator", pattern="^(admin|manager|operator|viewer)$")


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    role: Optional[str] = Field(default=None, pattern="^(admin|manager|operator|viewer)$")
    is_active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)


# --- Leads ---
class LeadCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=180)
    phone_number: str = Field(min_length=7, max_length=32)
    email: Optional[str] = None
    customer_type: str = "Student"
    preferred_language: str = "Telugu"
    interested_course: Optional[str] = None
    business_requirements: Optional[str] = None
    lead_source: str = "Manual Entry"
    consent_status: str = "pending"
    consent_timestamp: Optional[datetime] = None
    consent_evidence: Optional[str] = None
    dnd_status: str = "unknown"
    preferred_callback_time: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None


class LeadUpdate(BaseModel):
    full_name: Optional[str] = None
    phone_number: Optional[str] = None
    email: Optional[str] = None
    customer_type: Optional[str] = None
    preferred_language: Optional[str] = None
    interested_course: Optional[str] = None
    business_requirements: Optional[str] = None
    lead_source: Optional[str] = None
    consent_status: Optional[str] = None
    consent_timestamp: Optional[datetime] = None
    consent_evidence: Optional[str] = None
    dnd_status: Optional[str] = None
    preferred_callback_time: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None


class ConsentVerifyRequest(BaseModel):
    consent_evidence: str = Field(min_length=3, max_length=500)
    dnd_status: str = "clear"


class AdmissionConfirmRequest(BaseModel):
    course_enrolled: Optional[str] = None
    verification_note: str = Field(min_length=2, max_length=500)


class DNCAddRequest(BaseModel):
    phone_number: str = Field(min_length=7, max_length=32)
    reason: str = Field(min_length=2, max_length=500)
    source: str = "admin_manual"


# --- Campaigns ---
class CampaignCreate(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    objective: str = Field(min_length=2, max_length=1000)
    segment_type: str = "education"
    target_course: Optional[str] = None
    language: str = "Telugu"
    custom_script_notes: Optional[str] = None
    execution_mode: str = Field(default="test_mock", pattern="^(test_mock|production)$")
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    calling_start_hour: int = Field(default=9, ge=9, le=20)
    calling_end_hour: int = Field(default=21, ge=10, le=21)
    max_concurrent_calls: int = Field(default=2, ge=1, le=50)
    max_attempts_per_lead: int = Field(default=3, ge=1, le=5)
    retry_interval_minutes: int = Field(default=60, ge=5, le=1440)
    daily_call_limit: int = Field(default=100, ge=1, le=10000)
    lead_ids: List[int] = Field(default_factory=list)


class CampaignUpdate(BaseModel):
    name: Optional[str] = None
    objective: Optional[str] = None
    segment_type: Optional[str] = None
    target_course: Optional[str] = None
    language: Optional[str] = None
    custom_script_notes: Optional[str] = None
    execution_mode: Optional[str] = Field(default=None, pattern="^(test_mock|production)$")
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    calling_start_hour: Optional[int] = Field(default=None, ge=9, le=20)
    calling_end_hour: Optional[int] = Field(default=None, ge=10, le=21)
    max_concurrent_calls: Optional[int] = Field(default=None, ge=1, le=50)
    max_attempts_per_lead: Optional[int] = Field(default=None, ge=1, le=5)
    retry_interval_minutes: Optional[int] = Field(default=None, ge=5, le=1440)
    daily_call_limit: Optional[int] = Field(default=None, ge=1, le=10000)


class CampaignLeadsAttach(BaseModel):
    lead_ids: List[int]


# --- Calling ---
class InitiateCallRequest(BaseModel):
    lead_id: int
    campaign_id: Optional[int] = None
    execution_mode: str = Field(default="test_mock", pattern="^(test_mock|production)$")
    provider_override: Optional[str] = None
    ignore_calling_hours: bool = False


class ConversationTurnRequest(BaseModel):
    customer_text: str = Field(min_length=1, max_length=2000)
    interrupted_agent: bool = False


class SilenceEventRequest(BaseModel):
    consecutive_silences: int = Field(default=1, ge=1, le=5)


class CompleteCallRequest(BaseModel):
    final_status: str = "completed"
    duration_seconds: Optional[int] = None
    recording_consent_granted: Optional[bool] = None
    recording_url: Optional[str] = None


class SynthesizeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    language: str = "Telugu"
    voice_id: Optional[str] = None
    speaking_speed: float = Field(default=1.0, ge=0.5, le=1.8)


# --- Appointments ---
class AppointmentCreate(BaseModel):
    lead_id: Optional[int] = None
    call_record_id: Optional[int] = None
    customer_name: str = Field(min_length=2, max_length=180)
    phone_number: str = Field(min_length=7, max_length=32)
    appointment_type: str
    scheduled_date: date
    scheduled_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    duration_minutes: int = Field(default=30, ge=15, le=180)
    assigned_staff: str = "AIM Counselling Desk"
    notes: Optional[str] = None


class AppointmentUpdate(BaseModel):
    appointment_type: Optional[str] = None
    scheduled_date: Optional[date] = None
    scheduled_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    duration_minutes: Optional[int] = Field(default=None, ge=15, le=180)
    status: Optional[str] = None
    assigned_staff: Optional[str] = None
    notes: Optional[str] = None


# --- Knowledge Base ---
class KBItemCreate(BaseModel):
    category: str
    title: str = Field(min_length=2, max_length=200)
    content: str = Field(min_length=3, max_length=5000)
    language: str = "English"
    tags: List[str] = Field(default_factory=list)
    metadata_json: Dict[str, Any] = Field(default_factory=dict)
    is_active: bool = True
    verified_by_owner: bool = True


class KBItemUpdate(BaseModel):
    category: Optional[str] = None
    title: Optional[str] = None
    content: Optional[str] = None
    language: Optional[str] = None
    tags: Optional[List[str]] = None
    metadata_json: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None
    verified_by_owner: Optional[bool] = None


# --- AI Agent Settings ---
class AgentSettingsUpdate(BaseModel):
    name: Optional[str] = None
    organization: Optional[str] = None
    role_description: Optional[str] = None
    primary_system_prompt: Optional[str] = None
    default_language: Optional[str] = None
    voice_provider: Optional[str] = None
    voice_id: Optional[str] = None
    speaking_speed: Optional[float] = Field(default=None, ge=0.5, le=1.8)
    temperature: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    max_tokens: Optional[int] = Field(default=None, ge=50, le=1000)
    interruption_sensitivity: Optional[str] = Field(default=None, pattern="^(low|medium|high)$")
    silence_timeout_seconds: Optional[int] = Field(default=None, ge=3, le=30)
    max_call_duration_seconds: Optional[int] = Field(default=None, ge=60, le=1800)
    enable_auto_language_detection: Optional[bool] = None
    enable_whatsapp_offer: Optional[bool] = None
    enable_recording_consent_prompt: Optional[bool] = None


# --- Compliance Settings ---
class ComplianceSettingsUpdate(BaseModel):
    campaign_mode: Optional[str] = Field(default=None, pattern="^(TEST_DISABLED|TEST_MOCK_ONLY|PRODUCTION_ENABLED)$")
    trai_dlt_entity_id: Optional[str] = None
    trai_telemarketer_id: Optional[str] = None
    registered_number_series: Optional[str] = Field(default=None, pattern="^(unregistered|140_series|1600_series)$")
    registered_caller_id: Optional[str] = None
    auto_dialer_declared: Optional[bool] = None
    dnd_scrubbing_enabled: Optional[bool] = None
    require_verifiable_consent: Optional[bool] = None
    require_recording_consent: Optional[bool] = None
    recording_retention_days: Optional[int] = Field(default=None, ge=7, le=365)
    lead_data_retention_days: Optional[int] = Field(default=None, ge=30, le=1825)
    permitted_start_hour_ist: Optional[int] = Field(default=None, ge=9, le=20)
    permitted_end_hour_ist: Optional[int] = Field(default=None, ge=10, le=21)
    max_calls_per_lead_per_week: Optional[int] = Field(default=None, ge=1, le=7)
    ai_disclosure_required: Optional[bool] = None
    provider_approval_verified: Optional[bool] = None


# --- Integrations ---
class IntegrationUpdateRequest(BaseModel):
    is_active_provider: Optional[bool] = None
    config_public: Optional[Dict[str, Any]] = None
