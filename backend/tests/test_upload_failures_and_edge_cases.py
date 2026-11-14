import datetime
import hashlib
import io
import math
from pathlib import Path
import pytest
from backend.app.db.models import Project, UploadSession, User, utc_now
from backend.app.modules.media.storage import LocalStorageDriver
from workers.activities.media_activities import (
    extract_audio_stream_activity,
    generate_proxy_video_activity,
)


@pytest.fixture
def auth_context(client):
    # Setup two separate owners to test authorization boundaries
    user_a = "owner_alice"
    client.post("/api/v1/auth/init", json={"username": user_a, "password": "Password123!", "email": "alice@test.com"})
    login_a = client.post("/api/v1/auth/login", json={"username": user_a, "password": "Password123!"})
    token_a = login_a.json()["session_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    proj_a = client.post(
        "/api/v1/projects",
        headers=headers_a,
        json={"name": "Alice Project", "project_type": "LONG_TO_SHORTS", "language": "ta-en"}
    )
    project_a_id = proj_a.json()["id"]

    return {
        "client": client,
        "token_a": token_a,
        "headers_a": headers_a,
        "project_a_id": project_a_id,
        "user_a_name": user_a,
    }


def test_out_of_order_and_duplicate_chunks(auth_context):
    client = auth_context["client"]
    headers = auth_context["headers_a"]
    project_id = auth_context["project_a_id"]

    fixture_path = Path("tests/fixtures/media/synthetic_test_short.mp4")
    data = fixture_path.read_bytes()
    file_size = len(data)
    chunk_size = 30 * 1024
    total_chunks = math.ceil(file_size / chunk_size)
    assert total_chunks >= 3

    # 1. Initialize upload session
    init_res = client.post(
        "/api/v1/media/upload/init",
        headers=headers,
        json={
            "project_id": project_id,
            "file_name": "test_order.mp4",
            "file_size_bytes": file_size,
            "chunk_size_bytes": chunk_size,
            "expected_sha256": "AUTHORITATIVE_SERVER",
        }
    )
    assert init_res.status_code == 201
    session_id = init_res.json()["session_id"]

    # 2. Upload Chunk 2 first (Out of order)
    c2_start = 2 * chunk_size
    c2_end = min(file_size, 3 * chunk_size)
    c2_data = data[c2_start:c2_end]
    c2_sha = hashlib.sha256(c2_data).hexdigest()

    c2_res = client.post(
        "/api/v1/media/upload/chunk",
        headers=headers,
        data={"session_id": session_id, "chunk_index": 2, "offset_bytes": c2_start, "chunk_sha256": c2_sha},
        files={"chunk_file": ("chunk_2.part", io.BytesIO(c2_data), "application/octet-stream")}
    )
    assert c2_res.status_code == 200

    # 3. Check status: chunk 2 should be in received_chunks, 0 and 1 in missing_chunks
    status_res = client.get(f"/api/v1/media/upload/status/{session_id}", headers=headers)
    assert status_res.status_code == 200
    st = status_res.json()
    assert 2 in st["received_chunks"]
    assert 0 in st["missing_chunks"]
    assert 1 in st["missing_chunks"]

    # 4. Upload duplicate of Chunk 2: should succeed idempotently without error
    c2_dup_res = client.post(
        "/api/v1/media/upload/chunk",
        headers=headers,
        data={"session_id": session_id, "chunk_index": 2, "offset_bytes": c2_start, "chunk_sha256": c2_sha},
        files={"chunk_file": ("chunk_2.part", io.BytesIO(c2_data), "application/octet-stream")}
    )
    assert c2_dup_res.status_code == 200

    # 5. Calling complete prematurely should fail with missing chunks details
    early_comp = client.post(f"/api/v1/media/upload/complete/{session_id}", headers=headers)
    assert early_comp.status_code == 400
    assert "missing" in early_comp.json()["detail"].lower()

    # 6. Upload Chunk 0 and Chunk 1 to finish
    for idx in [0, 1]:
        start = idx * chunk_size
        end = min(file_size, (idx + 1) * chunk_size)
        c_data = data[start:end]
        c_sha = hashlib.sha256(c_data).hexdigest()
        c_res = client.post(
            "/api/v1/media/upload/chunk",
            headers=headers,
            data={"session_id": session_id, "chunk_index": idx, "offset_bytes": start, "chunk_sha256": c_sha},
            files={"chunk_file": (f"chunk_{idx}.part", io.BytesIO(c_data), "application/octet-stream")}
        )
        assert c_res.status_code == 200

    # 7. Complete session with Authoritative Server-side checksum calculation
    comp_res = client.post(f"/api/v1/media/upload/complete/{session_id}", headers=headers)
    assert comp_res.status_code == 200
    res_data = comp_res.json()
    expected_full_sha = hashlib.sha256(data).hexdigest()
    assert res_data["sha256_hash"] == expected_full_sha


