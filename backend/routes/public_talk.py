"""Public Shareable Live Web AI Voice Call API (/api/public/talk/{token})
and zero-cost natural Telugu / Indian English TTS audio synthesis.

Allows AIM Computers to share a personalized live voice call link with any customer
(like https://aim-computers-alex-live.onrender.com/) without requiring paid PSTN telephony.
"""
import asyncio
from datetime import date, datetime, timedelta, timezone
import hashlib
import hmac
import re
from typing import Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Response
import httpx
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ai_engine.conversation import ConversationEngine
from ai_engine.tts_providers import get_tts_provider
from database.config import get_settings
from database.models import Appointment, CallRecord, DoNotCallEntry, Lead
from database.session import get_db
from telephony.compliance import normalize_phone_number
from workers.dialer import finalize_call_and_update_lead

router = APIRouter(prefix="/api/public/talk", tags=["Public Live Web Voice Call"])

_TTS_CACHE: Dict[str, bytes] = {}
_MAX_TTS_CACHE = 120


def generate_talk_token(lead_id: int) -> str:
    """Create a deterministic, tamper-evident shareable token for a customer lead."""
    secret = get_settings().JWT_SECRET_KEY.encode("utf-8")
    sig = hmac.new(secret, f"aim-talk-{lead_id}".encode("utf-8"), hashlib.sha256).hexdigest()[:14]
    return f"aim-{lead_id}-{sig}"


def resolve_lead_from_token(db: Session, token: str) -> Lead:
    parts = (token or "").strip().split("-")
    if len(parts) != 3 or parts[0] != "aim":
        raise HTTPException(status_code=404, detail="Invalid or expired call link.")
    try:
        lead_id = int(parts[1])
    except ValueError:
        raise HTTPException(status_code=404, detail="Invalid call link.")
    expected = generate_talk_token(lead_id)
    if not hmac.compare_digest(token.strip(), expected):
        raise HTTPException(status_code=404, detail="Invalid or tampered call link.")
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Customer lead not found.")
    return lead


def _format_text_for_speech(text: str) -> str:
    s = str(text or "")
    s = re.sub(r"\b(\d{2})(\d{3})(\d{2})(\d{3})\b", r"\1, \2, \3, \4", s)
    s = re.sub(r"\b(\d{3})(\d{3})\b", r"\1 \2", s)
    s = re.sub(r"https?://", "", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip()


def _split_tts_chunks(text: str, max_len: int = 170) -> list[str]:
    cleaned = _format_text_for_speech(text)
    if not cleaned:
        return []
    sentences = [s.strip() for s in re.split(r"(?<=[.?!।\n—])\s+", cleaned) if s.strip()]
    chunks: list[str] = []
    for sentence in sentences:
        if len(sentence) <= max_len:
            chunks.append(sentence)
            continue
        words = sentence.split()
        cur = ""
        for w in words:
            if len((cur + " " + w).strip()) <= max_len:
                cur = (cur + " " + w).strip()
            else:
                if cur:
                    chunks.append(cur)
                cur = w
        if cur:
            chunks.append(cur)
    return chunks


def _strip_id3v2(buf: bytes) -> bytes:
    if len(buf) > 10 and buf[:3] == b"ID3":
        size = ((buf[6] & 0x7F) << 21) | ((buf[7] & 0x7F) << 14) | ((buf[8] & 0x7F) << 7) | (buf[9] & 0x7F)
        offset = 10 + size
        if offset < len(buf):
            return buf[offset:]
    return buf


async def _fetch_google_translate_tts_chunk(client: httpx.AsyncClient, chunk: str, tl: str) -> bytes:
    for client_id in ("tw-ob", "gtx"):
        resp = await client.get(
            "https://translate.googleapis.com/translate_tts",
            params={"ie": "UTF-8", "tl": tl, "client": client_id, "q": chunk},
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
                "Referer": "https://translate.google.com/",
            },
        )
        if resp.status_code == 200 and len(resp.content) > 100:
            return resp.content
    raise RuntimeError("TTS upstream returned empty audio.")


