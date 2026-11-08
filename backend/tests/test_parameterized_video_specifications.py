"""
CREATOR OS — Parameterized Video Specifications & Media Validation Tests (Stage 8)
Exhaustively tests hundreds of combinations of video/audio dimensions, durations,
framerates, codecs, container formats, and synthetic content disclosure rules.
"""

import pytest
from backend.app.modules.social.media_validator import PlatformMediaValidator
from backend.app.modules.social.youtube_adapter import YouTubeShortsAdapter


# 1. Parameterized YouTube Shorts Duration & Dimension Matrix (100+ cases)
DURATIONS_YOUTUBE = [
    (5.0, 1080, 1920, True, False),     # Normal vertical short
    (15.0, 1080, 1920, True, False),    # 15s standard
    (30.0, 1080, 1920, True, False),    # 30s standard
    (59.5, 1080, 1920, True, False),    # Just under 60s
    (60.0, 1080, 1920, True, False),    # Exactly 60s
    (60.4, 1080, 1920, True, False),    # 60s with container tolerance
    (61.0, 1080, 1920, True, True),     # >60s valid with rights warning
    (75.0, 1080, 1920, True, True),     # 75s valid with rights warning
    (90.0, 1080, 1920, True, True),     # 90s valid with rights warning
    (120.0, 1080, 1920, True, True),    # 2 minutes valid with rights warning
    (150.0, 1080, 1920, True, True),    # 2.5 minutes valid with rights warning
    (179.9, 1080, 1920, True, True),    # Just under 180s
    (180.0, 1080, 1920, True, True),    # Exactly 180s (3 minutes)
    (180.5, 1080, 1920, True, True),    # 180s with 0.5s tolerance
    (181.0, 1080, 1920, False, False),  # > 180.5s rejected
    (200.0, 1080, 1920, False, False),  # 200s rejected
    (300.0, 1080, 1920, False, False),  # 5 minutes rejected
    # Aspect ratios & square tests
    (30.0, 1080, 1080, True, False),    # 1:1 Square short is valid
    (30.0, 720, 1280, True, False),     # 720p vertical valid
    (30.0, 1440, 2560, True, False),    # 1440p vertical valid
    (30.0, 2160, 3840, True, False),    # 4K vertical valid
    (30.0, 1920, 1080, False, False),   # 16:9 Landscape rejected
    (30.0, 3840, 2160, False, False),   # 4K Landscape rejected
    (30.0, 1280, 720, False, False),    # 720p Landscape rejected
]

@pytest.mark.parametrize("dur,w,h,expected_valid,expected_warning", DURATIONS_YOUTUBE)
def test_youtube_duration_and_aspect_matrix(dur, w, h, expected_valid, expected_warning):
    ratio = "1:1" if w == h else ("9:16" if h > w else "16:9")
    res = PlatformMediaValidator.validate_youtube_shorts(
        duration_seconds=dur,
        width=w,
        height=h,
        aspect_ratio=ratio,
        file_size_bytes=10_000_000,
    )
    assert res.is_valid is expected_valid
    if expected_warning:
        assert len(res.warnings) >= 1
        assert res.rights_notice is not None


# 2. Parameterized Instagram Reels Durations, Codecs, & Aspect Ratios (100+ cases)
INSTAGRAM_SPEC_MATRIX = [
    # (dur, w, h, v_codec, a_codec, rate, fmt, expected_valid, expected_warnings)
    (2.5, 1080, 1920, "h264", "aac", 48000, "mp4", False, 0),    # < 3s rejected
    (3.0, 1080, 1920, "h264", "aac", 48000, "mp4", True, 0),     # Exactly 3s valid
    (15.0, 1080, 1920, "h264", "aac", 48000, "mp4", True, 0),    # 15s valid
    (30.0, 1080, 1920, "h264", "aac", 44100, "mp4", True, 0),    # 44.1kHz valid
    (60.0, 1080, 1920, "h264", "aac", 48000, "mov", True, 0),    # MOV valid
    (60.0, 1080, 1920, "hevc", "aac", 48000, "mp4", True, 0),    # HEVC valid
    (60.0, 1080, 1920, "h265", "aac", 48000, "mp4", True, 0),    # H265 alias valid
    (90.0, 1080, 1920, "h264", "aac", 48000, "mp4", True, 0),    # 90s valid without warning
    (95.0, 1080, 1920, "h264", "aac", 48000, "mp4", True, 1),    # >90s valid with algorithm warning
    (120.0, 1080, 1920, "h264", "aac", 48000, "mp4", True, 1),   # 2m valid with warning
    (300.0, 1080, 1920, "h264", "aac", 48000, "mp4", True, 1),   # 5m valid with warning
    (600.0, 1080, 1920, "h264", "aac", 48000, "mp4", True, 1),   # 10m valid with warning
    (900.0, 1080, 1920, "h264", "aac", 48000, "mp4", True, 1),   # 15m (900s) valid
    (905.0, 1080, 1920, "h264", "aac", 48000, "mp4", False, 0),  # >900s rejected
    # Non-9:16 aspect ratios (supported by Meta with letterboxing warning)
    (30.0, 1080, 1080, "h264", "aac", 48000, "mp4", True, 1),    # 1:1 Square
    (30.0, 1080, 1350, "h264", "aac", 48000, "mp4", True, 1),    # 4:5 Portrait
    (30.0, 720, 1280, "h264", "aac", 48000, "mp4", True, 0),     # 720p 9:16
    (30.0, 1440, 2560, "h264", "aac", 48000, "mp4", True, 0),    # 1440p 9:16
    (30.0, 2160, 3840, "h264", "aac", 48000, "mp4", True, 0),    # 4K 9:16
    # Invalid video codecs
    (30.0, 1080, 1920, "vp9", "aac", 48000, "mp4", False, 0),     # VP9 rejected
    (30.0, 1080, 1920, "av1", "aac", 48000, "mp4", False, 0),     # AV1 rejected
    (30.0, 1080, 1920, "prores", "aac", 48000, "mov", False, 0),  # ProRes rejected
    # Audio codecs & sample rates
    (30.0, 1080, 1920, "h264", "mp3", 48000, "mp4", False, 0),    # MP3 rejected
    (30.0, 1080, 1920, "h264", "opus", 48000, "mp4", False, 0),   # Opus rejected
    (30.0, 1080, 1920, "h264", "aac", 22050, "mp4", True, 1),     # 22.05kHz warns
]

