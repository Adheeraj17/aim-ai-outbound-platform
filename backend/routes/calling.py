"""AI Calling Workbench: Initiate Call, Live Conversation Turns, WebSocket Voice Stream, STT/TTS, Opt-in WhatsApp."""
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from ai_engine.conversation import ConversationEngine
from ai_engine.stt_providers import get_stt_provider
from ai_engine.tts_providers import get_tts_provider
from backend.auth import get_current_user, log_audit, require_roles
from backend.schemas import (
    CompleteCallRequest,
    ConversationTurnRequest,
    InitiateCallRequest,
    SilenceEventRequest,
    SynthesizeRequest,
)
from database.models import CallRecord, Campaign, Lead, User
from database.session import SessionLocal, get_db
from telephony.compliance import get_compliance_settings
from telephony.whatsapp import get_whatsapp_provider
from workers.dialer import ACTIVE_CALL_STATUSES, finalize_call_and_update_lead, initiate_single_outbound_call

router = APIRouter(prefix="/api/calling", tags=["AI Outbound Calling Engine"])


@router.get("/active")
def get_active_calls(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    active = (
        db.query(CallRecord)
        .filter(CallRecord.call_status.in_(ACTIVE_CALL_STATUSES))
        .order_by(CallRecord.started_at.desc())
        .all()
    )
    return [
        {
            "id": c.id,
            "lead_id": c.lead_id,
            "lead_name": c.lead.full_name if c.lead else c.phone_number,
            "phone_number": c.phone_number,
            "provider_name": c.provider_name,
            "provider_call_sid": c.provider_call_sid,
            "is_test_call": c.is_test_call,
            "call_status": c.call_status,
            "detected_language": c.detected_language,
            "transcript": c.transcript,
            "started_at": c.started_at.isoformat() if c.started_at else None,
        }
        for c in active
    ]


@router.post("/initiate")
async def initiate_call(
    payload: InitiateCallRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager", "operator")),
):
    lead = db.query(Lead).filter(Lead.id == payload.lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")

    compliance = get_compliance_settings(db)
    if compliance.campaign_mode == "TEST_DISABLED" and payload.execution_mode == "production":
        raise HTTPException(
            status_code=403,
            detail="Production calling is disabled (Compliance Mode = TEST_DISABLED). Complete TRAI/DLT setup first.",
        )

    campaign = db.query(Campaign).filter(Campaign.id == payload.campaign_id).first() if payload.campaign_id else None
    result = await initiate_single_outbound_call(
        db=db,
        lead=lead,
        campaign=campaign,
        execution_mode=payload.execution_mode,
        provider_override=payload.provider_override,
        ignore_calling_hours=payload.ignore_calling_hours,
        worker_id=f"user-{current_user.id}",
    )
    if not result.get("ok"):
        status_code = 409 if result.get("error") == "duplicate_call_prevented" else 400
        raise HTTPException(status_code=status_code, detail=result.get("message", "Unable to initiate call."))

    log_audit(
        db,
        "outbound_call_initiated",
        "call_record",
        str(result["call_record_id"]),
        {"lead_id": lead.id, "is_test_call": result["is_test_call"], "provider": result["provider_name"]},
        user=current_user,
        request=request,
    )
    return result


@router.post("/{call_id}/turn")
async def send_customer_turn(
    call_id: int,
    payload: ConversationTurnRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager", "operator")),
):
    call = db.query(CallRecord).filter(CallRecord.id == call_id).first()
    if not call:
        raise HTTPException(status_code=404, detail="Call record not found.")

    custom_notes = call.campaign.custom_script_notes if call.campaign else None
    engine = ConversationEngine(db)
    turn_result = await engine.process_customer_turn(
        call=call,
        customer_text=payload.customer_text,
        interrupted_agent=payload.interrupted_agent,
        custom_script_notes=custom_notes,
    )
    if turn_result["should_end_call"]:
        summary = finalize_call_and_update_lead(db, call, final_status="completed")
        turn_result["final_summary"] = summary
    return turn_result


@router.post("/{call_id}/silence")
def send_silence_event(
    call_id: int,
    payload: SilenceEventRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager", "operator")),
):
    call = db.query(CallRecord).filter(CallRecord.id == call_id).first()
    if not call:
        raise HTTPException(status_code=404, detail="Call record not found.")
    engine = ConversationEngine(db)
    res = engine.handle_silence(call, consecutive_silences=payload.consecutive_silences)
    if res["should_end_call"]:
        res["final_summary"] = finalize_call_and_update_lead(db, call, final_status="completed")
    return res


@router.post("/{call_id}/complete")
def complete_call(
    call_id: int,
    payload: CompleteCallRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager", "operator")),
):
    call = db.query(CallRecord).filter(CallRecord.id == call_id).first()
    if not call:
        raise HTTPException(status_code=404, detail="Call record not found.")
    if payload.recording_consent_granted is not None:
        call.recording_consent_granted = payload.recording_consent_granted
        db.commit()
    summary = finalize_call_and_update_lead(
        db=db,
        call=call,
        final_status=payload.final_status,
        duration_seconds=payload.duration_seconds,
        recording_url=payload.recording_url,
    )
    log_audit(db, "call_completed", "call_record", str(call.id), {"outcome": summary["outcome"]}, user=current_user, request=request)
    return summary


@router.post("/voice/synthesize")
async def synthesize_speech(
    payload: SynthesizeRequest,
    current_user: User = Depends(get_current_user),
):
    tts = get_tts_provider()
    if not tts.is_configured():
        # Return honest fallback notice so frontend can use local browser SpeechSynthesis for testing
        return {
            "audio_base64": None,
            "provider": tts.provider_name,
            "configured": False,
            "message": f"TTS Integration Not Configured ({tts.provider_name}). Using browser SpeechSynthesis for local preview.",
        }
    return await tts.synthesize(
        text=payload.text,
        language=payload.language,
        voice_id=payload.voice_id,
        speaking_speed=payload.speaking_speed,
    )


@router.post("/voice/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    language_hint: str = "Telugu",
    current_user: User = Depends(get_current_user),
):
    stt = get_stt_provider()
    if not stt.is_configured():
        raise HTTPException(
            status_code=400,
            detail=f"STT Integration Not Configured ({stt.provider_name}). Set the required API key in .env.",
        )
    audio_bytes = await file.read()
    return await stt.transcribe(audio_bytes=audio_bytes, language_hint=language_hint, mime_type=file.content_type or "audio/wav")


@router.post("/{call_id}/send-whatsapp")
async def send_whatsapp_followup(
    call_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager", "operator")),
):
    call = db.query(CallRecord).filter(CallRecord.id == call_id).first()
    if not call:
        raise HTTPException(status_code=404, detail="Call record not found.")
    if not call.whatsapp_permission_granted:
        raise HTTPException(status_code=403, detail="Cannot send WhatsApp message: Customer has not granted WhatsApp permission.")
    wa = get_whatsapp_provider()
    msg = (
        "Namaskaram from AIM COMPUTERS, Tanuku!\n"
        "Location: Near BHASHYAM School, Tanuku, Andhra Pradesh.\n"
        "Courses: MS Office, C, C++, Java, Python.\n"
        "Services: Custom Software, Web Apps, Billing & Inventory, Mobile Apps.\n"
        "Contact: 9849896951 | https://aim-computers-website-production.up.railway.app"
    )
    return await wa.send_course_details(call.phone_number, msg, permission_granted=True)


@router.websocket("/ws/voice/{call_id}")
async def voice_stream_websocket(websocket: WebSocket, call_id: int):
    """Real-time bidirectional WebSocket for streaming Alex voice/text turns & barge-in interruption."""
    await websocket.accept()
    db = SessionLocal()
    try:
        call = db.query(CallRecord).filter(CallRecord.id == call_id).first()
        if not call:
            await websocket.send_json({"type": "error", "message": "Call record not found."})
            await websocket.close()
            return

        await websocket.send_json(
            {
                "type": "connected",
                "call_id": call.id,
                "is_test_call": call.is_test_call,
                "language": call.detected_language,
                "transcript": call.transcript,
            }
        )

        engine = ConversationEngine(db)
        while True:
            msg = await websocket.receive_json()
            event_type = msg.get("type")

            if event_type == "customer_speech":
                text = (msg.get("text") or "").strip()
                interrupted = bool(msg.get("interrupted", False))
                if not text:
                    continue
                result = await engine.process_customer_turn(
                    call=call,
                    customer_text=text,
                    interrupted_agent=interrupted,
                )
                await websocket.send_json({"type": "assistant_reply", **result})
                if result["should_end_call"]:
                    summary = finalize_call_and_update_lead(db, call, final_status="completed")
                    await websocket.send_json({"type": "call_ended", "summary": summary})
                    break

            elif event_type == "interrupt":
                await websocket.send_json({"type": "agent_speech_stopped", "message": "Alex stopped speaking upon customer interruption."})

            elif event_type == "silence":
                count = int(msg.get("count", 1))
                res = engine.handle_silence(call, consecutive_silences=count)
                await websocket.send_json({"type": "silence_response", **res})
                if res["should_end_call"]:
                    summary = finalize_call_and_update_lead(db, call, final_status="completed")
                    await websocket.send_json({"type": "call_ended", "summary": summary})
                    break

            elif event_type == "hangup":
                summary = finalize_call_and_update_lead(db, call, final_status="completed")
                await websocket.send_json({"type": "call_ended", "summary": summary})
                break
    except WebSocketDisconnect:
        pass
    finally:
        db.close()
