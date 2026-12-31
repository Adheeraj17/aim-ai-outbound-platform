"""Outbound Calling Queue Processor, Duplicate Call Lock Guard, and Retry Engine."""
import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from ai_engine.conversation import ConversationEngine
from database.config import get_settings
from database.models import CallRecord, Campaign, CampaignLead, IntegrationConfig, Lead
from database.session import SessionLocal
from telephony.base import OutboundCallRequest
from telephony.compliance import (
    add_to_dnc_list,
    check_lead_call_eligibility,
    get_compliance_settings,
    get_ist_now,
)
from telephony.registry import get_telephony_provider
from workers.celery_app import celery_app


ACTIVE_CALL_STATUSES = ("queued", "initiated", "ringing", "in_progress")


def has_active_call_for_lead(db: Session, lead_id: int) -> bool:
    """Prevent duplicate concurrent calls to the same lead."""
    active_call = (
        db.query(CallRecord)
        .filter(CallRecord.lead_id == lead_id, CallRecord.call_status.in_(ACTIVE_CALL_STATUSES))
        .first()
    )
    if active_call:
        return True
    active_lock = (
        db.query(CampaignLead)
        .filter(CampaignLead.lead_id == lead_id, CampaignLead.queue_status.in_(("locked", "calling")))
        .first()
    )
    return active_lock is not None


async def initiate_single_outbound_call(
    db: Session,
    lead: Lead,
    campaign: Optional[Campaign] = None,
    campaign_lead: Optional[CampaignLead] = None,
    execution_mode: str = "test_mock",
    provider_override: Optional[str] = None,
    ignore_calling_hours: bool = False,
    worker_id: str = "api-worker",
) -> Dict[str, Any]:
    """Safely validate compliance, acquire duplicate-call lock, and initiate an outbound call."""
    # 1. Duplicate concurrent call prevention
    if has_active_call_for_lead(db, lead.id):
        return {
            "ok": False,
            "error": "duplicate_call_prevented",
            "message": f"Lead #{lead.id} ({lead.phone_number}) already has an active or locked call in progress.",
        }

    # 2. Compliance & eligibility verification
    eligibility = check_lead_call_eligibility(
        db=db,
        lead=lead,
        execution_mode=execution_mode,
        ignore_calling_hours=ignore_calling_hours,
    )
    if not eligibility.eligible:
        if campaign_lead:
            campaign_lead.queue_status = "skipped_ineligible"
            campaign_lead.last_error = "; ".join(eligibility.reasons)
            db.commit()
        return {
            "ok": False,
            "error": "ineligible",
            "reasons": eligibility.reasons,
            "message": "; ".join(eligibility.reasons),
        }

    # 3. Select provider
    settings = get_settings()
    compliance = get_compliance_settings(db)
    if execution_mode == "test_mock":
        provider = get_telephony_provider("mock")
    else:
        active_db_tel = (
            db.query(IntegrationConfig)
            .filter(IntegrationConfig.category == "telephony", IntegrationConfig.is_active_provider.is_(True))
            .first()
        )
        chosen_provider = provider_override or (active_db_tel.provider_name if active_db_tel else None) or settings.TELEPHONY_PROVIDER
        provider = get_telephony_provider(chosen_provider)
        if provider.is_mock:
            return {
                "ok": False,
                "error": "provider_not_configured",
                "message": "Integration Not Configured: Select and configure a real Indian telephony provider (Exotel/Plivo/Twilio) for production mode.",
            }
        if not provider.is_configured():
            return {
                "ok": False,
                "error": "provider_not_configured",
                "message": f"Integration Not Configured: Credentials for '{provider.provider_name}' are missing.",
            }

    # 4. Acquire lock on CampaignLead if part of campaign
    now = datetime.now(timezone.utc)
    if campaign_lead:
        campaign_lead.queue_status = "locked"
        campaign_lead.locked_at = now
        campaign_lead.locked_by = worker_id
        campaign_lead.attempts += 1
        db.commit()

    # 5. Create CallRecord
    conv_engine = ConversationEngine(db)
    opening_turn = conv_engine.create_opening_turn(
        lead=lead,
        language_override=(campaign.language if campaign else None),
        recording_consent_prompt=compliance.require_recording_consent,
    )
    call_record = CallRecord(
        lead_id=lead.id,
        campaign_id=campaign.id if campaign else None,
        phone_number=eligibility.normalized_phone or lead.phone_number,
        provider_name=provider.provider_name,
        is_test_call=provider.is_mock,
        direction="outbound",
        started_at=now,
        call_status="queued",
        detected_language=opening_turn["language"],
        transcript=[opening_turn],
        detected_intents=[],
        recording_consent_granted=False,
    )
    db.add(call_record)
    lead.status = "Calling"
    lead.call_attempts = (lead.call_attempts or 0) + 1
    lead.last_called_at = now
    db.commit()
    db.refresh(call_record)

    # 6. Dispatch via telephony provider adapter
    base_url = settings.TELEPHONY_WEBHOOK_BASE_URL.rstrip("/")
    req = OutboundCallRequest(
        call_record_id=call_record.id,
        to_number=call_record.phone_number,
        from_number=compliance.registered_caller_id,
        webhook_url=f"{base_url}/api/webhooks/{provider.provider_name}/voice?call_record_id={call_record.id}",
        status_callback_url=f"{base_url}/api/webhooks/{provider.provider_name}/status?call_record_id={call_record.id}",
        lead_name=lead.full_name,
        language=call_record.detected_language,
        record_call=False,  # Only enabled after explicit recording consent
    )
    resp = await provider.initiate_call(req)

    if not resp.success:
        call_record.call_status = "failed"
        call_record.outcome = "Failed"
        call_record.ended_at = datetime.now(timezone.utc)
        call_record.summary = f"Call initiation failed: {resp.message}"
        lead.status = "Eligible"
        if campaign_lead:
            if campaign and campaign_lead.attempts < campaign.max_attempts_per_lead:
                campaign_lead.queue_status = "retry_scheduled"
                campaign_lead.next_retry_at = datetime.now(timezone.utc) + timedelta(minutes=campaign.retry_interval_minutes)
            else:
                campaign_lead.queue_status = "failed"
            campaign_lead.last_error = resp.message
            campaign_lead.locked_at = None
            campaign_lead.locked_by = None
        db.commit()
        return {
            "ok": False,
            "error": "provider_failed",
            "call_record_id": call_record.id,
            "message": resp.message,
        }

    call_record.provider_call_sid = resp.provider_call_sid
    call_record.call_status = resp.status
    if resp.status == "in_progress":
        call_record.answered_at = datetime.now(timezone.utc)
    if campaign_lead:
        campaign_lead.queue_status = "calling"
    db.commit()
    db.refresh(call_record)

    return {
        "ok": True,
        "call_record_id": call_record.id,
        "provider_name": resp.provider_name,
        "provider_call_sid": resp.provider_call_sid,
        "is_test_call": resp.is_test_call,
        "status": call_record.call_status,
        "opening_message": opening_turn["text"],
        "message": resp.message,
    }


