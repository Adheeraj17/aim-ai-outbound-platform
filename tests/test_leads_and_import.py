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


def test_csv_import_auto_send_whatsapp_honest_and_mocked_delivery(client, admin_headers, monkeypatch):
    # 1. Put one number on permanent DNC list
    client.post("/api/compliance/dnc", headers=admin_headers, json={"phone_number": "9848900002", "reason": "Opted out"})

    csv_content = (
        "full_name,phone_number,customer_type,preferred_language\n"
        "Auto WhatsApp Student,9848900001,Education Lead,Telugu\n"
        "Blocked DNC Student,9848900002,Education Lead,Telugu\n"
    )

    # Without WhatsApp API credentials configured -> MUST honestly report api_not_configured (never fake sent!)
    r_unconf = client.post(
        "/api/leads/import?auto_send_whatsapp=true&mark_uploaded_consent_verified=true",
        headers=admin_headers,
        files={"file": ("batch1.csv", csv_content.encode("utf-8"), "text/csv")},
    )
    assert r_unconf.status_code == 200
    d1 = r_unconf.json()
    assert d1["whatsapp_auto_sent"] == 0
    assert d1["whatsapp_api_not_configured"] == 1
    assert d1["whatsapp_skipped"] == 1  # DNC skipped!

    # 2. With a real configured WhatsApp provider -> automatically sends personalized /talk/{token} link on upload!
    sent_payloads = []

    class FakeConfiguredMetaProvider:
        provider_name = "meta"
        def is_configured(self):
            return True
        async def send_course_details(self, to_number, message_text, permission_granted, template_params=None):
            sent_payloads.append((to_number, message_text))
            return {"ok": True, "status": "sent", "message_id": "wamid.test123", "message": "Sent"}

    monkeypatch.setattr("backend.routes.leads._get_active_whatsapp_provider", lambda db: FakeConfiguredMetaProvider())

    csv_content2 = "full_name,phone_number,customer_type,preferred_language\nVerified Auto Student,9848900003,Education Lead,English\n"
    r_sent = client.post(
        "/api/leads/import?auto_send_whatsapp=true&mark_uploaded_consent_verified=true",
        headers=admin_headers,
        files={"file": ("batch2.csv", csv_content2.encode("utf-8"), "text/csv")},
    )
    assert r_sent.status_code == 200
    d2 = r_sent.json()
    assert d2["whatsapp_auto_sent"] == 1
    assert len(sent_payloads) == 1
    assert sent_payloads[0][0] == "+919848900003"
    assert "/talk/aim-" in sent_payloads[0][1]


def test_csv_import_auto_send_free_gmail(client, admin_headers, monkeypatch):
    # Status endpoint works cleanly when unconfigured
    monkeypatch.setattr(
        "backend.routes.leads.get_email_transport_info",
        lambda: {"configured": False, "transport": "none", "sender": None, "status_label": "Email Dispatch Not Configured"},
    )
    st = client.get("/api/leads/email-status", headers=admin_headers)
    assert st.status_code == 200
    assert st.json()["configured"] is False

    # Status endpoint reports HTTPS Apps Script relay cleanly when configured
    monkeypatch.setattr(
        "backend.routes.leads.get_email_transport_info",
        lambda: {
            "configured": True,
            "transport": "google_apps_script_https",
            "sender": "amktnk@gmail.com",
            "status_label": "Free Gmail HTTPS Relay Active (amktnk@gmail.com)",
        },
    )
    st2 = client.get("/api/leads/email-status", headers=admin_headers)
    assert st2.status_code == 200
    assert st2.json()["configured"] is True
    assert st2.json()["transport"] == "google_apps_script_https"

    emailed = []

    async def fake_send_email(to_email, customer_name, talk_url, language="Telugu"):
        emailed.append((to_email, customer_name, talk_url))
        return {"ok": True, "status": "email_sent", "message": f"Sent to {to_email}"}

    monkeypatch.setattr("backend.routes.leads.send_call_link_email", fake_send_email)
    monkeypatch.setattr("backend.routes.leads.is_smtp_configured", lambda: True)

    csv_data = (
        "full_name,phone_number,email,customer_type,preferred_language\n"
        "Dheeraj Mail,8897706151,dheeraj@example.com,Education Lead,Telugu\n"
        "Murali Mail,9849896951,murali@example.com,Education Lead,Telugu\n"
    )
    resp = client.post(
        "/api/leads/import?auto_send_email=true&mark_uploaded_consent_verified=true",
        headers=admin_headers,
        files={"file": ("emails.csv", csv_data.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["email_auto_sent"] == 2
    assert len(emailed) == 2
    assert emailed[0][0] == "dheeraj@example.com"
    assert "/talk/aim-" in emailed[0][2]
