"""Lead Management CRUD, CSV/Excel Bulk Import & Export, Duplicate Detection, Consent & DNC."""
import csv
from datetime import datetime, timezone
import io
from typing import List, Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import StreamingResponse
import openpyxl
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from backend.auth import get_current_user, log_audit, require_roles, sanitize_text
from backend.schemas import AdmissionConfirmRequest, ConsentVerifyRequest, LeadCreate, LeadUpdate
from database.models import Appointment, CallRecord, DoNotCallEntry, IntegrationConfig, Lead, User
from database.session import get_db
from backend.routes.public_talk import generate_talk_token
from telephony.compliance import add_to_dnc_list, check_lead_call_eligibility, normalize_phone_number
from telephony.email_sender import get_email_transport_info, is_smtp_configured, send_call_link_email
from telephony.whatsapp import get_whatsapp_provider

router = APIRouter(prefix="/api/leads", tags=["Lead Management"])


def _serialize_lead(lead: Lead, is_dnc: bool = False) -> dict:
    return {
        "id": lead.id,
        "full_name": lead.full_name,
        "phone_number": lead.phone_number,
        "email": lead.email,
        "customer_type": lead.customer_type,
        "preferred_language": lead.preferred_language,
        "interested_course": lead.interested_course,
        "business_requirements": lead.business_requirements,
        "lead_source": lead.lead_source,
        "consent_status": lead.consent_status,
        "consent_timestamp": lead.consent_timestamp.isoformat() if lead.consent_timestamp else None,
        "consent_evidence": lead.consent_evidence,
        "dnd_status": lead.dnd_status,
        "preferred_callback_time": lead.preferred_callback_time,
        "status": lead.status,
        "is_admission_confirmed": lead.is_admission_confirmed,
        "admission_verified_by": lead.admission_verified_by,
        "admission_verified_at": lead.admission_verified_at.isoformat() if lead.admission_verified_at else None,
        "notes": lead.notes,
        "call_attempts": lead.call_attempts,
        "last_called_at": lead.last_called_at.isoformat() if lead.last_called_at else None,
        "is_on_dnc": is_dnc or lead.status == "Do Not Call",
        "talk_token": generate_talk_token(lead.id),
        "created_at": lead.created_at.isoformat() if lead.created_at else None,
        "updated_at": lead.updated_at.isoformat() if lead.updated_at else None,
    }


