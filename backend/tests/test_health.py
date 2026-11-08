def test_health_check(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert data["app_name"] == "CREATOR OS"
    assert "services" in data
    assert data["services"]["database"]["status"] == "UP"
    assert data["services"]["ffmpeg"]["status"] == "UP"


def test_version_endpoint(client):
    response = client.get("/api/v1/version")
    assert response.status_code == 200
    data = response.json()
    assert data["version"] == "0.1.0"