def finalize_call_and_update_lead(
    db: Session,
    call: CallRecord,
    final_status: Optional[str] = None,
    duration_seconds: Optional[int] = None,
    recording_url: Optional[str] = None,
) -> Dict[str, Any]:
    """Finalize a call record, compute AI summary, update lead status, enforce DNC, and unlock campaign queue."""
    if final_status:
        call.call_status = final_status
    if duration_seconds is not None and duration_seconds >= 0:
        call.duration_seconds = duration_seconds
    if recording_url and call.recording_consent_granted:
        compliance = get_compliance_settings(db)
        call.recording_url = recording_url
        call.recording_retention_until = datetime.now(timezone.utc) + timedelta(days=compliance.recording_retention_days)

    conv = ConversationEngine(db)
    if call.call_status in ("no_answer", "busy", "failed"):
        outcome_map = {"no_answer": "No Answer", "busy": "Busy", "failed": "Failed"}
        call.outcome = outcome_map[call.call_status]
        call.ended_at = datetime.now(timezone.utc)
        call.summary = f"Outbound call ended with status: {call.outcome}."
        summary_data = {
            "outcome": call.outcome,
            "recommended_lead_status": "Eligible",
            "opt_out": False,
            "summary": call.summary,
        }
    else:
        summary_data = conv.finalize_call_summary(call)

    # Update lead status & enforce DNC suppression if opted out
    lead = call.lead
    if lead:
        if summary_data["opt_out"]:
            add_to_dnc_list(
                db=db,
                phone_number=lead.phone_number,
                reason="Customer opted out during AI outbound call",
                source="customer_opt_out",
                lead_id=lead.id,
                created_by="alex_ai_agent",
            )
            # Cancel all pending campaign queue entries for this opted-out lead
            pending_links = (
                db.query(CampaignLead)
                .filter(CampaignLead.lead_id == lead.id, CampaignLead.queue_status.in_(("queued", "retry_scheduled", "locked", "calling")))
                .all()
            )
            for pl in pending_links:
                pl.queue_status = "cancelled"
                pl.last_error = "Cancelled due to customer opt-out (DNC)"
                pl.locked_at = None
                pl.locked_by = None
        else:
            # Never overwrite Confirmed Converted admission automatically
            if not lead.is_admission_confirmed:
                lead.status = summary_data["recommended_lead_status"]

    # Update campaign lead queue state
    if call.campaign_id and lead:
        cl = (
            db.query(CampaignLead)
            .filter(CampaignLead.campaign_id == call.campaign_id, CampaignLead.lead_id == lead.id)
            .first()
        )
        campaign = db.query(Campaign).filter(Campaign.id == call.campaign_id).first()
        if cl and cl.queue_status != "cancelled":
            if call.call_status in ("no_answer", "busy", "failed") and campaign and cl.attempts < campaign.max_attempts_per_lead:
                cl.queue_status = "retry_scheduled"
                cl.next_retry_at = datetime.now(timezone.utc) + timedelta(minutes=campaign.retry_interval_minutes)
            else:
                cl.queue_status = "completed"
            cl.locked_at = None
            cl.locked_by = None

    db.commit()
    return summary_data