@router.get("")
def list_leads(
    search: Optional[str] = None,
    status: Optional[str] = None,
    customer_type: Optional[str] = None,
    preferred_language: Optional[str] = None,
    interested_course: Optional[str] = None,
    consent_status: Optional[str] = None,
    skip: int = 0,
    limit: int = Query(default=100, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Lead)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(or_(Lead.full_name.ilike(term), Lead.phone_number.ilike(term), Lead.email.ilike(term)))
    if status:
        q = q.filter(Lead.status == status)
    if customer_type:
        q = q.filter(Lead.customer_type == customer_type)
    if preferred_language:
        q = q.filter(Lead.preferred_language == preferred_language)
    if interested_course:
        q = q.filter(Lead.interested_course.ilike(f"%{interested_course}%"))
    if consent_status:
        q = q.filter(Lead.consent_status == consent_status)

    total = q.count()
    items = q.order_by(Lead.created_at.desc()).offset(skip).limit(limit).all()

    dnc_phones = {d.phone_number for d in db.query(DoNotCallEntry.phone_number).all()}
    return {
        "total": total,
        "items": [_serialize_lead(l, l.phone_number in dnc_phones) for l in items],
    }


@router.get("/duplicates")
def find_duplicate_phones(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dups = (
        db.query(Lead.phone_number, func.count(Lead.id).label("cnt"))
        .group_by(Lead.phone_number)
        .having(func.count(Lead.id) > 1)
        .all()
    )
    results = []
    for phone, cnt in dups:
        rows = db.query(Lead).filter(Lead.phone_number == phone).all()
        results.append(
            {
                "phone_number": phone,
                "count": cnt,
                "leads": [{"id": r.id, "full_name": r.full_name, "status": r.status, "created_at": r.created_at.isoformat()} for r in rows],
            }
        )
    return {"duplicate_groups": results}


@router.post("", status_code=201)
def create_lead(
    payload: LeadCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager", "operator")),
):
    normalized, phone_err = normalize_phone_number(payload.phone_number)
    stored_phone = normalized or payload.phone_number.strip()

    is_dnc = db.query(DoNotCallEntry).filter(DoNotCallEntry.phone_number == stored_phone).first() is not None
    existing_dup = db.query(Lead).filter(Lead.phone_number == stored_phone).first()

    # Determine compliant initial status
    if phone_err:
        initial_status = "Invalid Number"
    elif is_dnc:
        initial_status = "Do Not Call"
    elif payload.status:
        initial_status = payload.status
    elif payload.consent_status == "verified" and payload.dnd_status != "registered_dnd":
        initial_status = "Eligible"
    else:
        initial_status = "Consent Pending"

    consent_ts = payload.consent_timestamp
    if payload.consent_status == "verified" and not consent_ts:
        consent_ts = datetime.now(timezone.utc)

    lead = Lead(
        full_name=sanitize_text(payload.full_name, 180) or payload.full_name,
        phone_number=stored_phone,
        email=sanitize_text(payload.email, 255),
        customer_type=payload.customer_type,
        preferred_language=payload.preferred_language,
        interested_course=sanitize_text(payload.interested_course, 120),
        business_requirements=sanitize_text(payload.business_requirements, 2000),
        lead_source=sanitize_text(payload.lead_source, 100) or "Manual Entry",
        consent_status="revoked" if is_dnc else payload.consent_status,
        consent_timestamp=consent_ts,
        consent_evidence=sanitize_text(payload.consent_evidence, 500),
        dnd_status=payload.dnd_status,
        preferred_callback_time=sanitize_text(payload.preferred_callback_time, 100),
        status=initial_status,
        notes=sanitize_text(payload.notes, 2000),
    )
    db.add(lead)
    db.commit()
    db.refresh(lead)

    log_audit(db, "lead_created", "lead", str(lead.id), {"status": lead.status, "duplicate_detected": existing_dup is not None}, user=current_user, request=request)
    res = _serialize_lead(lead, is_dnc)
    res["duplicate_warning"] = existing_dup is not None
    return res


@router.get("/email-status")
def get_email_dispatch_status(
    current_user: User = Depends(get_current_user),
):
    """Report whether free automatic email dispatch (HTTPS Relay / Brevo / SMTP) is configured (never returns secrets)."""
    from database.config import get_settings
    s = get_settings()
    info = get_email_transport_info()
    return {
        "configured": info["configured"],
        "transport": info["transport"],
        "smtp_host": s.SMTP_HOST,
        "smtp_port": s.SMTP_PORT,
        "smtp_user": info["sender"],
        "status_label": info["status_label"],
    }


@router.post("/send-batch-email")
async def send_batch_email_call_links(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager", "operator")),
):
    """Automatically email personal Alex Live Voice Call links to all eligible leads who have an email address."""
    if not is_smtp_configured():
        raise HTTPException(
            status_code=400,
            detail="Gmail SMTP Not Configured: Add SMTP_USER and 16-char Gmail App Password (SMTP_PASSWORD) in Render Environment Variables.",
        )
    origin = _resolve_public_origin(request)
    dnc_phones = {row[0] for row in db.query(DoNotCallEntry.phone_number).all()}
    leads = db.query(Lead).filter(Lead.email.isnot(None), Lead.email != "").all()

    sent = 0
    failed = 0
    skipped = 0
    results = []
    for ld in leads:
        if ld.status in ("Do Not Call", "Invalid Number") or ld.phone_number in dnc_phones:
            skipped += 1
            continue
        token = generate_talk_token(ld.id)
        talk_url = f"{origin}/talk/{token}"
        r = await send_call_link_email(ld.email, ld.full_name, talk_url, ld.preferred_language)
        if r.get("ok"):
            sent += 1
            ld.notes = ((ld.notes or "") + f"\n[Auto-Email Sent to {ld.email}: {talk_url}]").strip()
        else:
            failed += 1
        results.append({"lead_id": ld.id, "full_name": ld.full_name, "email": ld.email, "talk_url": talk_url, **r})

    if sent > 0:
        db.commit()
    log_audit(db, "leads_batch_email_sent", "lead", details={"sent": sent, "failed": failed, "skipped": skipped}, user=current_user, request=request)
    return {"sent": sent, "failed": failed, "skipped": skipped, "results": results}


@router.post("/quick-call-link")
def create_or_get_quick_call_link(
    payload: LeadCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager", "operator")),
):
    """Find or create a customer lead by phone number and return their personal live voice call & WhatsApp link."""
    normalized, phone_err = normalize_phone_number(payload.phone_number)
    if phone_err or not normalized:
        raise HTTPException(status_code=400, detail=phone_err or "Invalid phone number.")

    is_dnc = db.query(DoNotCallEntry).filter(DoNotCallEntry.phone_number == normalized).first() is not None
    if is_dnc:
        raise HTTPException(status_code=400, detail="This phone number is on the permanent Do Not Call (DNC) list.")

    lead = db.query(Lead).filter(Lead.phone_number == normalized).first()
    if not lead:
        lead = Lead(
            full_name=sanitize_text(payload.full_name, 180) or payload.full_name,
            phone_number=normalized,
            customer_type=payload.customer_type or "Education Lead",
            preferred_language=payload.preferred_language or "Telugu",
            interested_course=sanitize_text(payload.interested_course, 120),
            lead_source="WhatsApp Quick Call",
            consent_status="verified" if payload.consent_status == "verified" else "pending",
            consent_timestamp=datetime.now(timezone.utc) if payload.consent_status == "verified" else None,
            dnd_status="clear",
            status="Eligible" if payload.consent_status == "verified" else "New",
        )
        db.add(lead)
        db.commit()
        db.refresh(lead)
        log_audit(db, "quick_call_lead_created", "lead", str(lead.id), {"phone": normalized}, user=current_user, request=request)
    else:
        if payload.full_name and payload.full_name.strip() and lead.full_name != payload.full_name.strip():
            lead.full_name = sanitize_text(payload.full_name, 180) or lead.full_name
            db.commit()
            db.refresh(lead)

    token = generate_talk_token(lead.id)
    return {
        "lead": _serialize_lead(lead, is_dnc=False),
        "talk_token": token,
        "talk_path": f"/talk/{token}",
    }


@router.get("/export")
def export_leads(
    format: str = Query(default="csv", pattern="^(csv|xlsx)$"),
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Lead)
    if status:
        q = q.filter(Lead.status == status)
    leads = q.order_by(Lead.created_at.desc()).all()

    headers = [
        "ID", "Full Name", "Phone Number", "Email", "Customer Type", "Preferred Language",
        "Interested Course", "Business Requirements", "Lead Source", "Consent Status",
        "Consent Timestamp", "Consent Evidence", "DND Status", "Preferred Callback Time",
        "Status", "Admission Confirmed", "Notes", "Created Date",
    ]
    rows = [
        [
            l.id, l.full_name, l.phone_number, l.email or "", l.customer_type,
            l.preferred_language, l.interested_course or "", l.business_requirements or "",
            l.lead_source, l.consent_status,
            l.consent_timestamp.isoformat() if l.consent_timestamp else "",
            l.consent_evidence or "", l.dnd_status, l.preferred_callback_time or "",
            l.status, "Yes" if l.is_admission_confirmed else "No",
            l.notes or "", l.created_at.isoformat() if l.created_at else "",
        ]
        for l in leads
    ]

    if format == "xlsx":
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Leads"
        ws.append(headers)
        for r in rows:
            ws.append(r)
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=aim_computers_leads.xlsx"},
        )

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(headers)
    writer.writerows(rows)
    return StreamingResponse(
        iter([out.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=aim_computers_leads.csv"},
    )


def _resolve_public_origin(request: Request) -> str:
    fwd_proto = request.headers.get("x-forwarded-proto")
    fwd_host = request.headers.get("x-forwarded-host") or request.headers.get("host")
    if fwd_proto and fwd_host:
        return f"{fwd_proto}://{fwd_host}".rstrip("/")
    return str(request.base_url).rstrip("/")


def _build_whatsapp_call_message(lead: Lead, talk_url: str) -> str:
    if lead.preferred_language == "English":
        return (
            f"Hello {lead.full_name}! Connect directly with Alex, AI Assistant from AIM COMPUTERS, "
            f"using your personal live voice call link: {talk_url}"
        )
    return (
        f"నమస్కారం {lead.full_name} గారు! AIM COMPUTERS AI Assistant అలెక్స్ (Alex) తో "
        f"నేరుగా మాట్లాడటానికి ఈ లింక్ క్లిక్ చేయండి: {talk_url}"
    )


def _get_active_whatsapp_provider(db: Session):
    active = (
        db.query(IntegrationConfig)
        .filter(IntegrationConfig.category == "whatsapp", IntegrationConfig.is_active_provider.is_(True))
        .first()
    )
    return get_whatsapp_provider(active.provider_name if active else None)


@router.post("/import")
async def bulk_import_leads(
    request: Request,
    file: UploadFile = File(...),
    skip_duplicates: bool = Query(default=True),
    auto_send_whatsapp: bool = Query(default=False),
    auto_send_email: bool = Query(default=False),
    mark_uploaded_consent_verified: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager", "operator")),
):
    """Bulk import leads from CSV or Excel (.xlsx).
    When auto_send_whatsapp=true, automatically dispatches each eligible customer's
    live Alex Voice Call link via the configured WhatsApp API (Meta Cloud / Twilio).
    Never fabricates delivery if WhatsApp API credentials are not configured.
    """
    filename = (file.filename or "").lower()
    raw_bytes = await file.read()
    parsed_rows: List[dict] = []

    if filename.endswith(".csv"):
        text = raw_bytes.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        parsed_rows = list(reader)
    elif filename.endswith(".xlsx"):
        wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), data_only=True)
        ws = wb.active
        rows_iter = list(ws.iter_rows(values_only=True))
        if not rows_iter:
            raise HTTPException(status_code=400, detail="Excel file is empty.")
        header_cols = [str(c).strip() if c is not None else "" for c in rows_iter[0]]
        for r in rows_iter[1:]:
            if any(cell is not None and str(cell).strip() != "" for cell in r):
                parsed_rows.append({header_cols[i]: ("" if r[i] is None else str(r[i]).strip()) for i in range(min(len(header_cols), len(r)))})
    else:
        raise HTTPException(status_code=400, detail="Unsupported file type. Please upload .csv or .xlsx.")

    existing_by_phone = {l.phone_number: l for l in db.query(Lead).all()}
    existing_phones = set(existing_by_phone.keys())
    dnc_phones = {row[0] for row in db.query(DoNotCallEntry.phone_number).all()}

    imported = 0
    duplicates_skipped = 0
    invalid_numbers = 0
    dnc_suppressed = 0
    consent_pending_count = 0
    eligible_count = 0
    created_leads: List[Lead] = []

    def _pick(row: dict, *keys: str) -> str:
        lower_map = {k.lower().strip().replace(" ", "_"): v for k, v in row.items() if k}
        for k in keys:
            if k in lower_map and str(lower_map[k]).strip():
                return str(lower_map[k]).strip()
        return ""

    for row in parsed_rows:
        name = _pick(row, "full_name", "name", "student_name", "customer_name")
        raw_phone = _pick(row, "phone_number", "phone", "mobile", "contact")
        if not name and not raw_phone:
            continue

        normalized, phone_err = normalize_phone_number(raw_phone)
        phone_val = normalized or raw_phone

        parsed_email = sanitize_text(_pick(row, "email", "gmail", "email_address", "mail", "e_mail"), 255)

        if skip_duplicates and phone_val in existing_phones:
            existing_lead = existing_by_phone.get(phone_val)
            # If user re-uploads a CSV with auto_send_email=True (e.g. after fixing an email typo),
            # update the email on the existing lead and include it in dispatch instead of silently skipping.
            if auto_send_email and existing_lead is not None and parsed_email:
                if existing_lead.email != parsed_email:
                    existing_lead.email = parsed_email
                if name and existing_lead.full_name != name:
                    existing_lead.full_name = sanitize_text(name, 180) or existing_lead.full_name
                created_leads.append(existing_lead)
            duplicates_skipped += 1
            continue

        consent_raw = _pick(row, "consent_status", "consent").lower() or "pending"
        consent_evidence = _pick(row, "consent_evidence", "consent_reference")
        dnd_raw = _pick(row, "dnd_status", "dnd").lower() or "unknown"

        if phone_err:
            status_val = "Invalid Number"
            invalid_numbers += 1
            consent_val = "unknown"
        elif phone_val in dnc_phones:
            status_val = "Do Not Call"
            dnc_suppressed += 1
            consent_val = "revoked"
        elif (consent_raw == "verified" and consent_evidence and dnd_raw != "registered_dnd") or (
            mark_uploaded_consent_verified and dnd_raw != "registered_dnd"
        ):
            status_val = "Eligible"
            eligible_count += 1
            consent_val = "verified"
            if not consent_evidence:
                consent_evidence = f"Bulk import opt-in confirmed by {current_user.email} ({file.filename})"
        else:
            status_val = "Consent Pending"
            consent_pending_count += 1
            consent_val = "pending"

        lead = Lead(
            full_name=sanitize_text(name or "Unknown", 180) or "Unknown",
            phone_number=phone_val,
            email=parsed_email,
            customer_type=_pick(row, "customer_type", "type") or "Education Lead",
            preferred_language=_pick(row, "preferred_language", "language") or "Telugu",
            interested_course=sanitize_text(_pick(row, "interested_course", "course"), 120),
            business_requirements=sanitize_text(_pick(row, "business_requirements", "requirements"), 2000),
            lead_source=sanitize_text(_pick(row, "lead_source", "source") or f"Import ({file.filename})", 100) or "Bulk Import",
            consent_status=consent_val,
            consent_timestamp=datetime.now(timezone.utc) if consent_val == "verified" else None,
            consent_evidence=sanitize_text(consent_evidence, 500),
            dnd_status="clear" if (mark_uploaded_consent_verified and dnd_raw == "unknown") else dnd_raw,
            preferred_callback_time=sanitize_text(_pick(row, "preferred_callback_time", "callback_time"), 100),
            status=status_val,
            notes=sanitize_text(_pick(row, "notes"), 2000),
        )
        db.add(lead)
        existing_phones.add(phone_val)
        created_leads.append(lead)
        imported += 1

    db.commit()
    for ld in created_leads:
        db.refresh(ld)

    # Automatic WhatsApp Live Call Link Dispatch
    origin = _resolve_public_origin(request)
    wa_provider = _get_active_whatsapp_provider(db)
    dispatch_report = []
    wa_sent_count = 0
    wa_api_unconfigured_count = 0
    wa_skipped_count = 0
    wa_failed_count = 0
    email_sent_count = 0
    email_unconfigured_count = 0

    for ld in created_leads:
        token = generate_talk_token(ld.id)
        talk_url = f"{origin}/talk/{token}"
        msg_text = _build_whatsapp_call_message(ld, talk_url)
        digits = ld.phone_number.replace("+", "").replace(" ", "").replace("-", "")
        wa_fallback = f"https://wa.me/{digits}?text={msg_text}"

        # Optional 100% Free Automatic Gmail SMTP Email Dispatch
        email_status = "not_requested"
        email_msg = ""
        if auto_send_email and ld.status not in ("Invalid Number", "Do Not Call") and ld.email:
            e_res = await send_call_link_email(ld.email, ld.full_name, talk_url, ld.preferred_language)
            email_status = e_res.get("status", "email_failed")
            email_msg = e_res.get("message", "")
            if e_res.get("ok"):
                email_sent_count += 1
                ld.notes = ((ld.notes or "") + f"\n[Auto-Email Sent to {ld.email}: {talk_url}]").strip()
            elif email_status == "email_not_configured":
                email_unconfigured_count += 1

        if not auto_send_whatsapp:
            dispatch_report.append(
                {
                    "lead_id": ld.id,
                    "full_name": ld.full_name,
                    "phone_number": ld.phone_number,
                    "email": ld.email,
                    "talk_url": talk_url,
                    "whatsapp_fallback_url": wa_fallback,
                    "delivery_status": "not_requested",
                    "delivery_message": "Auto-send WhatsApp unchecked.",
                    "email_status": email_status,
                    "email_message": email_msg,
                }
            )
            continue

        if ld.status == "Invalid Number":
            wa_skipped_count += 1
            d_status, d_msg = "skipped_invalid_phone", "Skipped: Invalid phone number."
        elif ld.status == "Do Not Call" or ld.phone_number in dnc_phones:
            wa_skipped_count += 1
            d_status, d_msg = "skipped_dnc", "Skipped: Number is on permanent Do Not Call list."
        elif ld.consent_status != "verified":
            wa_skipped_count += 1
            d_status, d_msg = "skipped_no_consent", "Skipped: Opt-in consent not verified."
        else:
            res = await wa_provider.send_course_details(
                to_number=ld.phone_number,
                message_text=msg_text,
                permission_granted=True,
                template_params=[ld.full_name, talk_url],
            )
            d_status = res.get("status") or ("sent" if res.get("ok") else "failed")
            d_msg = res.get("message") or ""
            if res.get("ok") and d_status == "sent":
                wa_sent_count += 1
                ld.notes = ((ld.notes or "") + f"\n[Auto-WhatsApp Sent: {talk_url}]").strip()
            elif d_status == "api_not_configured":
                wa_api_unconfigured_count += 1
            else:
                wa_failed_count += 1

        dispatch_report.append(
            {
                "lead_id": ld.id,
                "full_name": ld.full_name,
                "phone_number": ld.phone_number,
                "email": ld.email,
                "talk_url": talk_url,
                "whatsapp_fallback_url": wa_fallback,
                "delivery_status": d_status,
                "delivery_message": d_msg,
                "email_status": email_status,
                "email_message": email_msg,
            }
        )

    if wa_sent_count > 0 or email_sent_count > 0:
        db.commit()

    summary = {
        "imported": imported,
        "duplicates_skipped": duplicates_skipped,
        "invalid_numbers": invalid_numbers,
        "dnc_suppressed": dnc_suppressed,
        "consent_pending": consent_pending_count,
        "eligible_immediately": eligible_count,
        "whatsapp_provider": wa_provider.provider_name,
        "whatsapp_api_configured": wa_provider.is_configured() and wa_provider.provider_name != "mock",
        "whatsapp_auto_sent": wa_sent_count,
        "whatsapp_api_not_configured": wa_api_unconfigured_count,
        "whatsapp_skipped": wa_skipped_count,
        "whatsapp_failed": wa_failed_count,
        "email_smtp_configured": is_smtp_configured(),
        "email_auto_sent": email_sent_count,
        "email_not_configured": email_unconfigured_count,
        "dispatch_report": dispatch_report,
        "note": (
            f"Automatically emailed live Alex call links to {email_sent_count} customer(s)!"
            if email_sent_count > 0
            else (
                f"Automatically sent WhatsApp call links to {wa_sent_count} customer(s)."
                if wa_sent_count > 0
                else (
                    "Gmail SMTP Not Configured: Add SMTP_USER & 16-char Gmail App Password (SMTP_PASSWORD) in Render Environment Variables for 100% free automatic email sending."
                    if email_unconfigured_count > 0
                    else (
                        "WhatsApp API Not Configured: Add WHATSAPP_ACCESS_TOKEN & WHATSAPP_PHONE_NUMBER_ID in Render Environment Variables."
                        if wa_api_unconfigured_count > 0
                        else "Imported leads saved cleanly; DNC & consent compliance checks enforced."
                    )
                )
            )
        ),
    }
    log_audit(
        db,
        "leads_bulk_imported",
        "lead",
        details={k: v for k, v in summary.items() if k != "dispatch_report"},
        user=current_user,
        request=request,
    )
    return summary


@router.get("/{lead_id}")
def get_lead_detail(
    lead_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    is_dnc = db.query(DoNotCallEntry).filter(DoNotCallEntry.phone_number == lead.phone_number).first() is not None
    eligibility = check_lead_call_eligibility(db, lead, execution_mode="test_mock", ignore_calling_hours=True)
    calls = db.query(CallRecord).filter(CallRecord.lead_id == lead.id).order_by(CallRecord.started_at.desc()).all()
    appts = db.query(Appointment).filter(Appointment.lead_id == lead.id).order_by(Appointment.scheduled_date.desc()).all()

    data = _serialize_lead(lead, is_dnc)
    data["eligibility"] = {"eligible": eligibility.eligible, "reasons": eligibility.reasons}
    data["calls"] = [
        {
            "id": c.id,
            "started_at": c.started_at.isoformat() if c.started_at else None,
            "duration_seconds": c.duration_seconds,
            "call_status": c.call_status,
            "outcome": c.outcome,
            "detected_language": c.detected_language,
            "summary": c.summary,
            "is_test_call": c.is_test_call,
        }
        for c in calls
    ]
    data["appointments"] = [
        {
            "id": a.id,
            "appointment_type": a.appointment_type,
            "scheduled_date": a.scheduled_date.isoformat(),
            "scheduled_time": a.scheduled_time,
            "status": a.status,
            "assigned_staff": a.assigned_staff,
        }
        for a in appts
    ]
    return data


@router.put("/{lead_id}")
def update_lead(
    lead_id: int,
    payload: LeadUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager", "operator")),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")

    update_data = payload.model_dump(exclude_unset=True)
    if "phone_number" in update_data and update_data["phone_number"]:
        norm, err = normalize_phone_number(update_data["phone_number"])
        if err:
            lead.status = "Invalid Number"
        else:
            update_data["phone_number"] = norm

    for field, val in update_data.items():
        if isinstance(val, str) and field in ("full_name", "email", "interested_course", "business_requirements", "notes", "consent_evidence"):
            val = sanitize_text(val)
        setattr(lead, field, val)

    if lead.status == "Do Not Call":
        add_to_dnc_list(db, lead.phone_number, "Marked Do Not Call by administrator", "admin_manual", lead.id, current_user.email)
    else:
        db.commit()
    db.refresh(lead)
    log_audit(db, "lead_updated", "lead", str(lead.id), {"fields": list(update_data.keys())}, user=current_user, request=request)
    return _serialize_lead(lead)


@router.post("/{lead_id}/verify-consent")
def verify_lead_consent(
    lead_id: int,
    payload: ConsentVerifyRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager", "operator")),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    if db.query(DoNotCallEntry).filter(DoNotCallEntry.phone_number == lead.phone_number).first():
        raise HTTPException(status_code=400, detail="Lead phone number is on the permanent Do Not Call list.")

    lead.consent_status = "verified"
    lead.consent_timestamp = datetime.now(timezone.utc)
    lead.consent_evidence = sanitize_text(payload.consent_evidence, 500)
    lead.dnd_status = payload.dnd_status
    if lead.status in ("New", "Consent Pending") and payload.dnd_status != "registered_dnd":
        lead.status = "Eligible"
    db.commit()
    db.refresh(lead)
    log_audit(db, "lead_consent_verified", "lead", str(lead.id), {"dnd_status": payload.dnd_status}, user=current_user, request=request)
    return _serialize_lead(lead)


@router.post("/{lead_id}/confirm-admission")
def confirm_lead_admission(
    lead_id: int,
    payload: AdmissionConfirmRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    """Manually verify actual admission conversion (never auto-converted by AI)."""
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    lead.is_admission_confirmed = True
    lead.admission_verified_by = current_user.email
    lead.admission_verified_at = datetime.now(timezone.utc)
    lead.status = "Converted"
    if payload.course_enrolled:
        lead.interested_course = sanitize_text(payload.course_enrolled, 120)
    lead.notes = ((lead.notes or "") + f"\n[Admission Verified by {current_user.email}: {payload.verification_note}]").strip()
    db.commit()
    db.refresh(lead)
    log_audit(db, "lead_admission_confirmed", "lead", str(lead.id), {"course": lead.interested_course}, user=current_user, request=request)
    return _serialize_lead(lead)


@router.post("/{lead_id}/mark-dnc")
def mark_lead_dnc(
    lead_id: int,
    reason: str = Query(default="Customer requested no further promotional calls"),
    request: Request = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager", "operator")),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    add_to_dnc_list(db, lead.phone_number, reason, "admin_manual", lead.id, current_user.email)
    db.refresh(lead)
    log_audit(db, "lead_marked_dnc", "lead", str(lead.id), {"reason": reason}, user=current_user, request=request)
    return _serialize_lead(lead, is_dnc=True)


@router.delete("/{lead_id}")
def delete_lead(
    lead_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    db.delete(lead)
    db.commit()
    log_audit(db, "lead_deleted", "lead", str(lead_id), user=current_user, request=request)
    return {"deleted": True, "id": lead_id}
