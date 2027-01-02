"""Tests for Public Shareable Live Web AI Voice Call (/api/public/talk/{token})."""


def test_public_talk_flow_and_appointment_booking(client, admin_headers):
    lead = client.post(
        "/api/leads",
        headers=admin_headers,
        json={
            "full_name": "Dheeraj Test",
            "phone_number": "8897706151",
            "customer_type": "Education Lead",
            "preferred_language": "Telugu-English",
            "interested_course": "Python",
        },
    ).json()
    token = lead["talk_token"]
    assert token.startswith(f"aim-{lead['id']}-")

    # Public info endpoint requires NO auth token
    info = client.get(f"/api/public/talk/{token}")
    assert info.status_code == 200
    assert info.json()["customer"]["name"] == "Dheeraj Test"

    # Tampered token rejected
    assert client.get(f"/api/public/talk/aim-{lead['id']}-badtoken123456").status_code == 404

    # Start live web voice call
    started = client.post(f"/api/public/talk/{token}/start", json={"language": "English"}).json()
    call_id = started["call_id"]
    assert started["opening"]["reply"] == "Hello! Am I speaking with Dheeraj Test?"

    # Progress through phases -> confirm consultation -> verify DB appointment & call history
    client.post(f"/api/public/talk/{token}/message", json={"call_id": call_id, "message": "Yes, speaking!"})
    client.post(f"/api/public/talk/{token}/message", json={"call_id": call_id, "message": "Yes, I enquired about courses."})
    client.post(f"/api/public/talk/{token}/message", json={"call_id": call_id, "message": "For my own career growth in Python."})
    client.post(f"/api/public/talk/{token}/message", json={"call_id": call_id, "message": "Professional certification."})
    booked = client.post(f"/api/public/talk/{token}/message", json={"call_id": call_id, "message": "Tomorrow at 11 AM works!"}).json()

    assert booked["should_end_call"] is True
    assert booked["recorded_action"]["type"] == "book_consultation"

    # Appointment automatically saved in DB
    appts = client.get("/api/appointments", headers=admin_headers).json()
    assert any(a["customer_name"] == "Dheeraj Test" for a in appts)

    # Call saved in Call History
    call_rec = client.get(f"/api/calls/{call_id}", headers=admin_headers).json()
    assert call_rec["provider_name"] == "web_voice_call"
    assert call_rec["consultation_required"] is True


def test_quick_call_link_endpoint(client, admin_headers):
    res = client.post(
        "/api/leads/quick-call-link",
        headers=admin_headers,
        json={"full_name": "Quick Customer", "phone_number": "9848666777", "preferred_language": "Telugu"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["lead"]["phone_number"] == "+919848666777"
    assert data["talk_path"].startswith("/talk/aim-")

    # Calling again with same phone reuses existing lead without duplicating
    res2 = client.post(
        "/api/leads/quick-call-link",
        headers=admin_headers,
        json={"full_name": "Quick Customer", "phone_number": "9848666777", "preferred_language": "Telugu"},
    )
    assert res2.status_code == 200
    assert res2.json()["lead"]["id"] == data["lead"]["id"]


def test_public_universal_join_call_link(client, admin_headers):
    # Anyone tapping /call enters Name & Phone with NO admin auth required
    joined = client.post(
        "/api/public/talk/join",
        json={
            "full_name": "Broadcast Student Murali",
            "phone_number": "9849896951",
            "customer_type": "Education Lead",
            "preferred_language": "Telugu",
        },
    )
    assert joined.status_code == 200
    jdata = joined.json()
    assert jdata["talk_path"].startswith("/talk/aim-")

    # Returned token immediately loads customer info and starts live Alex call
    info = client.get(f"/api/public/talk/{jdata['talk_token']}")
    assert info.status_code == 200
    assert info.json()["customer"]["name"] == "Broadcast Student Murali"

    # Lead is automatically saved in Admin Dashboard with verified self-consent
    leads = client.get("/api/leads?search=9849896951", headers=admin_headers).json()["items"]
    assert len(leads) == 1
    assert leads[0]["consent_status"] == "verified"
    assert leads[0]["lead_source"] == "Public Call Link (/call)"
