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
