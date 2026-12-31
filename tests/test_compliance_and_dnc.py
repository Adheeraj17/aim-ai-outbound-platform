"""Indian TRAI Compliance, Consent Verification, and Permanent DNC Enforcement tests."""


def test_default_compliance_mode_is_test_disabled(client, admin_headers):
    resp = client.get("/api/compliance/settings", headers=admin_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["campaign_mode"] == "TEST_DISABLED"
    assert data["readiness"]["production_ready"] is False

    # Cannot jump directly to PRODUCTION_ENABLED without TRAI prerequisites
    blocked = client.put(
        "/api/compliance/settings",
        headers=admin_headers,
        json={"campaign_mode": "PRODUCTION_ENABLED"},
    )
    assert blocked.status_code == 400
    assert "TRAI/DLT" in blocked.json()["detail"]


def test_unconsented_and_dnc_leads_cannot_be_called(client, admin_headers):
    # Create lead without verified consent
    lead = client.post(
        "/api/leads",
        headers=admin_headers,
        json={"full_name": "No Consent Lead", "phone_number": "9848012345", "consent_status": "pending"},
    ).json()

    # Attempt to call unconsented lead must fail
    call_fail = client.post(
        "/api/calling/initiate",
        headers=admin_headers,
        json={"lead_id": lead["id"], "execution_mode": "test_mock", "ignore_calling_hours": True},
    )
    assert call_fail.status_code == 400
    assert "consent" in call_fail.json()["detail"].lower()

    # Verify consent -> becomes Eligible
    verified = client.post(
        f"/api/leads/{lead['id']}/verify-consent",
        headers=admin_headers,
        json={"consent_evidence": "Signed institute inquiry card #45", "dnd_status": "clear"},
    )
    assert verified.status_code == 200
    assert verified.json()["status"] == "Eligible"

    # Mark DNC -> permanently suppressed and blocked from calls
    dnc = client.post(f"/api/leads/{lead['id']}/mark-dnc?reason=Opted+out", headers=admin_headers)
    assert dnc.status_code == 200
    assert dnc.json()["status"] == "Do Not Call"

    call_blocked = client.post(
        "/api/calling/initiate",
        headers=admin_headers,
        json={"lead_id": lead["id"], "execution_mode": "test_mock", "ignore_calling_hours": True},
    )
    assert call_blocked.status_code == 400
    assert "do not call" in call_blocked.json()["detail"].lower()
