import tempfile
from pathlib import Path
import pytest
from backend.app.modules.media.ffprobe import (
    CorruptMediaFileError,
    FFprobeExtractor,
    FFprobeNotFoundError,
)


def test_ffprobe_extraction_on_valid_video():
    fixture_path = Path("tests/fixtures/media/synthetic_test_short.mp4")
    assert fixture_path.is_file(), "Fixture synthetic_test_short.mp4 must exist"

    extractor = FFprobeExtractor()
    meta = extractor.extract(fixture_path)

    assert meta.duration_seconds >= 2.9
    assert meta.video_stream is not None
    assert meta.video_stream.codec == "h264"
    assert meta.video_stream.width == 720
    assert meta.video_stream.height == 1280
    assert meta.video_stream.aspect_ratio == "9:16"
    assert meta.video_stream.frame_rate == 30.0

    assert meta.audio_stream is not None
    assert meta.audio_stream.codec == "aac"
    assert meta.audio_stream.sample_rate == 44100
    assert meta.audio_stream.channels == 1


def test_ffprobe_corrupt_file_handling():
    extractor = FFprobeExtractor()

    # Create temporary text file masquerading as mp4
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f:
        f.write(b"NOT A REAL VIDEO CONTENT - JUST PLAIN TEXT")
        corrupt_path = Path(f.name)

    try:
        with pytest.raises(CorruptMediaFileError):
            extractor.extract(corrupt_path)
    finally:
        if corrupt_path.exists():
            corrupt_path.unlink()


def test_ffprobe_empty_zero_byte_file():
    extractor = FFprobeExtractor()

    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f:
        f.truncate(0)
        empty_path = Path(f.name)

    try:
        with pytest.raises(CorruptMediaFileError):
            extractor.extract(empty_path)
    finally:
        if empty_path.exists():
            empty_path.unlink()


def test_ffprobe_missing_file_raises_error():
    extractor = FFprobeExtractor()
    with pytest.raises(FileNotFoundError):
        extractor.extract(Path("non_existent_video_path_12345.mp4"))


def test_aspect_ratio_calculations():
    assert FFprobeExtractor._calculate_aspect_ratio(720, 1280) == "9:16"
    assert FFprobeExtractor._calculate_aspect_ratio(1080, 1920) == "9:16"
    assert FFprobeExtractor._calculate_aspect_ratio(1920, 1080) == "16:9"
    assert FFprobeExtractor._calculate_aspect_ratio(1080, 1080) == "1:1"
    assert FFprobeExtractor._calculate_aspect_ratio(1080, 1350) == "4:5"
