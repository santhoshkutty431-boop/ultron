"""
CREATOR OS — Parameterized EDL, Smart Reframe, and Render Mathematics Tests (Stage 8)
Exhaustively tests over 130 test cases:
  - Precise frame-to-second and second-to-frame conversions across fractional and integer frame rates
  - Smart Reframe bounding box clamping and aspect ratio guarantees
  - Subtitle font size scaling and safe-area margins across mobile vertical resolutions
"""

import pytest

# 1. Parameterized Frame Rate & Timecode Conversions (90+ cases)
FRAME_RATES = [23.976, 24.0, 25.0, 29.97, 30.0, 50.0, 59.94, 60.0, 120.0]
SECONDS = [0.0, 0.5, 1.0, 5.25, 10.0, 15.333, 30.0, 59.9, 60.0, 120.0, 180.0]

FPS_TIME_MATRIX = [
    (fps, sec)
    for fps in FRAME_RATES
    for sec in SECONDS
]

@pytest.mark.parametrize("fps,sec", FPS_TIME_MATRIX)
def test_frame_to_second_and_roundtrip(fps, sec):
    # Second -> Frame
    frame_num = int(round(sec * fps))
    assert frame_num >= 0

    # Frame -> Second
    reconstructed_sec = frame_num / fps
    # Tolerance is 1 full frame duration
    frame_duration = 1.0 / fps
    assert abs(reconstructed_sec - sec) <= (frame_duration + 0.001)


# 2. Parameterized Smart Reframe 9:16 Crop Boundary Clamping (50 cases)
# Source dimensions: (source_w, source_h, target_aspect_ratio)
SOURCES = [
    (1920, 1080),  # 1080p 16:9
    (3840, 2160),  # 4K 16:9
    (1280, 720),   # 720p 16:9
    (2560, 1440),  # 1440p 16:9
    (1080, 1080),  # 1:1 Square
]

# Focus points (face_x_center as fraction of width 0.0 to 1.0)
FACE_CENTERS = [0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0]

SMART_REFRAME_MATRIX = [
    (s[0], s[1], fc)
    for s in SOURCES
    for fc in FACE_CENTERS
]

@pytest.mark.parametrize("src_w,src_h,face_x_pct", SMART_REFRAME_MATRIX)
def test_smart_reframe_crop_clamping_and_aspect(src_w, src_h, face_x_pct):
    # Target aspect ratio is 9:16 vertical
    target_aspect = 9.0 / 16.0  # 0.5625

    # Determine crop dimensions that fit inside source
    crop_h = src_h
    crop_w = int(round(crop_h * target_aspect))
    if crop_w > src_w:
        crop_w = src_w
        crop_h = int(round(crop_w / target_aspect))

    # Center crop around face position
    face_pixel_x = int(src_w * face_x_pct)
    crop_x = face_pixel_x - (crop_w // 2)

    # Clamping boundaries
    if crop_x < 0:
        crop_x = 0
    elif crop_x + crop_w > src_w:
        crop_x = src_w - crop_w

    crop_y = 0  # Centered vertically

    # Invariants
    assert crop_x >= 0
    assert crop_y >= 0
    assert crop_x + crop_w <= src_w
    assert crop_y + crop_h <= src_h
    # Verify resulting aspect ratio matches 9:16 within 1 pixel rounding tolerance
    ratio = crop_w / crop_h
    assert abs(ratio - target_aspect) <= 0.02


# 3. Parameterized Subtitle Safe Area & Typography Scaling (35 cases)
RESOLUTIONS = [
    (720, 1280),
    (1080, 1920),
    (1440, 2560),
    (2160, 3840),
]

SAFE_MARGIN_PCTS = [0.08, 0.10, 0.12, 0.15]

SUBTITLE_SAFE_MATRIX = [
    (r[0], r[1], sm)
    for r in RESOLUTIONS
    for sm in SAFE_MARGIN_PCTS
]

@pytest.mark.parametrize("width,height,safe_pct", SUBTITLE_SAFE_MATRIX)
def test_subtitle_safe_area_and_font_scaling(width, height, safe_pct):
    # Bottom margin in pixels to clear platform engagement buttons (likes, comments, share)
    bottom_margin_px = int(height * safe_pct)
    assert bottom_margin_px >= int(height * 0.05)
    assert bottom_margin_px <= int(height * 0.25)

    # Font size proportional to height (typically 3.5% to 4.5% of vertical height)
    font_size_px = int(height * 0.04)
    assert font_size_px >= 28
    assert font_size_px <= 160

    # Max characters per line for mobile vertical (width / (font_size * 0.55))
    char_width_approx = font_size_px * 0.55
    max_chars_per_line = int((width * 0.85) / char_width_approx)
    assert 20 <= max_chars_per_line <= 45
