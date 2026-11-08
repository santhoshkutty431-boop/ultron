import shutil
from pathlib import Path
import pytest
from backend.app.core.config import settings
from backend.app.db.models import Project, SourceMedia, User
from backend.app.modules.media.storage import LocalStorageDriver


@pytest.fixture
def auth_context(client, db_session):
    # Setup User A
    user_a = "creator_alice"
    client.post("/api/v1/auth/init", json={"username": user_a, "password": "Password123!", "email": "alice@creator.com"})
    login_a = client.post("/api/v1/auth/login", json={"username": user_a, "password": "Password123!"})
    token_a = login_a.json()["session_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    proj_a = client.post(
        "/api/v1/projects",
        headers=headers_a,
        json={"name": "Alice Studio", "project_type": "LONG_TO_SHORTS", "language": "ta"}
    )
    project_a_id = proj_a.json()["id"]

    # Setup User B (attacker / separate creator) directly in DB
    import uuid
    import datetime
    from backend.app.db.models import Session as DBSess, utc_now
    user_b = User(username="creator_bob", hashed_password="hashed_pw_b", role="OWNER", is_active=True)
    db_session.add(user_b)
    db_session.commit()
    db_session.refresh(user_b)

    token_b = "bob_session_token_" + str(uuid.uuid4())
    db_sess_b = DBSess(user_id=user_b.id, session_token=token_b, expires_at=utc_now() + datetime.timedelta(days=1))
    db_session.add(db_sess_b)
    db_session.commit()
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Ingest a real source media asset for Alice
    fixture_path = Path("tests/fixtures/media/synthetic_test_short.mp4")
    storage = LocalStorageDriver()
    storage_rel_path = f"projects/{project_a_id}/media/alice_video.mp4"
    storage.save_bytes(fixture_path.read_bytes(), storage_rel_path)

    media_a = SourceMedia(
        project_id=project_a_id,
        file_name="alice_video.mp4",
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
    db_session.add(media_a)
    db_session.commit()
    db_session.refresh(media_a)

    return {
        "client": client,
        "headers_a": headers_a,
        "headers_b": headers_b,
        "project_a_id": project_a_id,
        "media_a_id": media_a.id,
    }


def test_transcription_and_highlights_lifecycle(auth_context, monkeypatch):
    client = auth_context["client"]
    headers_a = auth_context["headers_a"]
    headers_b = auth_context["headers_b"]
    media_id = auth_context["media_a_id"]

    # Ensure testing mode activates deterministic TestTranscriptionProvider
    monkeypatch.setattr(settings, "APP_ENV", "testing")

    # 1. User B cannot transcribe User A's media (Boundary Enforcement)
    b_res = client.post(f"/api/v1/transcripts/transcribe/{media_id}", headers=headers_b)
    assert b_res.status_code == 403

    # 2. User A initiates transcription
    t_res = client.post(
        f"/api/v1/transcripts/transcribe/{media_id}",
        headers=headers_a,
        json={"language": "ta"}
    )
    assert t_res.status_code == 201
    t_data = t_res.json()
    assert t_data["language"] == "ta"
    assert t_data["status"] == "COMPLETED"
    assert len(t_data["segments"]) >= 2
    assert "வணக்கம்" in t_data["full_text"]

    first_segment = t_data["segments"][0]
    segment_id = first_segment["id"]
    assert len(first_segment["words"]) > 0

    # 3. User A retrieves transcript via GET
    get_res = client.get(f"/api/v1/transcripts/{media_id}", headers=headers_a)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == t_data["id"]

    # User B cannot access User A's transcript
    b_get_res = client.get(f"/api/v1/transcripts/{media_id}", headers=headers_b)
    assert b_get_res.status_code == 403

    # 4. User A edits transcript segment (e.g. Creator corrects spelling)
    edit_res = client.patch(
        f"/api/v1/transcripts/segments/{segment_id}",
        headers=headers_a,
        json={"text": "வணக்கம் நண்பர்களே! எடிட் செய்யப்பட்ட உரை."}
    )
    assert edit_res.status_code == 200
    assert "எடிட் செய்யப்பட்ட உரை" in edit_res.json()["text"]

    # User B cannot edit User A's transcript segment
    b_edit_res = client.patch(
        f"/api/v1/transcripts/segments/{segment_id}",
        headers=headers_b,
        json={"text": "Malicious edit attempt"}
    )
    assert b_edit_res.status_code == 403

    # 5. User A generates highlight candidates
    # User B blocked
    b_hl_res = client.post(f"/api/v1/highlights/generate/{media_id}", headers=headers_b)
    assert b_hl_res.status_code == 403

    hl_res = client.post(f"/api/v1/highlights/generate/{media_id}", headers=headers_a)
    assert hl_res.status_code == 200
    candidates = hl_res.json()
    assert len(candidates) >= 1

    top_cand = candidates[0]
    cand_id = top_cand["id"]
    assert top_cand["status"] == "CANDIDATE"
    assert 50.0 <= top_cand["overall_score"] <= 100.0
    assert top_cand["category"] in ("HOOK", "STORY", "INSIGHT", "PUNCHLINE")
    assert len(top_cand["explanation"]) > 0

    # 6. User A retrieves highlight candidates list
    hl_list_res = client.get(f"/api/v1/highlights/{media_id}", headers=headers_a)
    assert hl_list_res.status_code == 200
    assert len(hl_list_res.json()) == len(candidates)

    # 7. User A reviews and accepts candidate
    accept_res = client.patch(
        f"/api/v1/highlights/{cand_id}",
        headers=headers_a,
        json={"status": "ACCEPTED"}
    )
    assert accept_res.status_code == 200
    assert accept_res.json()["status"] == "ACCEPTED"

    # 8. User A trims candidate start/end times
    trim_res = client.patch(
        f"/api/v1/highlights/{cand_id}",
        headers=headers_a,
        json={"start_time": 0.5, "end_time": 3.0}
    )
    assert trim_res.status_code == 200
    assert trim_res.json()["duration_seconds"] == 2.5
    assert trim_res.json()["status"] == "EDITED"

    # 9. Invalid trim bounds (start >= end) rejected with HTTP 400
    invalid_trim = client.patch(
        f"/api/v1/highlights/{cand_id}",
        headers=headers_a,
        json={"start_time": 5.0, "end_time": 2.0}
    )
    assert invalid_trim.status_code == 400

    # User B cannot modify User A's candidate
    b_patch = client.patch(
        f"/api/v1/highlights/{cand_id}",
        headers=headers_b,
        json={"status": "ACCEPTED"}
    )
    assert b_patch.status_code == 403


def test_unconfigured_transcription_returns_503(auth_context, monkeypatch):
    client = auth_context["client"]
    headers_a = auth_context["headers_a"]
    media_id = auth_context["media_a_id"]

    # When running in production/development without configured whisper binary or key
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "TRANSCRIPTION_API_KEY", None)

    # Mock WhisperTranscriptionProvider to ensure it simulates missing binary
    from backend.app.modules.transcription.whisper_adapter import WhisperTranscriptionProvider
    monkeypatch.setattr(WhisperTranscriptionProvider, "is_configured", lambda self: False)

    res = client.post(
        f"/api/v1/transcripts/transcribe/{media_id}",
        headers=headers_a,
        json={"language": "ta"}
    )
    assert res.status_code == 503
    assert "not configured" in res.json()["detail"].lower()

