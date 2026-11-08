import pytest
from backend.app.modules.universal_video.category_detector import (
    UniversalVideoCategoryDetector,
    VideoCategory,
)


def test_category_detection_gaming():
    detector = UniversalVideoCategoryDetector()
    text = "What an insane clutch! I got the headshot, defeated the boss fight, and took the victory royale!"
    res = detector.detect_category(
        transcript_text=text,
        scene_cut_count=20,
        duration_seconds=60.0,
        has_speech=True,
    )
    assert res.primary_category == VideoCategory.GAMING
    assert res.overall_confidence >= 0.5
    assert not res.is_owner_override
    assert res.scoring_profile_applied == "GAMING_PROFILE"


def test_category_detection_technology():
    detector = UniversalVideoCategoryDetector()
    text = "In this unboxing and review, we test the new processor benchmark, battery life, and camera specifications."
    res = detector.detect_category(
        transcript_text=text,
        scene_cut_count=8,
        duration_seconds=60.0,
        has_speech=True,
    )
    assert res.primary_category == VideoCategory.TECHNOLOGY
    assert res.scoring_profile_applied == "TECHNOLOGY_PROFILE"


def test_category_detection_owner_override():
    detector = UniversalVideoCategoryDetector()
    text = "Random talk without strong keywords."
    res = detector.detect_category(
        transcript_text=text,
        scene_cut_count=5,
        duration_seconds=60.0,
        owner_override=VideoCategory.EDUCATION,
    )
    assert res.primary_category == VideoCategory.EDUCATION
    assert res.is_owner_override is True
    assert res.overall_confidence == 1.0


def test_category_scoring_weights():
    detector = UniversalVideoCategoryDetector()
    gaming_weights = detector.get_category_scoring_weights(VideoCategory.GAMING)
    assert gaming_weights["energy_bonus"] == 1.2
    assert gaming_weights["hook"] > 0.3

    tech_weights = detector.get_category_scoring_weights(VideoCategory.TECHNOLOGY)
    assert tech_weights["retention"] == 0.45
