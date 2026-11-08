import hashlib
from pathlib import Path
import pytest
from backend.app.db.models import EditDecisionList, Project, SourceMedia, User
from backend.app.modules.media.storage import LocalStorageDriver
from backend.app.modules.rendering.qa_verifier import QAReport
from backend.app.modules.rendering.version_manager import VersionManager


@pytest.fixture
def render_auth_context(client, db_session):
    # Setup Alice
    user_a = "alice_renderer"
    client.post("/api/v1/auth/init", json={"username": user_a, "password": "Password123!", "email": "alice@render.com"})
    login_a = client.post("/api/v1/auth/login", json={"username": user_a, "password": "Password123!"})
    token_a = login_a.json()["session_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    proj_a = client.post(
        "/api/v1/projects",
        headers=headers_a,
        json={"name": "Alice Studio", "project_type": "LONG_TO_SHORTS", "language": "ta"}
    )
    project_a_id = proj_a.json()["id"]

    # Setup User B
    import uuid
    import datetime
    from backend.app.db.models import Session as DBSess, utc_now
    user_b = User(username="bob_intruder", hashed_password="hashed_pw_b", role="OWNER", is_active=True)
    db_session.add(user_b)
    db_session.commit()
    db_session.refresh(user_b)

    token_b = "bob_token_" + str(uuid.uuid4())
    db_sess_b = DBSess(user_id=user_b.id, session_token=token_b, expires_at=utc_now() + datetime.timedelta(days=1))
    db_session.add(db_sess_b)
    db_session.commit()
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Ingest fixture video
    fixture_path = Path("tests/fixtures/media/synthetic_test_short.mp4")
    storage = LocalStorageDriver()
    storage_rel_path = f"projects/{project_a_id}/media/render_test_source.mp4"
    storage.save_bytes(fixture_path.read_bytes(), storage_rel_path)

    media = SourceMedia(
        project_id=project_a_id,
        file_name="render_test_source.mp4",
        file_size_bytes=fixture_path.stat().st_size,
        storage_path=storage_rel_path,
        sha256_hash="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        mime_type="video/mp4",
        duration_seconds=3.0,
        width=720,
        height=1280,
        aspect_ratio="9:16",
        frame_rate=30.0,
        video_codec="h264",
        audio_codec="aac",
        audio_channels=1,
        audio_sample_rate=44100,
        status="READY"
    )
    db_session.add(media)
    db_session.commit()
    db_session.refresh(media)

    return {
        "client": client,
        "headers_a": headers_a,
        "headers_b": headers_b,
        "project_a_id": project_a_id,
        "media_a_id": media.id,
    }


def test_edl_and_render_lifecycle_end_to_end(render_auth_context):
    client = render_auth_context["client"]
    headers_a = render_auth_context["headers_a"]
    headers_b = render_auth_context["headers_b"]
    project_id = render_auth_context["project_a_id"]
    media_id = render_auth_context["media_a_id"]

    # 1. Create EDL
    edl_payload = {
        "project_id": project_id,
        "source_media_id": media_id,
        "title": "My First Tamil Short",
        "start_time": 0.0,
        "end_time": 2.0,
        "target_aspect_ratio": "9:16",
        "target_resolution": "720x1280",
        "subtitle_enabled": True,
        "subtitle_font_name": "Noto Sans Tamil",
        "subtitle_font_size": 24,
        "audio_volume": 1.0,
        "audio_normalize": True,
    }
    create_res = client.post("/api/v1/edl", headers=headers_a, json=edl_payload)
    assert create_res.status_code == 201
    edl_data = create_res.json()
    edl_id = edl_data["id"]
    assert edl_data["current_version"] == 0

    # User B cannot view Alice's EDL
    b_get = client.get(f"/api/v1/edl/{edl_id}", headers=headers_b)
    assert b_get.status_code == 403

    # 2. Start Render Version 1
    render_res_1 = client.post(f"/api/v1/render/start/{edl_id}", headers=headers_a)
    assert render_res_1.status_code == 202
    job_1 = render_res_1.json()
    assert job_1["version_number"] == 1
    assert job_1["status"] == "COMPLETED"
    v1_hash = job_1["output_sha256"]
    assert v1_hash

    # Check version 1 file exists on disk
    storage_dir = Path("storage")
    v1_file = storage_dir / job_1["output_path"]
    assert v1_file.is_file()

    # 3. Update EDL parameters (e.g. adjust audio volume & trim)
    patch_res = client.patch(
        f"/api/v1/edl/{edl_id}",
        headers=headers_a,
        json={"title": "Revised Tamil Short", "start_time": 0.5, "end_time": 2.5, "audio_volume": 1.2}
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["title"] == "Revised Tamil Short"

    # 4. Start Render Version 2
    render_res_2 = client.post(f"/api/v1/render/start/{edl_id}", headers=headers_a)
    assert render_res_2.status_code == 202
    job_2 = render_res_2.json()
    assert job_2["version_number"] == 2
    assert job_2["status"] == "COMPLETED"

    # IMMUTABILITY VERIFICATION: Version 1 file on disk and its SHA-256 remain strictly unchanged!
    assert v1_file.is_file()
    actual_v1_hash = hashlib.sha256(v1_file.read_bytes()).hexdigest()
    assert actual_v1_hash == v1_hash, "Immutable version 1 was overwritten or modified!"

    # 5. List versions
    versions_res = client.get(f"/api/v1/render/versions/{edl_id}", headers=headers_a)
    assert versions_res.status_code == 200
    versions = versions_res.json()
    assert len(versions) == 2
    assert versions[0]["version_number"] == 2
    assert versions[1]["version_number"] == 1

    # 6. Stream version with range request
    v1_id = versions[1]["id"]
    stream_res = client.get(
        f"/api/v1/render/versions/{v1_id}/stream",
        headers={"Authorization": headers_a["Authorization"], "Range": "bytes=0-500"}
    )
    assert stream_res.status_code == 206
    assert "Content-Range" in stream_res.headers

    # 7. Download version
    download_res = client.get(f"/api/v1/render/versions/{v1_id}/download", headers=headers_a)
    assert download_res.status_code == 200
    assert "attachment" in download_res.headers["content-disposition"]


def test_version_manager_strictly_forbids_overwriting(tmp_path):
    import uuid
    vm = VersionManager()
    dummy_video = tmp_path / "temp.mp4"
    dummy_video.write_bytes(b"dummy video bytes 123456789")

    qa = QAReport(
        passed=True,
        sha256_hash="dummyhash",
        file_size_bytes=25,
        duration_seconds=2.0,
        width=720,
        height=1280,
        video_codec="h264",
        audio_codec="aac",
        frame_rate=30.0,
        issues=[],
        details={}
    )

    test_pid = f"test_proj_immut_{uuid.uuid4().hex[:8]}"
    test_edlid = f"test_edl_immut_{uuid.uuid4().hex[:8]}"

    # First publication succeeds
    vm.publish_version(
        project_id=test_pid,
        edl_id=test_edlid,
        version_number=1,
        temp_mp4_path=dummy_video,
        qa_report=qa,
        edl_metadata={}
    )

    # Second publication with SAME version number raises FileExistsError
    with pytest.raises(FileExistsError) as exc_info:
        vm.publish_version(
            project_id=test_pid,
            edl_id=test_edlid,
            version_number=1,
            temp_mp4_path=dummy_video,
            qa_report=qa,
            edl_metadata={}
        )
    assert "strictly immutable" in str(exc_info.value).lower()
