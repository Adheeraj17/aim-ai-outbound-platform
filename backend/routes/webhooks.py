"""Telephony Provider Webhooks (Exotel, Plivo, Twilio, and Mock Telephony)."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ai_engine.conversation import ConversationEngine
from database.models import CallRecord
from database.session import get_db
from telephony.registry import get_telephony_provider
from workers.dialer import finalize_call_and_update_lead

router = APIRouter(prefix="/api/webhooks", tags=["Telephony Webhooks"])


@router.post("/{provider_name}/voice")
async def telephony_voice_webhook(
    provider_name: str,
    request: Request,
    db: Session = Depends(get_db),
):
    provider = get_telephony_provider(provider_name)
    raw_body = await request.body()

    if not provider.is_mock:
        if not provider.verify_webhook_signature(raw_body, dict(request.headers), str(request.url)):
            raise HTTPException(status_code=401, detail="Invalid telephony webhook signature.")

    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        payload = await request.json()
    else:
        form = await request.form()
        payload = dict(form)

    event = provider.parse_webhook_event(payload)
    call_record_id = request.query_params.get("call_record_id") or event.get("call_record_id")
    call = None
    if call_record_id:
        call = db.query(CallRecord).filter(CallRecord.id == int(call_record_id)).first()
    elif event.get("provider_call_sid"):
        call = db.query(CallRecord).filter(CallRecord.provider_call_sid == event["provider_call_sid"]).first()

    if not call:
        raise HTTPException(status_code=404, detail="Matching call record not found.")

    if event.get("customer_speech"):
        engine = ConversationEngine(db)
        reply = await engine.process_customer_turn(
            call=call,
            customer_text=str(event["customer_speech"]),
            interrupted_agent=bool(event.get("interrupted", False)),
        )
        if reply["should_end_call"]:
            summary = finalize_call_and_update_lead(db, call, final_status="completed")
            return {"action": "hangup", "say": reply["reply_text"], "language": reply["detected_language"], "summary": summary}
        return {"action": "gather", "say": reply["reply_text"], "language": reply["detected_language"], "nlu": reply["nlu"]}

    # Initial greeting if no customer speech yet
    opening = (call.transcript[0]["text"] if call.transcript else "Hello from AIM COMPUTERS.")
    return {"action": "gather", "say": opening, "language": call.detected_language}


@router.post("/{provider_name}/status")
async def telephony_status_webhook(
    provider_name: str,
    request: Request,
    db: Session = Depends(get_db),
):
    provider = get_telephony_provider(provider_name)
    raw_body = await request.body()

    if not provider.is_mock:
        if not provider.verify_webhook_signature(raw_body, dict(request.headers), str(request.url)):
            raise HTTPException(status_code=401, detail="Invalid telephony webhook signature.")

    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        payload = await request.json()
    else:
        form = await request.form()
        payload = dict(form)

    event = provider.parse_webhook_event(payload)
    call_record_id = request.query_params.get("call_record_id") or event.get("call_record_id")
    call = None
    if call_record_id:
        call = db.query(CallRecord).filter(CallRecord.id == int(call_record_id)).first()
    elif event.get("provider_call_sid"):
        call = db.query(CallRecord).filter(CallRecord.provider_call_sid == event["provider_call_sid"]).first()

    if not call:
        raise HTTPException(status_code=404, detail="Matching call record not found.")

    status_val = event.get("call_status") or "completed"
    if status_val in ("completed", "no_answer", "busy", "failed"):
        summary = finalize_call_and_update_lead(
            db=db,
            call=call,
            final_status=status_val,
            duration_seconds=event.get("duration_seconds"),
            recording_url=event.get("recording_url"),
        )
        return {"received": True, "call_id": call.id, "finalized": True, "summary": summary}

    call.call_status = status_val
    db.commit()
    return {"received": True, "call_id": call.id, "call_status": call.call_status}
