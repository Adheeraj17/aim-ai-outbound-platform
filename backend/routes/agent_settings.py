"""AI Agent (Alex) Configuration endpoints."""
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from ai_engine.prompts import ALEX_SYSTEM_PROMPT
from backend.auth import get_current_user, log_audit, require_roles
from backend.schemas import AgentSettingsUpdate
from database.models import AIAgentConfig, User
from database.session import get_db

router = APIRouter(prefix="/api/agent-settings", tags=["AI Agent Settings"])


def _get_or_create_agent_config(db: Session) -> AIAgentConfig:
    cfg = db.query(AIAgentConfig).first()
    if not cfg:
        cfg = AIAgentConfig(name="Alex", organization="AIM COMPUTERS", primary_system_prompt=ALEX_SYSTEM_PROMPT)
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return cfg


def _serialize(cfg: AIAgentConfig) -> dict:
    return {
        "id": cfg.id,
        "name": cfg.name,
        "organization": cfg.organization,
        "role_description": cfg.role_description,
        "primary_system_prompt": cfg.primary_system_prompt,
        "default_language": cfg.default_language,
        "voice_provider": cfg.voice_provider,
        "voice_id": cfg.voice_id,
        "speaking_speed": cfg.speaking_speed,
        "temperature": cfg.temperature,
        "max_tokens": cfg.max_tokens,
        "interruption_sensitivity": cfg.interruption_sensitivity,
        "silence_timeout_seconds": cfg.silence_timeout_seconds,
        "max_call_duration_seconds": cfg.max_call_duration_seconds,
        "enable_auto_language_detection": cfg.enable_auto_language_detection,
        "enable_whatsapp_offer": cfg.enable_whatsapp_offer,
        "enable_recording_consent_prompt": cfg.enable_recording_consent_prompt,
        "updated_at": cfg.updated_at.isoformat() if cfg.updated_at else None,
    }


@router.get("")
def get_agent_settings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _serialize(_get_or_create_agent_config(db))


@router.put("")
def update_agent_settings(
    payload: AgentSettingsUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    cfg = _get_or_create_agent_config(db)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(cfg, k, v)
    db.commit()
    db.refresh(cfg)
    log_audit(db, "agent_settings_updated", "ai_agent_config", str(cfg.id), user=current_user, request=request)
    return _serialize(cfg)


@router.post("/reset-prompt")
def reset_default_prompt(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    cfg = _get_or_create_agent_config(db)
    cfg.primary_system_prompt = ALEX_SYSTEM_PROMPT
    db.commit()
    db.refresh(cfg)
    log_audit(db, "agent_prompt_reset", "ai_agent_config", str(cfg.id), user=current_user, request=request)
    return _serialize(cfg)