def test_session_ownership_boundary(auth_context, db_session):
    client = auth_context["client"]
    headers_a = auth_context["headers_a"]
    project_id = auth_context["project_a_id"]

    # Alice initializes session
    init_res = client.post(
        "/api/v1/media/upload/init",
        headers=headers_a,
        json={
            "project_id": project_id,
            "file_name": "alice_private.mp4",
            "file_size_bytes": 1024,
            "chunk_size_bytes": 1024,
            "expected_sha256": "0" * 64,
        }
    )
    session_id = init_res.json()["session_id"]

    # Create User B (Mallory) directly in DB
    user_b = User(username="mallory", hashed_password="hashed_pw", role="OWNER", is_active=True)
    db_session.add(user_b)
    db_session.commit()
    db_session.refresh(user_b)

    import uuid
    token_b = "mallory_session_token_" + str(uuid.uuid4())
    from backend.app.db.models import Session as DBSess
    db_sess_b = DBSess(user_id=user_b.id, session_token=token_b, expires_at=utc_now() + datetime.timedelta(days=1))
    db_session.add(db_sess_b)
    db_session.commit()
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Mallory attempts to view status of Alice's session -> 403 Forbidden
    st_res = client.get(f"/api/v1/media/upload/status/{session_id}", headers=headers_b)
    assert st_res.status_code == 403

    # Mallory attempts to cancel Alice's session -> 403 Forbidden
    can_res = client.post(f"/api/v1/media/upload/cancel/{session_id}", headers=headers_b)
    assert can_res.status_code == 403

    # Mallory attempts to upload a chunk to Alice's session -> 403 Forbidden
    up_res = client.post(
        "/api/v1/media/upload/chunk",
        headers=headers_b,
        data={"session_id": session_id, "chunk_index": 0, "offset_bytes": 0, "chunk_sha256": "0" * 64},
        files={"chunk_file": ("chunk.part", io.BytesIO(b"data"), "application/octet-stream")}
    )
    assert up_res.status_code == 403


def test_expired_upload_session_rejection(auth_context, db_session):
    client = auth_context["client"]
    headers = auth_context["headers_a"]
    project_id = auth_context["project_a_id"]

    init_res = client.post(
        "/api/v1/media/upload/init",
        headers=headers,
        json={
            "project_id": project_id,
            "file_name": "expired_test.mp4",
            "file_size_bytes": 1024,
            "chunk_size_bytes": 1024,
            "expected_sha256": "0" * 64,
        }
    )
    session_id = init_res.json()["session_id"]

    # Manually expire session in DB
    sess = db_session.query(UploadSession).filter(UploadSession.id == session_id).first()
    sess.expires_at = utc_now() - datetime.timedelta(hours=2)
    db_session.commit()

    # Upload chunk to expired session -> 400 Bad Request
    up_res = client.post(
        "/api/v1/media/upload/chunk",
        headers=headers,
        data={"session_id": session_id, "chunk_index": 0, "offset_bytes": 0, "chunk_sha256": "0" * 64},
        files={"chunk_file": ("chunk.part", io.BytesIO(b"data"), "application/octet-stream")}
    )
    assert up_res.status_code == 400
    assert "expired" in up_res.json()["detail"].lower()


