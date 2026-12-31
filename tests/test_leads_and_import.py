"""Lead Management, CSV/Excel Import, Duplicate Detection, and Admission Verification tests."""
import io
import openpyxl


def test_lead_crud_and_phone_normalization(client, admin_headers):
    resp = client.post(
        "/api/leads",
        headers=admin_headers,
        json={
            "full_name": "Srinivas Rao",
            "phone_number": "9849896951",
            "customer_type": "Student",
            "preferred_language": "Telugu",
            "interested_course": "Python Programming",
        },
    )
    assert resp.status_code == 201
    lead = resp.json()
    assert lead["phone_number"] == "+919849896951"
    assert lead["status"] == "Consent Pending"
    assert lead["is_admission_confirmed"] is False

    # Too-short phone rejected by schema validation (422)
    too_short = client.post(
        "/api/leads",
        headers=admin_headers,
        json={"full_name": "Short Phone", "phone_number": "12345"},
    )
    assert too_short.status_code == 422

    # Non-Indian invalid 10-digit number (starts with 1) flagged as Invalid Number
    bad = client.post(
        "/api/leads",
        headers=admin_headers,
        json={"full_name": "Bad Phone", "phone_number": "1234567890"},
    )
    assert bad.status_code == 201
    assert bad.json()["status"] == "Invalid Number"

    # Manual admission verification updates conversion flag
    adm = client.post(
        f"/api/leads/{lead['id']}/confirm-admission",
        headers=admin_headers,
        json={"course_enrolled": "Python Programming", "verification_note": "Receipt #AIM-001"},
    )
    assert adm.status_code == 200
    assert adm.json()["is_admission_confirmed"] is True
    assert adm.json()["status"] == "Converted"


def test_csv_and_excel_bulk_import(client, admin_headers):
    csv_content = (
        "full_name,phone_number,customer_type,preferred_language,interested_course,consent_status\n"
        "Ananya Devi,9876543210,Student,Telugu,MS Office,pending\n"
        "Duplicate Ananya,9876543210,Student,Telugu,MS Office,pending\n"
        "Bad Number,00000,Other,English,,pending\n"
    )
    resp = client.post(
        "/api/leads/import",
        headers=admin_headers,
        files={"file": ("leads.csv", csv_content.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    summary = resp.json()
    assert summary["imported"] == 2
    assert summary["duplicates_skipped"] == 1
    assert summary["invalid_numbers"] == 1
    assert summary["consent_pending"] == 1

    # Excel import test
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["full_name", "phone_number", "customer_type", "preferred_language", "interested_course"])
    ws.append(["Ramesh Business", "9123456789", "Business Owner", "Telugu-English", ""])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    xl_resp = client.post(
        "/api/leads/import",
        headers=admin_headers,
        files={"file": ("biz.xlsx", buf.read(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert xl_resp.status_code == 200
    assert xl_resp.json()["imported"] == 1

    # CSV export works
    exp = client.get("/api/leads/export?format=csv", headers=admin_headers)
    assert exp.status_code == 200
    assert "Ananya Devi" in exp.text
