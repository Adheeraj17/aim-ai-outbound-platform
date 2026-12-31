"""Campaign Queue Controls, Duplicate Concurrent Call Prevention, and Compliance Mode Gate tests."""


def _create_eligible_lead(client, admin_headers, name: str, phone: str) -> dict:
    lead = client.post(
        "/api/leads",
        headers=admin_headers,
        json={"full_name": name, "phone_number": phone, "preferred_language": "Telugu"},
    ).json()
    client.post(
        f"/api/leads/{lead['id']}/verify-consent",
        headers=admin_headers,
        json={"consent_evidence": "Website inquiry form opt-in", "dnd_status": "clear"},
    )
    return lead


def test_duplicate_concurrent_call_prevented(client, admin_headers):
    lead = _create_eligible_lead(client, admin_headers, "Concurrent Test", "9848111222")

    first = client.post(
        "/api/calling/initiate",
        headers=admin_headers,
        json={"lead_id": lead["id"], "execution_mode": "test_mock", "ignore_calling_hours": True},
    )
    assert first.status_code == 200
    assert first.json()["is_test_call"] is True

    # Second concurrent call to the same lead MUST be prevented with HTTP 409
    second = client.post(
        "/api/calling/initiate",
        headers=admin_headers,
        json={"lead_id": lead["id"], "execution_mode": "test_mock", "ignore_calling_hours": True},
    )
    assert second.status_code == 409
    assert "already has an active" in second.json()["detail"].lower()


def test_campaign_lifecycle_controls(client, admin_headers):
    l1 = _create_eligible_lead(client, admin_headers, "Student One", "9848222333")
    l2 = client.post(
        "/api/leads",
        headers=admin_headers,
        json={"full_name": "Unconsented Two", "phone_number": "9848222444", "consent_status": "pending"},
    ).json()

    camp = client.post(
        "/api/campaigns",
        headers=admin_headers,
        json={
            "name": "Python Course Promotion",
            "objective": "Promote Python programming course in Tanuku",
            "segment_type": "education",
            "target_course": "Python Programming",
            "language": "Telugu",
            "execution_mode": "test_mock",
            "lead_ids": [l1["id"], l2["id"]],
        },
    )
    assert camp.status_code == 201
    c_data = camp.json()
    assert c_data["attached_eligible"] == 1
    assert c_data["skipped_ineligible"] == 1

    # Blocked while compliance mode is TEST_DISABLED
    start_blocked = client.post(f"/api/campaigns/{c_data['id']}/start?ignore_calling_hours=true", headers=admin_headers)
    assert start_blocked.status_code == 403

    # Switch to TEST_MOCK_ONLY -> start works
    client.put("/api/compliance/settings", headers=admin_headers, json={"campaign_mode": "TEST_MOCK_ONLY"})
    started = client.post(f"/api/campaigns/{c_data['id']}/start?ignore_calling_hours=true", headers=admin_headers)
    assert started.status_code == 200
    assert started.json()["dispatch"]["dispatched_count"] == 1

    # Pause, resume, stop
    assert client.post(f"/api/campaigns/{c_data['id']}/pause", headers=admin_headers).json()["status"] == "paused"
    assert client.post(f"/api/campaigns/{c_data['id']}/resume?ignore_calling_hours=true", headers=admin_headers).status_code == 200
    assert client.post(f"/api/campaigns/{c_data['id']}/stop", headers=admin_headers).json()["status"] == "stopped"
