"""Appointment Double-Booking Prevention & Honest Integration Status tests."""


def test_appointment_double_booking_prevented(client, admin_headers):
    payload = {
        "customer_name": "Lakshmi Narayana",
        "phone_number": "9848555666",
        "appointment_type": "Institute Visit",
        "scheduled_date": "2027-01-15",
        "scheduled_time": "11:00",
        "duration_minutes": 30,
        "assigned_staff": "AIM Counselling Desk",
    }
    r1 = client.post("/api/appointments", headers=admin_headers, json=payload)
    assert r1.status_code == 201
    appt_id = r1.json()["id"]

    # Overlapping slot for same staff must fail with HTTP 409
    r2 = client.post(
        "/api/appointments",
        headers=admin_headers,
        json={**payload, "customer_name": "Second Student", "scheduled_time": "11:15"},
    )
    assert r2.status_code == 409
    assert "double booking" in r2.json()["detail"].lower()

    # Confirm and cancel lifecycle
    assert client.put(f"/api/appointments/{appt_id}", headers=admin_headers, json={"status": "confirmed"}).json()["status"] == "confirmed"
    assert client.put(f"/api/appointments/{appt_id}", headers=admin_headers, json={"status": "cancelled"}).json()["status"] == "cancelled"

    # Once cancelled, slot becomes bookable again
    r3 = client.post("/api/appointments", headers=admin_headers, json={**payload, "customer_name": "Rebooked Student"})
    assert r3.status_code == 201


def test_unconfigured_integrations_reported_honestly(client, admin_headers):
    items = client.get("/api/integrations", headers=admin_headers).json()
    exotel = next(i for i in items if i["provider_name"] == "exotel")
    assert exotel["is_configured"] is False
    assert exotel["status_label"] == "Integration Not Configured"

    test_resp = client.post(f"/api/integrations/{exotel['id']}/test", headers=admin_headers).json()
    assert test_resp["test_result"]["ok"] is False
    assert "Integration Not Configured" in test_resp["test_result"]["message"]
