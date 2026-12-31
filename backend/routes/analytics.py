"""Analytics & Reporting — Accurate DB-driven Metrics and CSV/Excel Exports."""
from collections import defaultdict
import csv
import io
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
import openpyxl
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from database.models import Appointment, CallRecord, Campaign, Lead, User
from database.session import get_db

router = APIRouter(prefix="/api/analytics", tags=["Analytics & Reports"])

ANSWERED_OUTCOMES = {
    "Answered", "Interested", "Not Interested", "Callback Requested",
    "Visit Requested", "Wrong Number", "Opted Out",
}


def _compute_analytics(db: Session) -> dict:
    leads = db.query(Lead).all()
    calls = db.query(CallRecord).all()
    campaigns = db.query(Campaign).all()
    appointments = db.query(Appointment).all()

    total_calls = len(calls)
    answered_calls = sum(1 for c in calls if c.outcome in ANSWERED_OUTCOMES or c.call_status in ("answered", "completed"))
    missed_calls = sum(1 for c in calls if c.outcome in ("No Answer", "Busy", "Failed") or c.call_status in ("no_answer", "busy", "failed"))
    interested_customers = sum(1 for c in calls if c.outcome in ("Interested", "Visit Requested"))
    not_interested_customers = sum(1 for c in calls if c.outcome in ("Not Interested", "Opted Out"))
    callback_requests = sum(1 for c in calls if c.outcome == "Callback Requested")
    visits_scheduled = sum(
        1 for a in appointments
        if a.appointment_type in ("Institute Visit", "Course Counselling", "Course Admission Discussion") and a.status != "cancelled"
    )
    # Only manually verified admissions count as converted!
    leads_converted = sum(1 for l in leads if l.is_admission_confirmed)
    conversion_percentage = round((leads_converted / len(leads)) * 100, 2) if leads else 0.0
    durations = [c.duration_seconds for c in calls if (c.duration_seconds or 0) > 0]
    avg_call_duration = round(sum(durations) / len(durations), 1) if durations else 0.0

    # Campaign-wise performance
    campaign_perf = []
    for camp in campaigns:
        c_calls = [c for c in calls if c.campaign_id == camp.id]
        c_ans = sum(1 for c in c_calls if c.outcome in ANSWERED_OUTCOMES or c.call_status == "completed")
        c_int = sum(1 for c in c_calls if c.outcome in ("Interested", "Visit Requested", "Callback Requested"))
        campaign_perf.append(
            {
                "campaign_id": camp.id,
                "campaign_name": camp.name,
                "status": camp.status,
                "total_calls": len(c_calls),
                "answered_calls": c_ans,
                "interested": c_int,
                "answer_rate": round((c_ans / len(c_calls)) * 100, 1) if c_calls else 0.0,
            }
        )

    # Course-wise interest
    course_counts = defaultdict(lambda: {"leads": 0, "interested": 0, "admissions": 0})
    for l in leads:
        course = l.interested_course or ("Software Solutions" if l.customer_type == "Business Owner" else "General / Undecided")
        course_counts[course]["leads"] += 1
        if l.status in ("Interested", "Visit Scheduled", "Callback Requested", "Converted"):
            course_counts[course]["interested"] += 1
        if l.is_admission_confirmed:
            course_counts[course]["admissions"] += 1

    course_interest = [{"course": k, **v} for k, v in sorted(course_counts.items(), key=lambda x: x[1]["leads"], reverse=True)]

    # Language-wise performance
    lang_map = defaultdict(lambda: {"calls": 0, "answered": 0, "interested": 0})
    for c in calls:
        lang = c.detected_language or "Telugu"
        lang_map[lang]["calls"] += 1
        if c.outcome in ANSWERED_OUTCOMES or c.call_status == "completed":
            lang_map[lang]["answered"] += 1
        if c.outcome in ("Interested", "Visit Requested", "Callback Requested"):
            lang_map[lang]["interested"] += 1
    language_performance = [{"language": k, **v} for k, v in lang_map.items()]

    # Outcome breakdown
    outcome_counts = defaultdict(int)
    for c in calls:
        outcome_counts[c.outcome or c.call_status] += 1
    outcomes = [{"outcome": k, "count": v} for k, v in outcome_counts.items()]

    # Daily & Monthly trends
    daily_map = defaultdict(lambda: {"calls": 0, "answered": 0, "interested": 0})
    monthly_map = defaultdict(lambda: {"calls": 0, "answered": 0, "interested": 0})
    for c in calls:
        if not c.started_at:
            continue
        dk = c.started_at.strftime("%Y-%m-%d")
        mk = c.started_at.strftime("%Y-%m")
        for m, key in ((daily_map, dk), (monthly_map, mk)):
            m[key]["calls"] += 1
            if c.outcome in ANSWERED_OUTCOMES or c.call_status == "completed":
                m[key]["answered"] += 1
            if c.outcome in ("Interested", "Visit Requested", "Callback Requested"):
                m[key]["interested"] += 1

    return {
        "summary": {
            "total_leads": len(leads),
            "total_calls": total_calls,
            "answered_calls": answered_calls,
            "missed_calls": missed_calls,
            "interested_customers": interested_customers,
            "not_interested_customers": not_interested_customers,
            "callback_requests": callback_requests,
            "visits_scheduled": visits_scheduled,
            "leads_converted": leads_converted,
            "conversion_percentage": conversion_percentage,
            "avg_call_duration": avg_call_duration,
        },
        "campaign_performance": campaign_perf,
        "course_interest": course_interest,
        "language_performance": language_performance,
        "outcome_breakdown": outcomes,
        "daily_trends": [{"date": k, **v} for k, v in sorted(daily_map.items())[-30:]],
        "monthly_trends": [{"month": k, **v} for k, v in sorted(monthly_map.items())[-12:]],
    }


@router.get("/summary")
def get_analytics_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _compute_analytics(db)


@router.get("/export")
def export_analytics(
    format: str = Query(default="csv", pattern="^(csv|xlsx)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    data = _compute_analytics(db)

    if format == "xlsx":
        wb = openpyxl.Workbook()
        ws1 = wb.active
        ws1.title = "Summary"
        ws1.append(["Metric", "Value"])
        for k, v in data["summary"].items():
            ws1.append([k.replace("_", " ").title(), v])

        ws2 = wb.create_sheet("Campaign Performance")
        ws2.append(["Campaign", "Status", "Total Calls", "Answered", "Interested", "Answer Rate (%)"])
        for row in data["campaign_performance"]:
            ws2.append([row["campaign_name"], row["status"], row["total_calls"], row["answered_calls"], row["interested"], row["answer_rate"]])

        ws3 = wb.create_sheet("Course Interest")
        ws3.append(["Course / Segment", "Total Leads", "Interested", "Verified Admissions"])
        for row in data["course_interest"]:
            ws3.append([row["course"], row["leads"], row["interested"], row["admissions"]])

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=aim_computers_analytics.xlsx"},
        )

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Section", "Metric / Name", "Value 1", "Value 2", "Value 3"])
    for k, v in data["summary"].items():
        writer.writerow(["Summary", k, v, "", ""])
    for row in data["campaign_performance"]:
        writer.writerow(["Campaign", row["campaign_name"], row["total_calls"], row["answered_calls"], row["interested"]])
    for row in data["course_interest"]:
        writer.writerow(["Course", row["course"], row["leads"], row["interested"], row["admissions"]])

    return StreamingResponse(
        iter([out.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=aim_computers_analytics.csv"},
    )
