"""Dashboard Overview KPIs and Trends — 100% derived from live database records."""
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from database.models import Appointment, CallRecord, Campaign, DoNotCallEntry, Lead, User
from database.session import get_db

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard Overview"])

ANSWERED_OUTCOMES = {
    "Answered", "Interested", "Not Interested", "Callback Requested",
    "Visit Requested", "Wrong Number", "Opted Out",
}
SUCCESSFUL_OUTCOMES = {"Interested", "Callback Requested", "Visit Requested"}


@router.get("/overview")
def get_overview(
    period: str = Query(default="daily", pattern="^(daily|weekly|monthly)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    leads = db.query(Lead).all()
    calls = db.query(CallRecord).all()
    appointments = db.query(Appointment).all()
    dnc_count = db.query(DoNotCallEntry).count()
    active_campaigns = db.query(Campaign).filter(Campaign.status == "running").count()

    total_leads = len(leads)
    consent_verified_leads = sum(1 for l in leads if l.consent_status == "verified")
    eligible_leads = sum(
        1 for l in leads
        if l.consent_status == "verified"
        and l.status not in ("Do Not Call", "Invalid Number", "Not Interested", "Converted")
        and l.dnd_status != "registered_dnd"
    )
    interested_customers = sum(1 for l in leads if l.status in ("Interested", "Visit Scheduled", "Converted"))
    admissions_confirmed = sum(1 for l in leads if l.is_admission_confirmed)
    software_enquiries = sum(
        1 for l in leads
        if l.customer_type == "Business Owner" or (l.business_requirements and l.business_requirements.strip())
    )

    calls_attempted = len(calls)
    calls_answered = sum(
        1 for c in calls
        if c.call_status in ("answered", "completed", "in_progress") or (c.outcome in ANSWERED_OUTCOMES)
    )
    successful_conversations = sum(1 for c in calls if c.outcome in SUCCESSFUL_OUTCOMES)
    callback_requests = sum(
        1 for c in calls if c.outcome == "Callback Requested"
    ) + sum(1 for a in appointments if a.appointment_type == "Callback" and a.status != "cancelled")
    # Deduplicate callback count cleanly by taking max of call-derived vs appointment/lead-derived
    callback_leads = sum(1 for l in leads if l.status == "Callback Requested")
    callback_requests = max(callback_leads, sum(1 for c in calls if c.outcome == "Callback Requested"))

    institute_visit_bookings = sum(
        1 for a in appointments
        if a.appointment_type in ("Institute Visit", "Course Counselling", "Course Admission Discussion", "Software Consultation")
        and a.status != "cancelled"
    )
    consultation_calls = sum(
        1 for c in calls
        if c.outcome == "Visit Requested" or "wants_consultation" in (c.detected_intents or [])
    )
    consultation_requests = max(institute_visit_bookings, consultation_calls)

    durations = [c.duration_seconds for c in calls if (c.duration_seconds or 0) > 0]
    avg_call_duration = round(sum(durations) / len(durations), 1) if durations else 0.0
    call_success_rate = round((successful_conversations / calls_attempted) * 100, 1) if calls_attempted > 0 else 0.0
    conversion_rate = round((admissions_confirmed / total_leads) * 100, 1) if total_leads > 0 else 0.0

    # Time-series chart buckets
    now = datetime.now(timezone.utc)
    if period == "daily":
        buckets = [(now - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(13, -1, -1)]
        def bucket_fn(dt: datetime) -> str:
            return dt.strftime("%Y-%m-%d")
    elif period == "weekly":
        buckets = []
        for i in range(7, -1, -1):
            d = now - timedelta(weeks=i)
            buckets.append(f"{d.year}-W{d.isocalendar()[1]:02d}")
        def bucket_fn(dt: datetime) -> str:
            return f"{dt.year}-W{dt.isocalendar()[1]:02d}"
    else:
        buckets = []
        y, m = now.year, now.month
        for _ in range(6):
            buckets.insert(0, f"{y:04d}-{m:02d}")
            m -= 1
            if m == 0:
                m = 12
                y -= 1
        def bucket_fn(dt: datetime) -> str:
            return dt.strftime("%Y-%m")

    series_map = {
        b: {"period": b, "calls": 0, "answered": 0, "interested": 0, "leads_added": 0}
        for b in buckets
    }

    for c in calls:
        if c.started_at:
            key = bucket_fn(c.started_at)
            if key in series_map:
                series_map[key]["calls"] += 1
                if c.outcome in ANSWERED_OUTCOMES or c.call_status in ("answered", "completed"):
                    series_map[key]["answered"] += 1
                if c.outcome in SUCCESSFUL_OUTCOMES:
                    series_map[key]["interested"] += 1

    for l in leads:
        if l.created_at:
            key = bucket_fn(l.created_at)
            if key in series_map:
                series_map[key]["leads_added"] += 1

    # Recent calls for activity feed
    recent_calls = db.query(CallRecord).order_by(CallRecord.started_at.desc()).limit(6).all()

    return {
        "metrics": {
            "total_leads": total_leads,
            "eligible_leads": eligible_leads,
            "consent_verified_leads": consent_verified_leads,
            "calls_attempted": calls_attempted,
            "calls_answered": calls_answered,
            "successful_conversations": successful_conversations,
            "interested_customers": interested_customers,
            "callback_requests": callback_requests,
            "consultation_requests": consultation_requests,
            "institute_visit_bookings": institute_visit_bookings,
            "admissions_confirmed": admissions_confirmed,
            "software_enquiries": software_enquiries,
            "conversion_rate": conversion_rate,
            "avg_call_duration": avg_call_duration,
            "call_success_rate": call_success_rate,
            "dnc_suppressed_count": dnc_count,
            "active_campaigns": active_campaigns,
        },
        "trends": [series_map[b] for b in buckets],
        "recent_calls": [
            {
                "id": c.id,
                "lead_id": c.lead_id,
                "lead_name": c.lead.full_name if c.lead else c.phone_number,
                "phone_number": c.phone_number,
                "outcome": c.outcome or c.call_status,
                "detected_language": c.detected_language,
                "duration_seconds": c.duration_seconds,
                "is_test_call": c.is_test_call,
                "started_at": c.started_at.isoformat() if c.started_at else None,
            }
            for c in recent_calls
        ],
    }
