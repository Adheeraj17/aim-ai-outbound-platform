"""Call History, Transcript Viewer, Permitted Recordings, and Report Exports."""
import csv
import io
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
import openpyxl
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from database.models import CallRecord, Lead, User
from database.session import get_db

router = APIRouter(prefix="/api/calls", tags=["Call History & Recordings"])


def _serialize_call(c: CallRecord, include_transcript: bool = False) -> dict:
    data = {
        "id": c.id,
        "lead_id": c.lead_id,
        "lead_name": c.lead.full_name if c.lead else c.phone_number,
        "campaign_id": c.campaign_id,
        "campaign_name": c.campaign.name if c.campaign else None,
        "phone_number": c.phone_number,
        "provider_name": c.provider_name,
        "provider_call_sid": c.provider_call_sid,
        "is_test_call": c.is_test_call,
        "started_at": c.started_at.isoformat() if c.started_at else None,
        "answered_at": c.answered_at.isoformat() if c.answered_at else None,
        "ended_at": c.ended_at.isoformat() if c.ended_at else None,
        "duration_seconds": c.duration_seconds,
        "call_status": c.call_status,
        "outcome": c.outcome,
        "detected_language": c.detected_language,
        "summary": c.summary,
        "detected_intents": c.detected_intents or [],
        "sentiment": c.sentiment,
        "interest_level": c.interest_level,
        "follow_up_required": c.follow_up_required,
        "callback_required": c.outcome == "Callback Requested" or "wants_callback" in (c.detected_intents or []) or "busy" in (c.detected_intents or []),
        "consultation_required": c.outcome == "Visit Requested" or "wants_consultation" in (c.detected_intents or []),
        "next_callback_time": c.next_callback_time,
        "whatsapp_permission_granted": c.whatsapp_permission_granted,
        "recording_consent_granted": c.recording_consent_granted,
        "recording_url": c.recording_url if c.recording_consent_granted else None,
        "recording_retention_until": c.recording_retention_until.isoformat() if c.recording_retention_until else None,
        "turn_count": len(c.transcript or []),
    }
    if include_transcript:
        data["transcript"] = c.transcript or []
    return data


@router.get("")
def list_calls(
    search: Optional[str] = None,
    outcome: Optional[str] = None,
    language: Optional[str] = None,
    campaign_id: Optional[int] = None,
    is_test_call: Optional[bool] = None,
    skip: int = 0,
    limit: int = Query(default=100, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(CallRecord).outerjoin(Lead, CallRecord.lead_id == Lead.id)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(or_(CallRecord.phone_number.ilike(term), Lead.full_name.ilike(term), CallRecord.summary.ilike(term)))
    if outcome:
        q = q.filter(CallRecord.outcome == outcome)
    if language:
        q = q.filter(CallRecord.detected_language == language)
    if campaign_id:
        q = q.filter(CallRecord.campaign_id == campaign_id)
    if is_test_call is not None:
        q = q.filter(CallRecord.is_test_call.is_(is_test_call))

    total = q.count()
    items = q.order_by(CallRecord.started_at.desc()).offset(skip).limit(limit).all()
    return {"total": total, "items": [_serialize_call(c, include_transcript=False) for c in items]}


@router.get("/export")
def export_calls(
    format: str = Query(default="csv", pattern="^(csv|xlsx)$"),
    outcome: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(CallRecord)
    if outcome:
        q = q.filter(CallRecord.outcome == outcome)
    calls = q.order_by(CallRecord.started_at.desc()).all()

    headers = [
        "Call ID", "Lead Name", "Phone Number", "Campaign", "Mode", "Start Time", "End Time",
        "Duration (s)", "Status", "Outcome", "Language", "Interest Level", "Sentiment",
        "Follow-up Required", "Next Callback", "Summary",
    ]
    rows = [
        [
            c.id,
            c.lead.full_name if c.lead else "",
            c.phone_number,
            c.campaign.name if c.campaign else "Direct",
            "TEST" if c.is_test_call else "PRODUCTION",
            c.started_at.isoformat() if c.started_at else "",
            c.ended_at.isoformat() if c.ended_at else "",
            c.duration_seconds,
            c.call_status,
            c.outcome or "",
            c.detected_language,
            c.interest_level,
            c.sentiment,
            "Yes" if c.follow_up_required else "No",
            c.next_callback_time or "",
            c.summary or "",
        ]
        for c in calls
    ]

    if format == "xlsx":
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Call History"
        ws.append(headers)
        for r in rows:
            ws.append(r)
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=aim_call_history.xlsx"},
        )

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(headers)
    writer.writerows(rows)
    return StreamingResponse(
        iter([out.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=aim_call_history.csv"},
    )


@router.get("/{call_id}")
def get_call_detail(
    call_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    call = db.query(CallRecord).filter(CallRecord.id == call_id).first()
    if not call:
        raise HTTPException(status_code=404, detail="Call record not found.")
    return _serialize_call(call, include_transcript=True)
