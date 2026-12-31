"""Telephony, LLM, STT, TTS, and WhatsApp Integration Management & Connectivity Tests."""
from datetime import datetime, timezone
import os
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ai_engine.llm_providers import get_llm_provider
from ai_engine.stt_providers import get_stt_provider
from ai_engine.tts_providers import get_tts_provider
from backend.auth import get_current_user, log_audit, require_roles
from backend.schemas import IntegrationUpdateRequest
from database.config import get_settings
from database.models import IntegrationConfig, User
from database.session import get_db
from telephony.registry import get_telephony_provider
from telephony.whatsapp import get_whatsapp_provider

router = APIRouter(prefix="/api/integrations", tags=["Provider Integrations"])


def _check_env_vars_present(env_vars: list[str]) -> tuple[bool, list[str]]:
    settings = get_settings()
    missing = []
    for var in env_vars:
        val = getattr(settings, var, "") or os.getenv(var, "")
        if not str(val).strip():
            missing.append(var)
    return len(missing) == 0, missing


def _serialize(item: IntegrationConfig) -> dict:
    is_mock = item.provider_name == "mock"
    env_ok, missing_vars = (True, []) if is_mock else _check_env_vars_present(item.required_env_vars or [])
    status_label = "Mock / Test Mode Ready" if is_mock else ("Configured" if env_ok else "Integration Not Configured")
    return {
        "id": item.id,
        "category": item.category,
        "provider_name": item.provider_name,
        "display_name": item.display_name,
        "is_active_provider": item.is_active_provider,
        "is_configured": env_ok,
        "status_label": status_label,
        "missing_env_vars": missing_vars,
        "required_env_vars": item.required_env_vars or [],
        "is_verified": item.is_verified if env_ok else False,
        "last_tested_at": item.last_tested_at.isoformat() if item.last_tested_at else None,
        "last_test_status": "verified" if is_mock else (item.last_test_status if env_ok else "not_configured"),
        "last_test_message": item.last_test_message if env_ok else f"Integration Not Configured: Missing env vars {', '.join(missing_vars)}",
        "config_public": item.config_public or {},
        "usage_count": item.usage_count,
        "estimated_cost_usd": item.estimated_cost_usd,
    }


@router.get("")
def list_integrations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = db.query(IntegrationConfig).order_by(IntegrationConfig.category.asc(), IntegrationConfig.id.asc()).all()
    return [_serialize(i) for i in items]


@router.put("/{integration_id}")
def update_integration(
    integration_id: int,
    payload: IntegrationUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    item = db.query(IntegrationConfig).filter(IntegrationConfig.id == integration_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Integration not found.")

    if payload.is_active_provider is True:
        # Deactivate sibling providers in same category
        siblings = db.query(IntegrationConfig).filter(IntegrationConfig.category == item.category).all()
        for s in siblings:
            s.is_active_provider = (s.id == item.id)

    if payload.config_public is not None:
        merged = dict(item.config_public or {})
        # Never allow raw secrets in public config
        for k, v in payload.config_public.items():
            if not any(secret_w in k.lower() for secret_w in ("key", "token", "secret", "password")):
                merged[k] = v
        item.config_public = merged

    db.commit()
    db.refresh(item)
    log_audit(db, "integration_updated", "integration", str(item.id), {"provider": item.provider_name, "active": item.is_active_provider}, user=current_user, request=request)
    return _serialize(item)


@router.post("/{integration_id}/test")
async def test_integration_connectivity(
    integration_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    item = db.query(IntegrationConfig).filter(IntegrationConfig.id == integration_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Integration not found.")

    if item.category == "telephony":
        provider = get_telephony_provider(item.provider_name)
    elif item.category == "llm":
        provider = get_llm_provider(item.provider_name)
    elif item.category == "stt":
        provider = get_stt_provider(item.provider_name)
    elif item.category == "tts":
        provider = get_tts_provider(item.provider_name)
    elif item.category == "whatsapp":
        provider = get_whatsapp_provider(item.provider_name)
    else:
        raise HTTPException(status_code=400, detail="Unsupported integration category.")

    result = await provider.test_connection()
    item.last_tested_at = datetime.now(timezone.utc)
    item.last_test_status = result.get("status", "failed")
    item.last_test_message = result.get("message", "")
    item.is_verified = bool(result.get("ok"))
    item.is_configured = provider.is_configured()
    db.commit()
    db.refresh(item)

    log_audit(db, "integration_tested", "integration", str(item.id), {"provider": item.provider_name, "status": item.last_test_status}, user=current_user, request=request)
    return {"test_result": result, "integration": _serialize(item)}
