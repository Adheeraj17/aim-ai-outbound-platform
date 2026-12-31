"""Indian Telecom Regulatory Compliance (TRAI / DoT / DLT / DND / DPDP) Engine."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import re
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session

from database.models import CallRecord, ComplianceSettings, DoNotCallEntry, Lead

IST_OFFSET = timezone(timedelta(hours=5, minutes=30))
INDIAN_MOBILE_RE = re.compile(r"^\+91[6-9]\d{9}$")
E164_RE = re.compile(r"^\+\d{10,15}$")


def normalize_phone_number(raw: str) -> Tuple[Optional[str], Optional[str]]:
    """Normalize Indian or E.164 phone numbers. Returns (normalized, error_reason)."""
    if not raw:
        return None, "Phone number is empty"
    digits = re.sub(r"[^\d+]", "", str(raw).strip())
    if digits.startswith("+"):
        cleaned = digits
    elif len(digits) == 10 and digits[0] in "6789":
        cleaned = f"+91{digits}"
    elif len(digits) == 11 and digits.startswith("0") and digits[1] in "6789":
        cleaned = f"+91{digits[1:]}"
    elif len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
        cleaned = f"+{digits}"
    else:
        return None, f"Invalid Indian phone number format: {raw}"

    if cleaned.startswith("+91") and not INDIAN_MOBILE_RE.match(cleaned):
        return None, f"Invalid Indian mobile number: {cleaned}"
    if not E164_RE.match(cleaned):
        return None, f"Invalid E.164 phone number: {cleaned}"
    return cleaned, None


def get_ist_now() -> datetime:
    return datetime.now(IST_OFFSET)


@dataclass
class EligibilityResult:
    eligible: bool
    reasons: List[str] = field(default_factory=list)
    normalized_phone: Optional[str] = None


def get_compliance_settings(db: Session) -> ComplianceSettings:
    cfg = db.query(ComplianceSettings).first()
    if cfg:
        return cfg
    cfg = ComplianceSettings(campaign_mode="TEST_DISABLED")
    db.add(cfg)
    db.commit()
    db.refresh(cfg)
    return cfg


def evaluate_production_readiness(settings: ComplianceSettings) -> dict:
    """Evaluate whether all Indian TRAI/DLT/provider gates pass for real production outbound calling."""
    checks = [
        {
            "key": "dlt_entity_id",
            "label": "TRAI DLT Entity ID Registered",
            "passed": bool(settings.trai_dlt_entity_id and settings.trai_dlt_entity_id.strip()),
            "detail": settings.trai_dlt_entity_id or "Not configured",
        },
        {
            "key": "telemarketer_id",
            "label": "Registered Telemarketer (TM) ID Configured",
            "passed": bool(settings.trai_telemarketer_id and settings.trai_telemarketer_id.strip()),
            "detail": settings.trai_telemarketer_id or "Not configured",
        },
        {
            "key": "number_series",
            "label": "Designated Commercial Number Series (140 or 1600)",
            "passed": settings.registered_number_series in ("140_series", "1600_series") and bool(settings.registered_caller_id),
            "detail": f"{settings.registered_number_series} / {settings.registered_caller_id or 'No caller ID'}",
        },
        {
            "key": "auto_dialer_declared",
            "label": "Auto-Dialer / AI Voice Call Declared to Access Provider",
            "passed": bool(settings.auto_dialer_declared),
            "detail": "Declared" if settings.auto_dialer_declared else "Declaration pending",
        },
        {
            "key": "provider_approved",
            "label": "Authorized Indian Telephony Provider Verified & Approved",
            "passed": bool(settings.provider_approval_verified),
            "detail": "Verified" if settings.provider_approval_verified else "Pending provider approval",
        },
        {
            "key": "dnd_and_consent",
            "label": "DND Scrubbing & Verifiable Consent Enforcement Enabled",
            "passed": bool(settings.dnd_scrubbing_enabled and settings.require_verifiable_consent),
            "detail": "Enforced" if (settings.dnd_scrubbing_enabled and settings.require_verifiable_consent) else "Disabled",
        },
        {
            "key": "ai_disclosure",
            "label": "Mandatory AI Assistant Identity Disclosure Enabled",
            "passed": bool(settings.ai_disclosure_required),
            "detail": "Enforced" if settings.ai_disclosure_required else "Disabled",
        },
    ]
    all_passed = all(c["passed"] for c in checks)
    return {
        "campaign_mode": settings.campaign_mode,
        "production_ready": all_passed and settings.campaign_mode == "PRODUCTION_ENABLED",
        "all_prerequisites_passed": all_passed,
        "checks": checks,
    }


def check_lead_call_eligibility(
    db: Session,
    lead: Lead,
    execution_mode: str = "test_mock",
    ignore_calling_hours: bool = False,
    now_ist: Optional[datetime] = None,
) -> EligibilityResult:
    """Strict eligibility and Indian TRAI compliance check before any outbound call."""
    reasons: List[str] = []
    compliance = get_compliance_settings(db)

    # 1. Campaign mode gate
    if compliance.campaign_mode == "TEST_DISABLED" and execution_mode == "production":
        reasons.append("Campaign mode is TEST_DISABLED. Complete TRAI/DLT compliance verification before enabling production calls.")
    if execution_mode == "production":
        readiness = evaluate_production_readiness(compliance)
        if not readiness["production_ready"]:
            reasons.append("Production calling prerequisites (TRAI DLT, 140/1600 series, provider approval, PRODUCTION_ENABLED mode) are not met.")

    # 2. Phone validation
    normalized, phone_err = normalize_phone_number(lead.phone_number)
    if phone_err or not normalized:
        reasons.append(phone_err or "Invalid phone number")
        return EligibilityResult(eligible=False, reasons=reasons, normalized_phone=None)

    # 3. Permanent Do Not Call suppression check
    dnc_entry = db.query(DoNotCallEntry).filter(DoNotCallEntry.phone_number == normalized).first()
    if dnc_entry or lead.status == "Do Not Call":
        reasons.append("Phone number is on the permanent Do Not Call (DNC) suppression list.")

    # 4. Lead status check
    if lead.status in ("Invalid Number", "Not Interested", "Converted"):
        reasons.append(f"Lead status '{lead.status}' is not eligible for outbound calling.")

    # 5. Verifiable consent check
    if compliance.require_verifiable_consent:
        if lead.consent_status != "verified":
            reasons.append(f"Verifiable customer consent is required (current consent_status='{lead.consent_status}').")
        elif not lead.consent_timestamp:
            reasons.append("Consent timestamp is missing.")

    # 6. TRAI DND preference check
    if compliance.dnd_scrubbing_enabled and lead.dnd_status == "registered_dnd":
        reasons.append("Customer is registered on TRAI DND without promotional override consent.")

    # 7. Calling hours check (TRAI 9:00 AM - 9:00 PM IST)
    if not ignore_calling_hours:
        current_ist = now_ist or get_ist_now()
        hour = current_ist.hour
        if hour < compliance.permitted_start_hour_ist or hour >= compliance.permitted_end_hour_ist:
            reasons.append(
                f"Outside permitted Indian calling hours ({compliance.permitted_start_hour_ist:02d}:00 - "
                f"{compliance.permitted_end_hour_ist:02d}:00 IST; current IST hour: {hour:02d}:00)."
            )

    # 8. Frequency cap (max calls per lead per week)
    one_week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    recent_calls = (
        db.query(CallRecord)
        .filter(
            CallRecord.lead_id == lead.id,
            CallRecord.started_at >= one_week_ago,
            CallRecord.call_status != "failed",
        )
        .count()
    )
    if recent_calls >= compliance.max_calls_per_lead_per_week:
        reasons.append(
            f"Weekly call frequency limit reached ({recent_calls}/{compliance.max_calls_per_lead_per_week} calls in last 7 days)."
        )

    return EligibilityResult(eligible=len(reasons) == 0, reasons=reasons, normalized_phone=normalized)


def add_to_dnc_list(
    db: Session,
    phone_number: str,
    reason: str,
    source: str = "customer_opt_out",
    lead_id: Optional[int] = None,
    created_by: str = "system",
) -> DoNotCallEntry:
    """Permanently suppress a phone number and mark all matching leads as Do Not Call."""
    normalized, _ = normalize_phone_number(phone_number)
    target = normalized or phone_number.strip()

    existing = db.query(DoNotCallEntry).filter(DoNotCallEntry.phone_number == target).first()
    if not existing:
        existing = DoNotCallEntry(
            phone_number=target,
            reason=reason,
            source=source,
            lead_id=lead_id,
            created_by=created_by,
        )
        db.add(existing)

    # Suppress all leads matching this phone number
    matching_leads = db.query(Lead).filter(Lead.phone_number == target).all()
    for ld in matching_leads:
        ld.status = "Do Not Call"
        ld.consent_status = "revoked"
        ld.notes = ((ld.notes or "") + f"\n[DNC Added: {reason}]").strip()

    db.commit()
    db.refresh(existing)
    return existing