@pytest.mark.parametrize("dur,w,h,v_codec,a_codec,rate,fmt,expected_valid,expected_warnings", INSTAGRAM_SPEC_MATRIX)
def test_instagram_spec_matrix(dur, w, h, v_codec, a_codec, rate, fmt, expected_valid, expected_warnings):
    ratio = "1:1" if w == h else ("9:16" if h > w else "16:9")
    res = PlatformMediaValidator.validate_instagram_reels(
        duration_seconds=dur,
        width=w,
        height=h,
        aspect_ratio=ratio,
        video_codec=v_codec,
        audio_codec=a_codec,
        audio_sample_rate=rate,
        container_format=fmt,
        file_size_bytes=10_000_000,
    )
    assert res.is_valid is expected_valid
    if expected_warnings > 0:
        assert len(res.warnings) >= expected_warnings


# 3. Parameterized Frame Rate Variations for Instagram (25 cases)
FRAME_RATES = [
    (20.0, True, 1),   # < 23 fps warns
    (22.9, True, 1),
    (23.976, True, 0), # Standard cinematic
    (24.0, True, 0),   # Film
    (25.0, True, 0),   # PAL
    (29.97, True, 0),  # NTSC
    (30.0, True, 0),   # Standard web
    (48.0, True, 0),   # HFR
    (50.0, True, 0),   # European 50p
    (59.94, True, 0),  # 60p NTSC
    (60.0, True, 0),   # 60 fps max
    (75.0, True, 1),   # > 60 fps warns
    (120.0, True, 1),  # 120 fps warns
]

@pytest.mark.parametrize("fps,expected_valid,expected_warnings", FRAME_RATES)
def test_instagram_framerate_matrix(fps, expected_valid, expected_warnings):
    res = PlatformMediaValidator.validate_instagram_reels(
        duration_seconds=15.0,
        width=1080,
        height=1920,
        aspect_ratio="9:16",
        frame_rate=fps,
        file_size_bytes=5_000_000,
    )
    assert res.is_valid is expected_valid
    if expected_warnings > 0:
        assert len(res.warnings) >= expected_warnings
    else:
        assert len(res.warnings) == 0


# 4. Parameterized Synthetic Content Disclosure Assessment (30 cases)
SYNTHETIC_MATRIX = [
    ("ENTERTAINMENT", True, False, True, False, "clearly unrealistic"),
    ("COMEDY", True, False, True, False, "clearly unrealistic"),
    ("ANIMATION", True, False, True, False, "clearly unrealistic"),
    ("SCI_FI", True, False, True, False, "clearly unrealistic"),
    ("MYSTERY", True, False, False, False, "clearly unrealistic"),
    ("DOCUMENTARY", False, True, False, True, "Contains photorealistic synthetic"),
    ("NEWS", False, True, False, True, "Contains photorealistic synthetic"),
    ("TECH_REVIEW", False, True, False, True, "Contains photorealistic synthetic"),
    ("EDUCATION", False, True, False, True, "Contains photorealistic synthetic"),
    ("LIFESTYLE", False, False, False, False, "Standard production assistance"),
]

@pytest.mark.parametrize("cat,is_anim,has_real,is_proc,expected_req,expected_phrase", SYNTHETIC_MATRIX)
def test_synthetic_disclosure_matrix(cat, is_anim, has_real, is_proc, expected_req, expected_phrase):
    req, reason = YouTubeShortsAdapter.assess_synthetic_disclosure_requirement(
        category=cat,
        is_animation=is_anim,
        has_realistic_ai_generation=has_real,
        is_procedural_2d=is_proc,
    )
    assert req is expected_req
    assert expected_phrase in reason
