from pathlib import Path
import pytest
from backend.app.modules.rendering.ffmpeg_renderer import FFmpegRenderer, FFmpegRenderError, RenderQAError
from backend.app.modules.rendering.qa_verifier import RenderQAVerifier
from backend.app.modules.rendering.subtitles import SubtitleGenerator
from backend.app.modules.transcription.schemas import (
    TranscriptSegmentSchema,
    TranscriptWordSchema,
)


def test_ffmpeg_render_9_to_16_with_tamil_subtitles(tmp_path):
    fixture_video = Path("tests/fixtures/media/synthetic_test_short.mp4")
    assert fixture_video.is_file(), "Fixture must exist"

    # 1. Generate real Tamil subtitle file
    segments = [
        TranscriptSegmentSchema(
            segment_index=0,
            start_time=0.0,
            end_time=2.0,
            text="வணக்கம் நண்பர்களே!",
            language="ta",
            words=[
                TranscriptWordSchema(word="வணக்கம்", start_time=0.0, end_time=0.9),
                TranscriptWordSchema(word="நண்பர்களே!", start_time=1.0, end_time=2.0),
            ]
        )
    ]
    sub_path = tmp_path / "tamil_render.ass"
    SubtitleGenerator.generate_ass(
        segments=segments,
        output_ass_path=sub_path,
        clip_start_offset=0.0,
        font_size=26,
        word_highlight=True
    )

    import uuid
    pid = f"proj_render_{uuid.uuid4().hex[:8]}"
    edlid = f"edl_test_916_{uuid.uuid4().hex[:8]}"
    renderer = FFmpegRenderer()
    published = renderer.render_clip(
        source_video_path=fixture_video,
        start_time=0.0,
        end_time=2.0,
        project_id=pid,
        edl_id=edlid,
        version_number=1,
        target_aspect_ratio="9:16",
        resolution_preset="720p",
        subtitle_ass_path=sub_path,
        audio_volume=1.0,
        audio_normalize=True
    )

    assert published["version_number"] == 1
    assert published["sha256_hash"]
    meta = published["metadata"]
    assert meta["width"] == 720
    assert meta["height"] == 1280
    assert meta["video_codec"] == "h264"
    assert meta["qa_passed"] is True
    assert len(meta["qa_issues"]) == 0

    # Ensure output file is readable on disk
    storage_dir = Path("storage")
    rendered_file = storage_dir / published["storage_path"]
    assert rendered_file.is_file()
    assert rendered_file.stat().st_size > 1000


def test_ffmpeg_render_16_to_9_horizontal(tmp_path):
    import uuid
    fixture_video = Path("tests/fixtures/media/synthetic_test_short.mp4")
    renderer = FFmpegRenderer()
    pid = f"proj_render_{uuid.uuid4().hex[:8]}"
    edlid = f"edl_test_169_{uuid.uuid4().hex[:8]}"

    published = renderer.render_clip(
        source_video_path=fixture_video,
        start_time=0.5,
        end_time=2.5,
        project_id=pid,
        edl_id=edlid,
        version_number=1,
        target_aspect_ratio="16:9",
        resolution_preset="720p",
        subtitle_ass_path=None
    )

    assert published["metadata"]["width"] == 1280
    assert published["metadata"]["height"] == 720
    assert published["metadata"]["qa_passed"] is True


def test_ffmpeg_render_corrupt_media_handling(tmp_path):
    corrupt_file = tmp_path / "corrupt_video.mp4"
    corrupt_file.write_bytes(b"NOT A VALID VIDEO DATA STREAM")

    renderer = FFmpegRenderer()
    with pytest.raises(Exception):
        renderer.render_clip(
            source_video_path=corrupt_file,
            start_time=0.0,
            end_time=2.0,
            project_id="proj_render_test",
            edl_id="edl_corrupt",
            version_number=1
        )


def test_qa_verifier_detects_corrupt_video(tmp_path):
    verifier = RenderQAVerifier()
    dummy_corrupt = tmp_path / "fake.mp4"
    dummy_corrupt.write_bytes(b"garbage payload")

    report = verifier.verify_render(
        video_path=dummy_corrupt,
        expected_duration=5.0,
        expected_width=720,
        expected_height=1280
    )
    assert report.passed is False
    assert len(report.issues) > 0