async def process_campaign_batch(
    db: Session,
    campaign_id: int,
    ignore_calling_hours: bool = False,
    worker_id: str = "campaign-worker",
) -> Dict[str, Any]:
    """Process eligible queued/retryable leads for a running campaign respecting all concurrency & daily limits."""
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        return {"ok": False, "message": "Campaign not found"}
    if campaign.status != "running":
        return {"ok": False, "message": f"Campaign is '{campaign.status}', not 'running'."}

    # Check campaign calling hours (IST)
    if not ignore_calling_hours:
        ist_hour = get_ist_now().hour
        if ist_hour < campaign.calling_start_hour or ist_hour >= campaign.calling_end_hour:
            return {
                "ok": False,
                "message": f"Outside campaign calling hours ({campaign.calling_start_hour:02d}:00-{campaign.calling_end_hour:02d}:00 IST).",
            }

    # Check daily limit
    day_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    calls_today = (
        db.query(CallRecord)
        .filter(CallRecord.campaign_id == campaign.id, CallRecord.started_at >= day_start)
        .count()
    )
    remaining_daily = max(0, campaign.daily_call_limit - calls_today)
    if remaining_daily == 0:
        return {"ok": True, "dispatched": 0, "message": "Daily campaign call limit reached."}

    # Check active concurrent calls for this campaign
    active_count = (
        db.query(CallRecord)
        .filter(CallRecord.campaign_id == campaign.id, CallRecord.call_status.in_(ACTIVE_CALL_STATUSES))
        .count()
    )
    available_slots = max(0, min(campaign.max_concurrent_calls - active_count, remaining_daily))
    if available_slots == 0:
        return {"ok": True, "dispatched": 0, "message": "Max simultaneous calls reached."}

    now = datetime.now(timezone.utc)
    candidates = (
        db.query(CampaignLead)
        .filter(
            CampaignLead.campaign_id == campaign.id,
            CampaignLead.queue_status.in_(("queued", "retry_scheduled")),
            CampaignLead.attempts < campaign.max_attempts_per_lead,
        )
        .order_by(CampaignLead.id.asc())
        .all()
    )

    dispatched: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []

    for cl in candidates:
        if len(dispatched) >= available_slots:
            break
        if cl.queue_status == "retry_scheduled" and cl.next_retry_at:
            retry_at = cl.next_retry_at if cl.next_retry_at.tzinfo else cl.next_retry_at.replace(tzinfo=timezone.utc)
            if retry_at > now:
                continue

        lead = db.query(Lead).filter(Lead.id == cl.lead_id).first()
        if not lead:
            cl.queue_status = "skipped_ineligible"
            db.commit()
            continue

        result = await initiate_single_outbound_call(
            db=db,
            lead=lead,
            campaign=campaign,
            campaign_lead=cl,
            execution_mode=campaign.execution_mode,
            ignore_calling_hours=ignore_calling_hours,
            worker_id=worker_id,
        )
        if result.get("ok"):
            dispatched.append(result)
        else:
            skipped.append({"lead_id": lead.id, "reason": result.get("message")})

    # Auto-complete campaign if nothing remains queued/retryable/calling
    remaining = (
        db.query(CampaignLead)
        .filter(
            CampaignLead.campaign_id == campaign.id,
            CampaignLead.queue_status.in_(("queued", "retry_scheduled", "locked", "calling")),
        )
        .count()
    )
    if remaining == 0 and campaign.status == "running":
        campaign.status = "completed"
        db.commit()

    return {
        "ok": True,
        "campaign_id": campaign.id,
        "dispatched_count": len(dispatched),
        "dispatched": dispatched,
        "skipped": skipped,
    }


@celery_app.task(name="workers.dialer.dispatch_campaign_task")
def dispatch_campaign_task(campaign_id: int, ignore_calling_hours: bool = False) -> Dict[str, Any]:
    """Celery background task to process a campaign's outbound calling queue."""
    db = SessionLocal()
    try:
        return asyncio.run(
            process_campaign_batch(
                db=db,
                campaign_id=campaign_id,
                ignore_calling_hours=ignore_calling_hours,
                worker_id="celery-worker",
            )
        )
    finally:
        db.close()
