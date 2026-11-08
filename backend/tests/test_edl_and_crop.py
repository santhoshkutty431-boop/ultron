import pytest
from backend.app.modules.rendering.aspect_ratio import AspectRatioCalculator, CropBox


def test_crop_calculation_16_to_9_vertical_reframe():
    # 1920x1080 (16:9) reframed to 720x1280 (9:16)
    # Expected: crop height is 1080, crop width is 1080 * 9/16 = 607.5 -> even: 606 or 608
    crop = AspectRatioCalculator.calculate_crop(
        source_width=1920,
        source_height=1080,
        target_aspect_ratio="9:16",
        preset="720p"
    )

    assert crop.target_width == 720
    assert crop.target_height == 1280
    assert crop.crop_height == 1080
    assert crop.crop_width % 2 == 0
    assert 606 <= crop.crop_width <= 608
    # Center crop offset
    expected_x = (1920 - crop.crop_width) // 2
    assert abs(crop.crop_x - expected_x) <= 2
    assert crop.crop_y == 0


def test_crop_calculation_square_reframe():
    # 1920x1080 reframed to 1:1 (720x720)
    # Target AR is 1.0; crop width should be 1080, height 1080
    crop = AspectRatioCalculator.calculate_crop(
        source_width=1920,
        source_height=1080,
        target_aspect_ratio="1:1",
        preset="720p"
    )

    assert crop.target_width == 720
    assert crop.target_height == 720
    assert crop.crop_height == 1080
    assert crop.crop_width == 1080
    assert crop.crop_x == (1920 - 1080) // 2


def test_crop_calculation_manual_crop_clamping():
    # Manual crop specifying coordinates exceeding source bounds
    crop = AspectRatioCalculator.calculate_crop(
        source_width=1280,
        source_height=720,
        target_aspect_ratio="9:16",
        manual_crop_x=1000,
        manual_crop_y=500,
        manual_crop_w=500,
        manual_crop_h=500
    )

    # Must be clamped within boundary
    assert crop.crop_x + crop.crop_width <= 1280
    assert crop.crop_y + crop.crop_height <= 720
    assert crop.crop_width % 2 == 0
    assert crop.crop_height % 2 == 0
