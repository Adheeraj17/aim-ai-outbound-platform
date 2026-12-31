"""Appointment Management with Strict Double-Booking Prevention."""
from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend.auth import get_current_user, log_audit, require_roles, sanitize_text
from backend.schemas import AppointmentCreate, AppointmentUpdate
from database.models import Appointment, Lead, User
from database.session import get_db
from telephony.compliance import normalize_phone_number

router = APIRouter(prefix="/api/appointments", tags=["Appointment Management"])


def _time_to_minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _check_double_booking(
    db: Session,
    scheduled_date: date,
    scheduled_time: str,
    duration_minutes: int,
    assigned_staff: str,
    exclude_id: Optional[int] = None,
) -> Optional[Appointment]:
    start_min = _time_to_minutes(scheduled_time)
    end_min = start_min + duration_minutes

    q = db.query(Appointment).filter(
        Appointment.scheduled_date == scheduled_date,
        Appointment.assigned_staff == assigned_staff,
        Appointment.status.in_(("scheduled", "confirmed", "rescheduled")),
    )
    if exclude_id is not None:
        q = q.filter(Appointment.id != exclude_id)

    for existing in q.all():
        ex_start = _time_to_minutes(existing.scheduled_time)
        ex_end = ex_start + (existing.duration_minutes or 30)
        if start_min < ex_end and ex_start < end_min:
            return existing
    return None


def _serialize_appointment(a: Appointment) -> dict:
    return {
        "id": a.id,
        "lead_id": a.lead_id,
        "call_record_id": a.call_record_id,
        "customer_name": a.customer_name,
        "phone_number": a.phone_number,
        "appointment_type": a.appointment_type,
        "scheduled_date": a.scheduled_date.isoformat(),
        "scheduled_time": a.scheduled_time,
        "duration_minutes": a.duration_minutes,
        "status": a.status,
        "assigned_staff": a.assigned_staff,
        "notes": a.notes,
        "created_at": a.created_at.isoformat() if a.created_at else None,
    }


@router.get("")
def list_appointments(
    status: Optional[str] = None,
    appointment_type: Optional[str] = None,
    from_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Appointment)
    if status:
        q = q.filter(Appointment.status == status)
    if appointment_type:
        q = q.filter(Appointment.appointment_type == appointment_type)
    if from_date:
        q = q.filter(Appointment.scheduled_date >= from_date)
    items = q.order_by(Appointment.scheduled_date.asc(), Appointment.scheduled_time.asc()).all()
    return [_serialize_appointment(a) for a in items]


@router.post("", status_code=201)
def create_appointment(
    payload: AppointmentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager", "operator")),
):
    conflict = _check_double_booking(
        db=db,
        scheduled_date=payload.scheduled_date,
        scheduled_time=payload.scheduled_time,
        duration_minutes=payload.duration_minutes,
        assigned_staff=payload.assigned_staff,
    )
    if conflict:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Double booking prevented: {payload.assigned_staff} already has an appointment "
                f"on {payload.scheduled_date.isoformat()} at {conflict.scheduled_time} ({conflict.customer_name})."
            ),
        )

    norm, _ = normalize_phone_number(payload.phone_number)
    appt = Appointment(
        lead_id=payload.lead_id,
        call_record_id=payload.call_record_id,
        customer_name=sanitize_text(payload.customer_name, 180) or payload.customer_name,
        phone_number=norm or payload.phone_number.strip(),
        appointment_type=payload.appointment_type,
        scheduled_date=payload.scheduled_date,
        scheduled_time=payload.scheduled_time,
        duration_minutes=payload.duration_minutes,
        status="scheduled",
        assigned_staff=sanitize_text(payload.assigned_staff, 120) or "AIM Counselling Desk",
        notes=sanitize_text(payload.notes, 2000),
    )
    db.add(appt)

    if payload.lead_id:
        lead = db.query(Lead).filter(Lead.id == payload.lead_id).first()
        if lead and not lead.is_admission_confirmed:
            if payload.appointment_type == "Callback":
                lead.status = "Callback Requested"
            else:
                lead.status = "Visit Scheduled"

    db.commit()
    db.refresh(appt)
    log_audit(db, "appointment_created", "appointment", str(appt.id), {"type": appt.appointment_type, "date": appt.scheduled_date.isoformat()}, user=current_user, request=request)
    return _serialize_appointment(appt)


@router.put("/{appt_id}")
def update_appointment(
    appt_id: int,
    payload: AppointmentUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager", "operator")),
):
    appt = db.query(Appointment).filter(Appointment.id == appt_id).first()
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found.")

    new_date = payload.scheduled_date or appt.scheduled_date
    new_time = payload.scheduled_time or appt.scheduled_time
    new_dur = payload.duration_minutes or appt.duration_minutes
    new_staff = payload.assigned_staff or appt.assigned_staff
    new_status = payload.status or appt.status

    if new_status in ("scheduled", "confirmed", "rescheduled"):
        conflict = _check_double_booking(db, new_date, new_time, new_dur, new_staff, exclude_id=appt.id)
        if conflict:
            raise HTTPException(
                status_code=409,
                detail=f"Double booking prevented: {new_staff} already booked at {conflict.scheduled_time} on {new_date.isoformat()}.",
            )

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(appt, k, v)
    db.commit()
    db.refresh(appt)
    log_audit(db, "appointment_updated", "appointment", str(appt.id), {"status": appt.status}, user=current_user, request=request)
    return _serialize_appointment(appt)


@router.delete("/{appt_id}")
def delete_appointment(
    appt_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    appt = db.query(Appointment).filter(Appointment.id == appt_id).first()
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    db.delete(appt)
    db.commit()
    log_audit(db, "appointment_deleted", "appointment", str(appt_id), user=current_user, request=request)
    return {"deleted": True, "id": appt_id}