async def synthesize_web_voice_mp3(text: str, language: str = "Telugu") -> tuple[bytes, str]:
    """Synthesize natural Telugu / Indian English voice audio.
    Uses Sarvam/ElevenLabs/Google Cloud if configured; otherwise zero-cost Google Translate TTS."""
    # 1. Try configured premium TTS provider first if API key exists
    tts = get_tts_provider()
    if tts.is_configured() and tts.provider_name != "mock":
        try:
            import base64
            out = await tts.synthesize(text=text, language=language, speaking_speed=1.0)
            if out.get("audio_base64"):
                return base64.b64decode(out["audio_base64"]), out.get("mime_type", "audio/wav")
        except Exception:
            pass

    # 2. Zero-cost natural Telugu / Indian English TTS (same engine as aim-computers-alex-live)
    has_telugu = bool(re.search(r"[\u0C00-\u0C7F]", text))
    tl = "te" if (has_telugu or language in ("Telugu", "Telugu-English")) else "en"
    cache_key = hashlib.sha1(f"{tl}:{text}".encode("utf-8")).hexdigest()
    if cache_key in _TTS_CACHE:
        return _TTS_CACHE[cache_key], "audio/mpeg"

    chunks = _split_tts_chunks(text, max_len=170)
    if not chunks:
        raise HTTPException(status_code=400, detail="Text is empty.")

    async with httpx.AsyncClient(timeout=15.0) as client:
        raw_parts = await asyncio.gather(*[_fetch_google_translate_tts_chunk(client, c, tl) for c in chunks])

    combined = b"".join(part if i == 0 else _strip_id3v2(part) for i, part in enumerate(raw_parts))
    if len(_TTS_CACHE) >= _MAX_TTS_CACHE:
        _TTS_CACHE.pop(next(iter(_TTS_CACHE)))
    _TTS_CACHE[cache_key] = combined
    return combined, "audio/mpeg"


class PublicJoinRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=180)
    phone_number: str = Field(min_length=7, max_length=32)
    customer_type: str = "Education Lead"
    preferred_language: str = "Telugu"
    interested_course: Optional[str] = None


class PublicStartRequest(BaseModel):
    language: Optional[str] = None


@router.post("/join")
def public_join_and_create_call_link(payload: PublicJoinRequest, db: Session = Depends(get_db)):
    """Universal public entry point (/call) for WhatsApp Broadcast, Status, Website, and QR codes.
    Customer enters their own name & phone -> creates/updates their Lead with explicit self-consent
    and returns their instant personal /talk/{token} live voice call route (100% free, unlimited).
    """
    normalized, phone_err = normalize_phone_number(payload.phone_number)
    if phone_err or not normalized:
        raise HTTPException(status_code=400, detail=phone_err or "Please enter a valid 10-digit Indian mobile number.")

    lead = db.query(Lead).filter(Lead.phone_number == normalized).first()
    now = datetime.now(timezone.utc)
    if not lead:
        lead = Lead(
            full_name=payload.full_name.strip()[:180],
            phone_number=normalized,
            customer_type=payload.customer_type or "Education Lead",
            preferred_language=payload.preferred_language or "Telugu",
            interested_course=(payload.interested_course or "").strip()[:120] or None,
            lead_source="Public Call Link (/call)",
            consent_status="verified",
            consent_timestamp=now,
            consent_evidence="Customer self-initiated live call via /call link",
            dnd_status="clear",
            status="Eligible",
        )
        db.add(lead)
        db.commit()
        db.refresh(lead)
    else:
        if payload.full_name.strip():
            lead.full_name = payload.full_name.strip()[:180]
        if payload.preferred_language:
            lead.preferred_language = payload.preferred_language
        if payload.customer_type:
            lead.customer_type = payload.customer_type
        db.commit()
        db.refresh(lead)

    token = generate_talk_token(lead.id)
    return {
        "lead_id": lead.id,
        "talk_token": token,
        "talk_path": f"/talk/{token}",
        "customer_name": lead.full_name,
    }


class PublicMessageRequest(BaseModel):
    call_id: int
    message: str = Field(min_length=1, max_length=2000)
    interrupted: bool = False


class PublicTTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1500)
    language: str = "Telugu"


class PublicEndRequest(BaseModel):
    call_id: int
    duration_seconds: Optional[int] = None


@router.get("/{token}")
def get_public_talk_info(token: str, db: Session = Depends(get_db)):
    lead = resolve_lead_from_token(db, token)
    return {
        "token": token,
        "organization": "AIM COMPUTERS",
        "agent_name": "Alex",
        "customer": {
            "id": lead.id,
            "name": lead.full_name,
            "customer_type": lead.customer_type,
            "preferred_language": lead.preferred_language or "Telugu-English",
            "interested_course": lead.interested_course,
        },
    }


