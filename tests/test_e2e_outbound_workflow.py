"""End-to-End Outbound Calling Workflow Test (Section 17).

Workflow verified:
1. Import a test lead via CSV
2. Verify customer consent
3. Enable TEST_MOCK_ONLY and start a test campaign
4. Simulate telephony voice webhook turn(s) with Alex
5. Simulate telephony status completion webhook
6. Confirm transcript saved, AI summary generated, lead status updated
7. Confirm live dashboard overview & analytics reflect real DB records
"""


def test_complete_end_to_end_outbound_workflow(client, admin_headers):
    # 1. Import test lead via CSV
    csv_data = (
        "full_name,phone_number,customer_type,preferred_language,interested_course\n"
        "E2E Student Teja,9848999000,Student,Telugu,Python Programming\n"
    )
    imp = client.post(
        "/api/leads/import",
        headers=admin_headers,
        files={"file": ("e2e.csv", csv_data.encode("utf-8"), "text/csv")},
    )
    assert imp.status_code == 200
    assert imp.json()["imported"] == 1

    leads = client.get("/api/leads?search=Teja", headers=admin_headers).json()["items"]
    assert len(leads) == 1
    lead_id = leads[0]["id"]
    assert leads[0]["status"] == "Consent Pending"

    # 2. Verify consent
    ver = client.post(
        f"/api/leads/{lead_id}/verify-consent",
        headers=admin_headers,
        json={"consent_evidence": "E2E signed institute registration form #99", "dnd_status": "clear"},
    )
    assert ver.status_code == 200
    assert ver.json()["status"] == "Eligible"

    # 3. Enable TEST_MOCK_ONLY and start test campaign
    comp = client.put("/api/compliance/settings", headers=admin_headers, json={"campaign_mode": "TEST_MOCK_ONLY"})
    assert comp.status_code == 200

    camp = client.post(
        "/api/campaigns",
        headers=admin_headers,
        json={
            "name": "E2E Python Campaign",
            "objective": "Verify full AI outbound flow",
            "segment_type": "education",
            "target_course": "Python Programming",
            "language": "Telugu",
            "execution_mode": "test_mock",
            "lead_ids": [lead_id],
        },
    ).json()

    start = client.post(f"/api/campaigns/{camp['id']}/start?ignore_calling_hours=true", headers=admin_headers)
    assert start.status_code == 200
    dispatched = start.json()["dispatch"]["dispatched"]
    assert len(dispatched) == 1
    call_id = dispatched[0]["call_record_id"]
    assert dispatched[0]["is_test_call"] is True

    # 4. Simulate telephony webhook turns following the 5-phase script
    wh1 = client.post(
        f"/api/webhooks/mock/voice?call_record_id={call_id}",
        json={"call_record_id": call_id, "customer_speech": "అవును, నేను మాట్లాడుతున్నాను. Python course నేర్చుకోవాలనుకుంటున్నాను."},
    )
    assert wh1.status_code == 200
    assert wh1.json()["action"] == "gather"

    wh2 = client.post(
        f"/api/webhooks/mock/voice?call_record_id={call_id}",
        json={"call_record_id": call_id, "customer_speech": "Yes, please book the free consultation for tomorrow at 11 AM."},
    )
    assert wh2.status_code == 200
    assert wh2.json()["nlu"]["consultation_requested"] is True

    # 5. Simulate telephony completion status webhook
    wh_done = client.post(
        f"/api/webhooks/mock/status?call_record_id={call_id}",
        json={"call_record_id": call_id, "call_status": "completed", "duration_seconds": 74},
    )
    assert wh_done.status_code == 200
    assert wh_done.json()["finalized"] is True
    assert wh_done.json()["summary"]["outcome"] == "Visit Requested"

    # 6. Verify transcript, summary, and updated lead status
    call_detail = client.get(f"/api/calls/{call_id}", headers=admin_headers).json()
    assert len(call_detail["transcript"]) >= 5
    assert "Visit Requested" in call_detail["summary"]
    assert call_detail["duration_seconds"] == 74

    lead_after = client.get(f"/api/leads/{lead_id}", headers=admin_headers).json()
    assert lead_after["status"] == "Visit Scheduled"
    assert lead_after["is_admission_confirmed"] is False  # Interested/Visit != Confirmed Admission!

    # 7. Verify dashboard overview & analytics reflect real DB metrics
    overview = client.get("/api/dashboard/overview", headers=admin_headers).json()["metrics"]
    assert overview["total_leads"] == 1
    assert overview["calls_attempted"] == 1
    assert overview["calls_answered"] == 1
    assert overview["successful_conversations"] == 1
    assert overview["interested_customers"] == 1
    assert overview["admissions_confirmed"] == 0

    analytics = client.get("/api/analytics/summary", headers=admin_headers).json()
    assert analytics["summary"]["total_calls"] == 1
    assert analytics["summary"]["leads_converted"] == 0