def test_video_streaming_authentication_and_range_edge_cases(auth_context):
    client = auth_context["client"]
    headers = auth_context["headers_a"]
    token = auth_context["token_a"]
    project_id = auth_context["project_a_id"]

    fixture_path = Path("tests/fixtures/media/synthetic_test_short.mp4")
    data = fixture_path.read_bytes()
    file_size = len(data)
    file_sha = hashlib.sha256(data).hexdigest()

    # Upload video
    init_res = client.post(
        "/api/v1/media/upload/init",
        headers=headers,
        json={
            "project_id": project_id,
            "file_name": "stream_edge_case.mp4",
            "file_size_bytes": file_size,
            "chunk_size_bytes": file_size,
            "expected_sha256": file_sha,
        }
    )
    session_id = init_res.json()["session_id"]

    client.post(
        "/api/v1/media/upload/chunk",
        headers=headers,
        data={"session_id": session_id, "chunk_index": 0, "offset_bytes": 0, "chunk_sha256": file_sha},
        files={"chunk_file": ("chunk.part", io.BytesIO(data), "application/octet-stream")}
    )
    comp_res = client.post(f"/api/v1/media/upload/complete/{session_id}", headers=headers)
    media_id = comp_res.json()["id"]

    # 1. Unauthenticated streaming (clear cookies on testclient) -> HTTP 401
    client.cookies.clear()
    no_auth_res = client.get(f"/api/v1/media/{media_id}/stream")
    assert no_auth_res.status_code == 401

    # Query-string bearer credentials are rejected to avoid leaking sessions into logs/history.
    query_auth_res = client.get(f"/api/v1/media/{media_id}/stream?token={token}")
    assert query_auth_res.status_code == 401

    # Browser-compatible streaming uses the HttpOnly session cookie.
    client.cookies.set("creator_session", token)
    cookie_auth_res = client.get(f"/api/v1/media/{media_id}/stream")
    assert cookie_auth_res.status_code == 200
    assert len(cookie_auth_res.content) == file_size

    # 3. Valid Range request -> HTTP 206
    valid_range = client.get(
        f"/api/v1/media/{media_id}/stream",
        headers={"Range": "bytes=100-299"}
    )
    assert valid_range.status_code == 206
    assert valid_range.headers["content-length"] == "200"
    assert valid_range.headers["content-range"] == f"bytes 100-299/{file_size}"
    assert len(valid_range.content) == 200

    # 4. Out of bounds range -> HTTP 416
    oob_range = client.get(
        f"/api/v1/media/{media_id}/stream",
        headers={"Range": f"bytes={file_size + 100}-{file_size + 200}"}
    )
    assert oob_range.status_code == 416

    # 5. Start > End inverted range -> HTTP 416
    inverted_range = client.get(
        f"/api/v1/media/{media_id}/stream",
        headers={"Range": "bytes=500-100"}
    )
    assert inverted_range.status_code == 416

    # 6. Malformed range header -> HTTP 416
    malformed_range = client.get(
        f"/api/v1/media/{media_id}/stream",
        headers={"Range": "characters=0-100"}
    )
    assert malformed_range.status_code == 416


@pytest.mark.asyncio
async def test_temporal_activities_idempotency_and_caching():
    import uuid
    fixture_path = Path("tests/fixtures/media/synthetic_test_short.mp4")
    storage = LocalStorageDriver()
    unique_id = uuid.uuid4().hex[:8]
    storage_key = f"test_idempotency/fixture_{unique_id}.mp4"
    storage.save_file(fixture_path, storage_key)

    payload = {
        "storage_path": storage_key,
        "project_id": f"proj_idempotent_{unique_id}",
        "media_id": f"media_idem_{unique_id}",
        "expected_sha256": "authoritative_server"
    }

    # 1. First execution extracts audio
    res1 = await extract_audio_stream_activity(payload)
    assert res1["asset_type"] == "AUDIO_TRACK"
    assert res1["is_cached"] is False

    # 2. Second execution reuses existing audio asset idempotently
    res2 = await extract_audio_stream_activity(payload)
    assert res2["asset_type"] == "AUDIO_TRACK"
    assert res2["is_cached"] is True
    assert res2["sha256_hash"] == res1["sha256_hash"]

    # 3. First execution generates proxy
    proxy1 = await generate_proxy_video_activity(payload)
    assert proxy1["asset_type"] == "PROXY_720P"
    assert proxy1["is_cached"] is False

    # 4. Second execution reuses existing proxy asset idempotently
    proxy2 = await generate_proxy_video_activity(payload)
    assert proxy2["asset_type"] == "PROXY_720P"
    assert proxy2["is_cached"] is True
    assert proxy2["sha256_hash"] == proxy1["sha256_hash"]
