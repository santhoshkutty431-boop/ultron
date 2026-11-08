import hashlib
import io
import math
from pathlib import Path
import pytest
from backend.app.modules.media.ffprobe import FFprobeExtractor


@pytest.fixture
def test_context(client):
    unique_user = "uploader_owner"

    client.post(
        "/api/v1/auth/init",
        json={"username": unique_user, "password": "SecurePassword123!", "email": f"{unique_user}@creator.ai"}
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
        json={"name": "Upload Test Project", "project_type": "LONG_TO_SHORTS", "language": "ta-en"}
    )
    assert proj_resp.status_code == 201, f"Project creation failed: {proj_resp.text}"
    project_id = proj_resp.json()["id"]

    return {"headers": headers, "project_id": project_id, "token": token, "client": client}


def test_chunked_upload_and_resume_end_to_end(test_context):
    client = test_context["client"]
    headers = test_context["headers"]
    project_id = test_context["project_id"]

    fixture_path = Path("tests/fixtures/media/synthetic_test_short.mp4")
    assert fixture_path.is_file()
    video_bytes = fixture_path.read_bytes()
    file_size = len(video_bytes)
    file_sha256 = hashlib.sha256(video_bytes).hexdigest()

    # Chunk size: 30KB so we have multiple chunks
    chunk_size = 30 * 1024
    total_chunks = math.ceil(file_size / chunk_size)

    # 1. Init upload session
    init_res = client.post(
        "/api/v1/media/upload/init",
        headers=headers,
        json={
            "project_id": project_id,
            "file_name": "synthetic_test_short.mp4",
            "file_size_bytes": file_size,
            "chunk_size_bytes": chunk_size,
            "expected_sha256": file_sha256,
            "mime_type": "video/mp4",
        }
    )
    assert init_res.status_code == 201
    init_data = init_res.json()
    session_id = init_data["session_id"]
    assert init_data["total_chunks"] == total_chunks

    # 2. Upload Chunk 0
    chunk0_data = video_bytes[0:chunk_size]
    chunk0_sha = hashlib.sha256(chunk0_data).hexdigest()

    chunk0_res = client.post(
        "/api/v1/media/upload/chunk",
        headers=headers,
        data={
            "session_id": session_id,
            "chunk_index": 0,
            "offset_bytes": 0,
            "chunk_sha256": chunk0_sha,
        },
        files={"chunk_file": ("chunk_000000.part", io.BytesIO(chunk0_data), "application/octet-stream")}
    )
    assert chunk0_res.status_code == 200
    assert chunk0_res.json()["chunk_index"] == 0
    assert chunk0_res.json()["is_complete"] is False

    # 3. Test Resumption / Status check
    status_res = client.get(f"/api/v1/media/upload/status/{session_id}", headers=headers)
    assert status_res.status_code == 200
    status_data = status_res.json()
    assert 0 in status_data["received_chunks"]
    assert 1 in status_data["missing_chunks"]

    # 4. Upload Remaining Chunks
    for idx in range(1, total_chunks):
        start = idx * chunk_size
        end = min(file_size, (idx + 1) * chunk_size)
        c_data = video_bytes[start:end]
        c_sha = hashlib.sha256(c_data).hexdigest()

        c_res = client.post(
            "/api/v1/media/upload/chunk",
            headers=headers,
            data={
                "session_id": session_id,
                "chunk_index": idx,
                "offset_bytes": start,
                "chunk_sha256": c_sha,
            },
            files={"chunk_file": (f"chunk_{idx:06d}.part", io.BytesIO(c_data), "application/octet-stream")}
        )
        assert c_res.status_code == 200

    # 5. Complete Upload Session
    comp_res = client.post(f"/api/v1/media/upload/complete/{session_id}", headers=headers)
    assert comp_res.status_code == 200
    media_data = comp_res.json()

    assert media_data["sha256_hash"] == file_sha256
    assert media_data["duration_seconds"] >= 2.9
    assert media_data["width"] == 720
    assert media_data["height"] == 1280
    assert media_data["aspect_ratio"] == "9:16"
    assert media_data["status"] == "READY"


def test_chunk_checksum_mismatch_rejection(test_context):
    client = test_context["client"]
    headers = test_context["headers"]
    project_id = test_context["project_id"]

    init_res = client.post(
        "/api/v1/media/upload/init",
        headers=headers,
        json={
            "project_id": project_id,
            "file_name": "tamper_test.mp4",
            "file_size_bytes": 1000,
            "chunk_size_bytes": 1000,
            "expected_sha256": "0" * 64,
        }
    )
    session_id = init_res.json()["session_id"]

    fake_bytes = b"CORRUPTED BYTES"
    wrong_sha = "1" * 64

    # Upload chunk with wrong SHA-256
    res = client.post(
        "/api/v1/media/upload/chunk",
        headers=headers,
        data={
            "session_id": session_id,
            "chunk_index": 0,
            "offset_bytes": 0,
            "chunk_sha256": wrong_sha,
        },
        files={"chunk_file": ("chunk_0.part", io.BytesIO(fake_bytes), "application/octet-stream")}
    )
    assert res.status_code == 400
    assert "checksum mismatch" in res.json()["detail"].lower()


def test_upload_session_cancellation(test_context):
    client = test_context["client"]
    headers = test_context["headers"]
    project_id = test_context["project_id"]

    init_res = client.post(
        "/api/v1/media/upload/init",
        headers=headers,
        json={
            "project_id": project_id,
            "file_name": "cancel_test.mp4",
            "file_size_bytes": 5000,
            "chunk_size_bytes": 2500,
            "expected_sha256": "a" * 64,
        }
    )
    session_id = init_res.json()["session_id"]

    # Cancel
    cancel_res = client.post(f"/api/v1/media/upload/cancel/{session_id}", headers=headers)
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "CANCELLED"

    # Cannot upload to cancelled session
    chunk_res = client.post(
        "/api/v1/media/upload/chunk",
        headers=headers,
        data={
            "session_id": session_id,
            "chunk_index": 0,
            "offset_bytes": 0,
            "chunk_sha256": hashlib.sha256(b"123").hexdigest(),
        },
        files={"chunk_file": ("chunk_0.part", io.BytesIO(b"123"), "application/octet-stream")}
    )
    assert chunk_res.status_code == 400
