"""Indian TRAI/DoT Compliance Settings, Readiness Checklist, and Permanent DNC List."""
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend.auth import get_current_user, log_audit, require_roles
from backend.schemas import ComplianceSettingsUpdate, DNCAddRequest
from database.models import CallRecord, ComplianceSettings, DoNotCallEntry, User
from database.session import get_db
from telephony.compliance import add_to_dnc_list, evaluate_production_readiness, get_compliance_settings

router = APIRouter(prefix="/api/compliance", tags=["Indian Telecom Compliance & Consent"])


def _serialize_compliance(c: ComplianceSettings) -> dict:
    return {
        "id": c.id,
        "campaign_mode": c.campaign_mode,
        "trai_dlt_entity_id": c.trai_dlt_entity_id,
        "trai_telemarketer_id": c.trai_telemarketer_id,
        "registered_number_series": c.registered_number_series,
        "registered_caller_id": c.registered_caller_id,
        "auto_dialer_declared": c.auto_dialer_declared,
        "dnd_scrubbing_enabled": c.dnd_scrubbing_enabled,
        "require_verifiable_consent": c.require_verifiable_consent,
        "require_recording_consent": c.require_recording_consent,
        "recording_retention_days": c.recording_retention_days,
        "lead_data_retention_days": c.lead_data_retention_days,
        "permitted_start_hour_ist": c.permitted_start_hour_ist,
        "permitted_end_hour_ist": c.permitted_end_hour_ist,
        "max_calls_per_lead_per_week": c.max_calls_per_lead_per_week,
        "ai_disclosure_required": c.ai_disclosure_required,
        "provider_approval_verified": c.provider_approval_verified,
        "updated_by": c.updated_by,
        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
        "readiness": evaluate_production_readiness(c),
    }


@router.get("/settings")
def get_settings_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _serialize_compliance(get_compliance_settings(db))


@router.put("/settings")
def update_compliance_settings(
    payload: ComplianceSettingsUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    cfg = get_compliance_settings(db)
    data = payload.model_dump(exclude_unset=True)

    # Apply non-mode updates first so readiness check reflects latest inputs
    requested_mode = data.pop("campaign_mode", None)
    for k, v in data.items():
        setattr(cfg, k, v)

    if requested_mode == "PRODUCTION_ENABLED":
        readiness = evaluate_production_readiness(cfg)
        if not readiness["all_prerequisites_passed"]:
            db.rollback()
            failed = [c["label"] for c in readiness["checks"] if not c["passed"]]
            raise HTTPException(
                status_code=400,
                detail=f"Cannot enable PRODUCTION_ENABLED mode until all TRAI/DLT prerequisites pass. Missing: {', '.join(failed)}",
            )
        cfg.campaign_mode = "PRODUCTION_ENABLED"
    elif requested_mode:
        cfg.campaign_mode = requested_mode

    cfg.updated_by = current_user.email
    db.commit()
    db.refresh(cfg)
    log_audit(db, "compliance_settings_updated", "compliance_settings", str(cfg.id), {"campaign_mode": cfg.campaign_mode}, user=current_user, request=request)
    return _serialize_compliance(cfg)


@router.get("/dnc")
def list_dnc(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    entries = db.query(DoNotCallEntry).order_by(DoNotCallEntry.created_at.desc()).all()
    return [
        {
            "id": e.id,
            "phone_number": e.phone_number,
            "reason": e.reason,
            "source": e.source,
            "lead_id": e.lead_id,
            "created_by": e.created_by,
            "created_at": e.created_at.isoformat() if e.created_at else None,
        }
        for e in entries
    ]


@router.post("/dnc", status_code=201)
def add_dnc(
    payload: DNCAddRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager", "operator")),
):
    entry = add_to_dnc_list(
        db=db,
        phone_number=payload.phone_number,
        reason=payload.reason,
        source=payload.source,
        created_by=current_user.email,
    )
    log_audit(db, "dnc_entry_added", "do_not_call", str(entry.id), {"phone": entry.phone_number}, user=current_user, request=request)
    return {
        "id": entry.id,
        "phone_number": entry.phone_number,
        "reason": entry.reason,
        "source": entry.source,
        "created_by": entry.created_by,
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
    }


@router.post("/retention-cleanup")
def run_retention_cleanup(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    """Purge expired call recording URLs per configured recording retention policy."""
    cfg = get_compliance_settings(db)
    cutoff = datetime.now(timezone.utc) - timedelta(days=cfg.recording_retention_days)
    expired = (
        db.query(CallRecord)
        .filter(CallRecord.recording_url.isnot(None), CallRecord.started_at < cutoff)
        .all()
    )
    purged = 0
    for c in expired:
        c.recording_url = None
        purged += 1
    db.commit()
    log_audit(db, "retention_cleanup_executed", "compliance", details={"recordings_purged": purged}, user=current_user, request=request)
    return {"recordings_purged": purged, "retention_days": cfg.recording_retention_days}
