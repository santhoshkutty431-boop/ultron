import hashlib
import io
from pathlib import Path
import pytest


@pytest.fixture
def uploaded_media(client):
    unique_user = "media_tester_owner"
    client.post(
        "/api/v1/auth/init",
        json={"username": unique_user, "password": "SecurePassword123!", "email": "media_tester@creator.ai"}
    )
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"username": unique_user, "password": "SecurePassword123!"}
    )
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    token = login_resp.json()["session_token"]
    headers = {"Authorization": f"Bearer {token}"}

    proj_resp = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "Media API Test Project", "project_type": "LONG_TO_SHORTS", "language": "ta-en"}
    )
    assert proj_resp.status_code == 201
    project_id = proj_resp.json()["id"]

    # Upload test video
    fixture_path = Path("tests/fixtures/media/synthetic_test_short.mp4")
    data = fixture_path.read_bytes()
    file_sha = hashlib.sha256(data).hexdigest()

    init_res = client.post(
        "/api/v1/media/upload/init",
        headers=headers,
        json={
            "project_id": project_id,
            "file_name": "synthetic_test_short.mp4",
            "file_size_bytes": len(data),
            "chunk_size_bytes": len(data),
            "expected_sha256": file_sha,
        }
    )
    assert init_res.status_code == 201
    session_id = init_res.json()["session_id"]

    chunk_res = client.post(
        "/api/v1/media/upload/chunk",
        headers=headers,
        data={
            "session_id": session_id,
            "chunk_index": 0,
            "offset_bytes": 0,
            "chunk_sha256": file_sha,
        },
        files={"chunk_file": ("chunk_0.part", io.BytesIO(data), "application/octet-stream")}
    )
    assert chunk_res.status_code == 200

    comp_res = client.post(f"/api/v1/media/upload/complete/{session_id}", headers=headers)
    assert comp_res.status_code == 200
    media_id = comp_res.json()["id"]

    return {"client": client, "headers": headers, "project_id": project_id, "media_id": media_id, "file_size": len(data)}


def test_list_and_get_media_endpoints(uploaded_media):
    client = uploaded_media["client"]
    headers = uploaded_media["headers"]
    project_id = uploaded_media["project_id"]
    media_id = uploaded_media["media_id"]

    # List project media
    list_res = client.get(f"/api/v1/media/projects/{project_id}", headers=headers)
    assert list_res.status_code == 200
    items = list_res.json()
    assert len(items) >= 1
    assert items[0]["id"] == media_id

    # Get single media
    get_res = client.get(f"/api/v1/media/{media_id}", headers=headers)
    assert get_res.status_code == 200
    item = get_res.json()
    assert item["id"] == media_id
    assert item["project_id"] == project_id
    assert item["aspect_ratio"] == "9:16"


def test_media_streaming_with_range_requests(uploaded_media):
    client = uploaded_media["client"]
    media_id = uploaded_media["media_id"]
    file_size = uploaded_media["file_size"]

    # Full stream without Range header
    full_res = client.get(f"/api/v1/media/{media_id}/stream")
    assert full_res.status_code == 200
    assert full_res.headers["content-length"] == str(file_size)
    assert full_res.headers["accept-ranges"] == "bytes"

    # Partial Content with Range header: bytes=0-1023 (first 1024 bytes)
    range_res = client.get(
        f"/api/v1/media/{media_id}/stream",
        headers={"Range": "bytes=0-1023"}
    )
    assert range_res.status_code == 206
    assert range_res.headers["content-range"] == f"bytes 0-1023/{file_size}"
    assert range_res.headers["content-length"] == "1024"
    assert len(range_res.content) == 1024
