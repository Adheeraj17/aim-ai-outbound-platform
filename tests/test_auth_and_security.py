"""Authentication, RBAC, and Audit Log tests."""


def test_health_check(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["agent"] == "Alex"


def test_unauthenticated_blocked(client):
    resp = client.get("/api/leads")
    assert resp.status_code == 401


def test_login_invalid_credentials(client):
    resp = client.post("/api/auth/login", json={"email": "admin@aimcomputers.in", "password": "WrongPassword!"})
    assert resp.status_code == 401


def test_login_and_rbac_enforcement(client, admin_headers):
    me = client.get("/api/auth/me", headers=admin_headers)
    assert me.status_code == 200
    assert me.json()["role"] == "admin"

    # Create viewer user
    created = client.post(
        "/api/auth/users",
        headers=admin_headers,
        json={"email": "viewer@aimcomputers.in", "full_name": "Viewer User", "password": "ViewerPass@2026", "role": "viewer"},
    )
    assert created.status_code == 201

    login_v = client.post("/api/auth/login", json={"email": "viewer@aimcomputers.in", "password": "ViewerPass@2026"})
    assert login_v.status_code == 200
    v_headers = {"Authorization": f"Bearer {login_v.json()['access_token']}"}

    # Viewer can read leads but cannot create leads or change compliance
    assert client.get("/api/leads", headers=v_headers).status_code == 200
    assert client.post("/api/leads", headers=v_headers, json={"full_name": "Test", "phone_number": "9849896951"}).status_code == 403
    assert client.put("/api/compliance/settings", headers=v_headers, json={"campaign_mode": "TEST_MOCK_ONLY"}).status_code == 403

    # Audit logs recorded
    logs = client.get("/api/auth/audit-logs", headers=admin_headers)
    assert logs.status_code == 200
    assert len(logs.json()) >= 2
