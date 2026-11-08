import asyncio
import hashlib
from pathlib import Path
import pytest
from backend.app.modules.media.storage import LocalStorageDriver
from workers.activities.media_activities import (
    extract_audio_stream_activity,
    extract_ffprobe_metadata_activity,
    generate_proxy_video_activity,
    generate_waveform_data_activity,
    validate_media_checksum_activity,
)


@pytest.fixture
def test_media_fixture():
    fixture_path = Path("tests/fixtures/media/synthetic_test_short.mp4")
    assert fixture_path.is_file()

    storage = LocalStorageDriver()
    storage_key = "test_ingestion/fixture_video.mp4"
    storage.save_file(fixture_path, storage_key)

    hasher = hashlib.sha256()
    with open(fixture_path, "rb") as f:
        hasher.update(f.read())
    sha256_hash = hasher.hexdigest().lower()

    return {
        "storage_path": storage_key,
        "expected_sha256": sha256_hash,
        "project_id": "test_proj_ingestion",
        "media_id": "media_test_001",
    }


@pytest.mark.asyncio
async def test_validate_checksum_activity(test_media_fixture):
    res = await validate_media_checksum_activity(test_media_fixture)
    assert res["status"] == "VALID"
    assert res["sha256"] == test_media_fixture["expected_sha256"]


@pytest.mark.asyncio
async def test_extract_ffprobe_metadata_activity(test_media_fixture):
    res = await extract_ffprobe_metadata_activity(test_media_fixture)
    assert res["duration_seconds"] >= 2.9
    assert res["video_stream"]["width"] == 720
    assert res["video_stream"]["height"] == 1280
    assert res["video_stream"]["aspect_ratio"] == "9:16"


@pytest.mark.asyncio
async def test_extract_audio_stream_activity(test_media_fixture):
    res = await extract_audio_stream_activity(test_media_fixture)
    assert res["asset_type"] == "AUDIO_TRACK"
    assert res["mime_type"] == "audio/aac"
    assert res["file_size_bytes"] > 0


@pytest.mark.asyncio
async def test_generate_proxy_video_activity(test_media_fixture):
    res = await generate_proxy_video_activity(test_media_fixture)
    assert res["asset_type"] == "PROXY_720P"
    assert res["mime_type"] == "video/mp4"
    assert res["file_size_bytes"] > 0


@pytest.mark.asyncio
async def test_generate_waveform_data_activity(test_media_fixture):
    res = await generate_waveform_data_activity(test_media_fixture)
    assert res["asset_type"] == "WAVEFORM_JSON"
    assert "peaks" in res
    assert len(res["peaks"]) == 100
    assert all(0.0 <= p <= 1.0 for p in res["peaks"])
