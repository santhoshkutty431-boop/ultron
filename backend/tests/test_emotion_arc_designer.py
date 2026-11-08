import pytest
from backend.app.modules.emotion.arc_designer import EmotionalArcDesigner, EmotionType


def test_emotional_arc_designer_18_emotions():
    designer = EmotionalArcDesigner()
    # Verify all 18 emotions exist in enum
    assert len(EmotionType) == 18
    for emotion in EmotionType:
        assert emotion in designer.MOOD_MAPPINGS


def test_emotional_arc_comedy_genre():
    designer = EmotionalArcDesigner()
    arc = designer.design_arc(
        genre_or_category="COMEDY",
        scene_count=4,
        duration_seconds=45.0,
    )
    assert arc.target_category == "COMEDY"
    assert len(arc.scene_states) == 4
    # Hook scene should be strong
    assert arc.scene_states[0].intensity == 0.6
    # Last scene is payoff
    assert arc.scene_states[-1].primary_emotion == EmotionType.HAPPINESS
    assert arc.scene_states[-1].recommended_audio_mood == "UPBEAT_ACOUSTIC_PLAYFUL"


def test_emotional_arc_suspense_custom_payoff():
    designer = EmotionalArcDesigner()
    arc = designer.design_arc(
        genre_or_category="SUSPENSE",
        scene_count=5,
        duration_seconds=60.0,
        custom_hook_emotion=EmotionType.CURIOSITY,
        custom_payoff_emotion=EmotionType.RELIEF,
    )
    assert len(arc.scene_states) == 5
    assert arc.scene_states[0].primary_emotion == EmotionType.CURIOSITY
    assert arc.scene_states[-1].primary_emotion == EmotionType.RELIEF
    assert "ethical_disclaimer" in arc.model_dump()