@router.post("/{token}/start")
def start_public_web_call(token: str, payload: PublicStartRequest, db: Session = Depends(get_db)):
    lead = resolve_lead_from_token(db, token)
    now = datetime.now(timezone.utc)
    lang = payload.language or lead.preferred_language or "Telugu-English"
    if lang not in ("English", "Telugu", "Telugu-English"):
        lang = "Telugu-English"

    engine = ConversationEngine(db)
    opening_turn = engine.create_opening_turn(lead=lead, language_override=lang)

    call = CallRecord(
        lead_id=lead.id,
        phone_number=lead.phone_number,
        provider_name="web_voice_call",
        provider_call_sid=f"WEB-{lead.id}-{int(now.timestamp())}",
        is_test_call=False,
        direction="outbound",
        started_at=now,
        answered_at=now,
        call_status="in_progress",
        detected_language=opening_turn["language"],
        transcript=[opening_turn],
        detected_intents=[],
    )
    db.add(call)
    lead.status = "Calling"
    lead.call_attempts = (lead.call_attempts or 0) + 1
    lead.last_called_at = now
    db.commit()
    db.refresh(call)

    return {
        "call_id": call.id,
        "opening": {
            "reply": opening_turn["text"],
            "language": opening_turn["language"],
            "phase": opening_turn.get("phase", "phase_1a_greet"),
        },
    }


@router.post("/{token}/message")
async def send_public_web_message(token: str, payload: PublicMessageRequest, db: Session = Depends(get_db)):
    lead = resolve_lead_from_token(db, token)
    call = db.query(CallRecord).filter(CallRecord.id == payload.call_id, CallRecord.lead_id == lead.id).first()
    if not call:
        raise HTTPException(status_code=404, detail="Active call session not found.")

    engine = ConversationEngine(db)
    result = await engine.process_customer_turn(
        call=call,
        customer_text=payload.message,
        interrupted_agent=payload.interrupted,
    )

    recorded_action = None
    nlu = result["nlu"]
    if nlu.get("consultation_requested"):
        slot = nlu.get("callback_time_hint") or "Tomorrow 11:00 AM"
        recorded_action = {"type": "book_consultation", "scheduledTime": slot}
        # Auto-create confirmed consultation appointment if not already booked for this call
        existing_appt = db.query(Appointment).filter(Appointment.call_record_id == call.id).first()
        if not existing_appt:
            tomorrow = date.today() + timedelta(days=1)
            time_str = "15:00" if "afternoon" in slot.lower() else "11:00"
            appt_type = "Software Consultation" if lead.customer_type in ("Business Owner", "Software Solutions Lead") else "Course Counselling"
            db.add(
                Appointment(
                    lead_id=lead.id,
                    call_record_id=call.id,
                    customer_name=lead.full_name,
                    phone_number=lead.phone_number,
                    appointment_type=appt_type,
                    scheduled_date=tomorrow,
                    scheduled_time=time_str,
                    duration_minutes=30,
                    status="scheduled",
                    assigned_staff="Senior Advisor",
                    notes=f"Booked via Alex Live Web Voice Call ({slot})",
                )
            )
            db.commit()
    elif nlu.get("primary_intent") in ("wants_callback", "busy") and nlu.get("callback_time_hint"):
        recorded_action = {"type": "schedule_callback", "scheduledTime": nlu["callback_time_hint"]}
    elif nlu.get("whatsapp_permission"):
        recorded_action = {"type": "send_brochure", "contact": lead.phone_number}

    final_summary = None
    if result["should_end_call"]:
        final_summary = finalize_call_and_update_lead(db, call, final_status="completed")

    return {
        "reply": result["reply_text"],
        "detected_language": result["detected_language"],
        "current_phase": result["current_phase"],
        "phase_label": result["phase_label"],
        "should_end_call": result["should_end_call"],
        "recorded_action": recorded_action,
        "final_summary": final_summary,
    }


@router.post("/{token}/tts")
async def public_web_tts(token: str, payload: PublicTTSRequest, db: Session = Depends(get_db)):
    resolve_lead_from_token(db, token)
    try:
        audio_bytes, mime = await synthesize_web_voice_mp3(payload.text, payload.language)
        return Response(content=audio_bytes, media_type=mime)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Voice audio unavailable: {exc}")


@router.post("/{token}/end")
def end_public_web_call(token: str, payload: PublicEndRequest, db: Session = Depends(get_db)):
    lead = resolve_lead_from_token(db, token)
    call = db.query(CallRecord).filter(CallRecord.id == payload.call_id, CallRecord.lead_id == lead.id).first()
    if not call:
        raise HTTPException(status_code=404, detail="Call session not found.")
    summary = finalize_call_and_update_lead(
        db=db,
        call=call,
        final_status="completed",
        duration_seconds=payload.duration_seconds,
    )
    return {"ok": True, "summary": summary}
