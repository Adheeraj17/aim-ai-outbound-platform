"""Campaign Management & Outbound Queue Controls (Start, Pause, Resume, Stop, Retry)."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from backend.auth import get_current_user, log_audit, require_roles, sanitize_text
from backend.schemas import CampaignCreate, CampaignLeadsAttach, CampaignUpdate
from database.models import CallRecord, Campaign, CampaignLead, Lead, User
from database.session import get_db
from telephony.compliance import check_lead_call_eligibility, evaluate_production_readiness, get_compliance_settings
from workers.dialer import process_campaign_batch

router = APIRouter(prefix="/api/campaigns", tags=["Campaign Management"])


def _serialize_campaign(c: Campaign, db: Session) -> dict:
    links = db.query(CampaignLead).filter(CampaignLead.campaign_id == c.id).all()
    calls = db.query(CallRecord).filter(CallRecord.campaign_id == c.id).all()
    status_counts = {}
    for l in links:
        status_counts[l.queue_status] = status_counts.get(l.queue_status, 0) + 1
    interested = sum(1 for call in calls if call.outcome in ("Interested", "Visit Requested", "Callback Requested"))
    return {
        "id": c.id,
        "name": c.name,
        "objective": c.objective,
        "segment_type": c.segment_type,
        "target_course": c.target_course,
        "language": c.language,
        "custom_script_notes": c.custom_script_notes,
        "status": c.status,
        "execution_mode": c.execution_mode,
        "start_date": c.start_date.isoformat() if c.start_date else None,
        "end_date": c.end_date.isoformat() if c.end_date else None,
        "calling_start_hour": c.calling_start_hour,
        "calling_end_hour": c.calling_end_hour,
        "max_concurrent_calls": c.max_concurrent_calls,
        "max_attempts_per_lead": c.max_attempts_per_lead,
        "retry_interval_minutes": c.retry_interval_minutes,
        "daily_call_limit": c.daily_call_limit,
        "total_leads": len(links),
        "queue_breakdown": status_counts,
        "calls_placed": len(calls),
        "interested_outcomes": interested,
        "created_by": c.created_by,
        "created_at": c.created_at.isoformat() if c.created_at else None,
    }


@router.get("")
def list_campaigns(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    campaigns = db.query(Campaign).order_by(Campaign.created_at.desc()).all()
    return [_serialize_campaign(c, db) for c in campaigns]


@router.post("", status_code=201)
def create_campaign(
    payload: CampaignCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    if payload.calling_end_hour <= payload.calling_start_hour:
        raise HTTPException(status_code=400, detail="calling_end_hour must be greater than calling_start_hour.")

    campaign = Campaign(
        name=sanitize_text(payload.name, 180) or payload.name,
        objective=sanitize_text(payload.objective, 1000) or payload.objective,
        segment_type=payload.segment_type,
        target_course=sanitize_text(payload.target_course, 120),
        language=payload.language,
        custom_script_notes=sanitize_text(payload.custom_script_notes, 2000),
        execution_mode=payload.execution_mode,
        start_date=payload.start_date,
        end_date=payload.end_date,
        calling_start_hour=payload.calling_start_hour,
        calling_end_hour=payload.calling_end_hour,
        max_concurrent_calls=payload.max_concurrent_calls,
        max_attempts_per_lead=payload.max_attempts_per_lead,
        retry_interval_minutes=payload.retry_interval_minutes,
        daily_call_limit=payload.daily_call_limit,
        status="draft",
        created_by=current_user.email,
    )
    db.add(campaign)
    db.commit()
    db.refresh(campaign)

    attached = 0
    ineligible = 0
    for lid in dict.fromkeys(payload.lead_ids):
        lead = db.query(Lead).filter(Lead.id == lid).first()
        if not lead:
            continue
        elig = check_lead_call_eligibility(db, lead, execution_mode=campaign.execution_mode, ignore_calling_hours=True)
        q_status = "queued" if elig.eligible else "skipped_ineligible"
        if elig.eligible:
            attached += 1
            if lead.status == "Eligible":
                lead.status = "Call Scheduled"
        else:
            ineligible += 1
        db.add(
            CampaignLead(
                campaign_id=campaign.id,
                lead_id=lead.id,
                queue_status=q_status,
                last_error=None if elig.eligible else "; ".join(elig.reasons),
            )
        )
    db.commit()

    log_audit(db, "campaign_created", "campaign", str(campaign.id), {"attached": attached, "ineligible": ineligible}, user=current_user, request=request)
    res = _serialize_campaign(campaign, db)
    res["attached_eligible"] = attached
    res["skipped_ineligible"] = ineligible
    return res


@router.get("/{campaign_id}")
def get_campaign_detail(
    campaign_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    data = _serialize_campaign(campaign, db)
    links = db.query(CampaignLead).filter(CampaignLead.campaign_id == campaign.id).all()
    data["queue"] = [
        {
            "id": cl.id,
            "lead_id": cl.lead_id,
            "lead_name": cl.lead.full_name if cl.lead else "Unknown",
            "phone_number": cl.lead.phone_number if cl.lead else "",
            "lead_status": cl.lead.status if cl.lead else "",
            "consent_status": cl.lead.consent_status if cl.lead else "",
            "queue_status": cl.queue_status,
            "attempts": cl.attempts,
            "next_retry_at": cl.next_retry_at.isoformat() if cl.next_retry_at else None,
            "last_error": cl.last_error,
        }
        for cl in links
    ]
    return data


@router.put("/{campaign_id}")
def update_campaign(
    campaign_id: int,
    payload: CampaignUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(campaign, k, v)
    db.commit()
    db.refresh(campaign)
    log_audit(db, "campaign_updated", "campaign", str(campaign.id), user=current_user, request=request)
    return _serialize_campaign(campaign, db)


@router.post("/{campaign_id}/leads")
def attach_leads_to_campaign(
    campaign_id: int,
    payload: CampaignLeadsAttach,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager", "operator")),
):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    added = 0
    skipped = 0
    for lid in dict.fromkeys(payload.lead_ids):
        exists = db.query(CampaignLead).filter(CampaignLead.campaign_id == campaign_id, CampaignLead.lead_id == lid).first()
        if exists:
            continue
        lead = db.query(Lead).filter(Lead.id == lid).first()
        if not lead:
            continue
        elig = check_lead_call_eligibility(db, lead, execution_mode=campaign.execution_mode, ignore_calling_hours=True)
        q_status = "queued" if elig.eligible else "skipped_ineligible"
        if elig.eligible:
            added += 1
            if lead.status == "Eligible":
                lead.status = "Call Scheduled"
        else:
            skipped += 1
        db.add(
            CampaignLead(
                campaign_id=campaign.id,
                lead_id=lead.id,
                queue_status=q_status,
                last_error=None if elig.eligible else "; ".join(elig.reasons),
            )
        )
    db.commit()
    log_audit(db, "campaign_leads_attached", "campaign", str(campaign.id), {"added": added, "skipped_ineligible": skipped}, user=current_user, request=request)
    return {"added_to_queue": added, "skipped_ineligible": skipped}


@router.post("/{campaign_id}/start")
async def start_campaign(
    campaign_id: int,
    request: Request,
    ignore_calling_hours: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    compliance = get_compliance_settings(db)
    if compliance.campaign_mode == "TEST_DISABLED":
        raise HTTPException(
            status_code=403,
            detail=(
                "Campaign execution is currently blocked because Compliance Mode is TEST_DISABLED. "
                "Go to Compliance & Consent to enable TEST_MOCK_ONLY (for safe dev testing) or complete "
                "TRAI/DLT registration before enabling PRODUCTION_ENABLED."
            ),
        )
    if campaign.execution_mode == "production":
        readiness = evaluate_production_readiness(compliance)
        if not readiness["production_ready"]:
            raise HTTPException(
                status_code=403,
                detail="Production campaign blocked: TRAI/DLT compliance prerequisites are incomplete.",
            )

    campaign.status = "running"
    db.commit()
    log_audit(db, "campaign_started", "campaign", str(campaign.id), {"execution_mode": campaign.execution_mode}, user=current_user, request=request)
    dispatch_result = await process_campaign_batch(db, campaign.id, ignore_calling_hours=ignore_calling_hours)
    return {"campaign": _serialize_campaign(campaign, db), "dispatch": dispatch_result}


@router.post("/{campaign_id}/pause")
def pause_campaign(
    campaign_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    campaign.status = "paused"
    db.commit()
    log_audit(db, "campaign_paused", "campaign", str(campaign.id), user=current_user, request=request)
    return _serialize_campaign(campaign, db)


@router.post("/{campaign_id}/resume")
async def resume_campaign(
    campaign_id: int,
    request: Request,
    ignore_calling_hours: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    if campaign.status not in ("paused", "draft"):
        raise HTTPException(status_code=400, detail=f"Cannot resume campaign in '{campaign.status}' state.")
    campaign.status = "running"
    db.commit()
    log_audit(db, "campaign_resumed", "campaign", str(campaign.id), user=current_user, request=request)
    dispatch_result = await process_campaign_batch(db, campaign.id, ignore_calling_hours=ignore_calling_hours)
    return {"campaign": _serialize_campaign(campaign, db), "dispatch": dispatch_result}


@router.post("/{campaign_id}/stop")
def stop_campaign(
    campaign_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    campaign.status = "stopped"
    queued = db.query(CampaignLead).filter(
        CampaignLead.campaign_id == campaign_id,
        CampaignLead.queue_status.in_(("queued", "retry_scheduled")),
    ).all()
    for cl in queued:
        cl.queue_status = "cancelled"
    db.commit()
    log_audit(db, "campaign_stopped", "campaign", str(campaign.id), user=current_user, request=request)
    return _serialize_campaign(campaign, db)


@router.post("/{campaign_id}/retry-failed")
async def retry_failed_leads(
    campaign_id: int,
    request: Request,
    ignore_calling_hours: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    retryable = (
        db.query(CampaignLead)
        .filter(
            CampaignLead.campaign_id == campaign_id,
            CampaignLead.queue_status.in_(("failed", "retry_scheduled")),
            CampaignLead.attempts < campaign.max_attempts_per_lead,
        )
        .all()
    )
    requeued = 0
    for cl in retryable:
        lead = db.query(Lead).filter(Lead.id == cl.lead_id).first()
        if not lead:
            continue
        elig = check_lead_call_eligibility(db, lead, execution_mode=campaign.execution_mode, ignore_calling_hours=True)
        if elig.eligible:
            cl.queue_status = "queued"
            cl.next_retry_at = datetime.now(timezone.utc)
            cl.last_error = None
            requeued += 1
        else:
            cl.queue_status = "skipped_ineligible"
            cl.last_error = "; ".join(elig.reasons)
    db.commit()
    log_audit(db, "campaign_retry_failed", "campaign", str(campaign.id), {"requeued": requeued}, user=current_user, request=request)

    dispatch_result = None
    if campaign.status == "running" and requeued > 0:
        dispatch_result = await process_campaign_batch(db, campaign.id, ignore_calling_hours=ignore_calling_hours)

    return {"requeued": requeued, "dispatch": dispatch_result}


@router.delete("/{campaign_id}")
def delete_campaign(
    campaign_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    db.delete(campaign)
    db.commit()
    log_audit(db, "campaign_deleted", "campaign", str(campaign_id), user=current_user, request=request)
    return {"deleted": True, "id": campaign_id}
