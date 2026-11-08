"""
CREATOR OS — Psychological Emotional Arc Designer (Part 5)
Models emotional progression across 18 psychology-informed creative states,
guiding pacing, dialogue delivery, visual atmosphere, and audio dynamics.
"""

from enum import Enum
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class EmotionType(str, Enum):
    HAPPINESS = "HAPPINESS"
    SADNESS = "SADNESS"
    CURIOSITY = "CURIOSITY"
    SUSPENSE = "SUSPENSE"
    SURPRISE = "SURPRISE"
    FEAR = "FEAR"
    LOVE = "LOVE"
    ANGER = "ANGER"
    EMPATHY = "EMPATHY"
    NOSTALGIA = "NOSTALGIA"
    AWE = "AWE"
    WONDER = "WONDER"
    EXCITEMENT = "EXCITEMENT"
    INSPIRATION = "INSPIRATION"
    RELIEF = "RELIEF"
    SATISFACTION = "SATISFACTION"
    TENSION = "TENSION"
    ANTICIPATION = "ANTICIPATION"


class SceneEmotionalState(BaseModel):
    scene_number: int
    primary_emotion: EmotionType
    secondary_emotion: Optional[EmotionType] = None
    intensity: float = Field(default=0.5, ge=0.0, le=1.0)
    pacing_speed: str = Field(default="MODERATE", description="SLOW, MODERATE, FAST, CLIMACTIC")
    voice_delivery_direction: str = Field(default="NATURAL", description="Delivery guide e.g. WHISPER, ENERGETIC, SOMBER")
    visual_atmosphere: str = Field(default="NEUTRAL", description="Atmosphere description e.g. VIBRANT, MYSTERIOUS, NOIR")
    recommended_audio_mood: str = Field(default="AMBIENT", description="Music cue e.g. UPBEAT_COMEDY, TENSE_DRONE, WARM_ACOUSTIC")


class EmotionalArcPlan(BaseModel):
    arc_name: str
    target_category: str
    target_duration_seconds: float
    scene_states: List[SceneEmotionalState]
    payoff_satisfaction_goal: str
    ethical_disclaimer: str = (
        "Psychology-informed storytelling principles designed for creative engagement. "
        "Does not manipulate vulnerabilities or manufacture psychological distress."
    )


class EmotionalArcDesigner:
    """Designs and optimizes psychological emotional trajectories for video storytelling."""

    GENRE_ARC_TEMPLATES: Dict[str, List[EmotionType]] = {
        "COMEDY": [EmotionType.CURIOSITY, EmotionType.ANTICIPATION, EmotionType.SURPRISE, EmotionType.HAPPINESS],
        "SUSPENSE": [EmotionType.CURIOSITY, EmotionType.TENSION, EmotionType.SUSPENSE, EmotionType.SURPRISE, EmotionType.RELIEF],
        "HORROR": [EmotionType.CURIOSITY, EmotionType.ANTICIPATION, EmotionType.FEAR, EmotionType.SURPRISE, EmotionType.TENSION],
        "EDUCATION": [EmotionType.CURIOSITY, EmotionType.WONDER, EmotionType.INSPIRATION, EmotionType.SATISFACTION],
        "DRAMA": [EmotionType.EMPATHY, EmotionType.TENSION, EmotionType.SADNESS, EmotionType.RELIEF, EmotionType.INSPIRATION],
        "GAMING": [EmotionType.ANTICIPATION, EmotionType.TENSION, EmotionType.EXCITEMENT, EmotionType.HAPPINESS],
        "TECH": [EmotionType.CURIOSITY, EmotionType.WONDER, EmotionType.AWE, EmotionType.SATISFACTION],
        "ANIMATION": [EmotionType.CURIOSITY, EmotionType.WONDER, EmotionType.EXCITEMENT, EmotionType.HAPPINESS],
    }

    MOOD_MAPPINGS: Dict[EmotionType, Dict[str, str]] = {
        EmotionType.HAPPINESS: {
            "pacing": "FAST",
            "voice": "BRIGHT_CHEEFUL",
            "visual": "VIBRANT_WARM_SUNLIT",
            "audio": "UPBEAT_ACOUSTIC_PLAYFUL",
        },
        EmotionType.SADNESS: {
            "pacing": "SLOW",
            "voice": "SOFT_SUBDUED",
            "visual": "COOL_MUTED_BLUE",
            "audio": "MELANCHOLIC_PIANO",
        },
        EmotionType.CURIOSITY: {
            "pacing": "MODERATE",
            "voice": "INQUISITIVE_MEASURED",
            "visual": "HIGH_FOCUS_DETAIL",
            "audio": "LIGHT_PIZZICATO_INTRIGUE",
        },
        EmotionType.SUSPENSE: {
            "pacing": "SLOW_BUILDING",
            "voice": "HUSHED_TENSE",
            "visual": "DEEP_SHADOWS_ATMOSPHERIC",
            "audio": "RISING_BASS_PULSE_DRONE",
        },
        EmotionType.SURPRISE: {
            "pacing": "FAST",
            "voice": "ELEVATED_STARTLED",
            "visual": "SUDDEN_EXPANSION_LIGHT",
            "audio": "IMPACT_CRESCENDO_STAB",
        },
        EmotionType.FEAR: {
            "pacing": "ERRATIC",
            "voice": "BREATHY_TREMBLING",
            "visual": "DARK_VIGNETTE_DISORIENTING",
            "audio": "DISCORDANT_STRINGS_LOW_RUMBLE",
        },
        EmotionType.EXCITEMENT: {
            "pacing": "FAST",
            "voice": "DYNAMIC_ENTHUSIASTIC",
            "visual": "HIGH_ENERGY_VIVID",
            "audio": "FAST_RHYTHMIC_ELECTRONIC",
        },
        EmotionType.INSPIRATION: {
            "pacing": "MODERATE",
            "voice": "CONFIDENT_RESONANT",
            "visual": "GOLDEN_HOUR_EXPANSIVE",
            "audio": "UPLIFTING_ORCHESTRAL_SWELL",
        },
        EmotionType.RELIEF: {
            "pacing": "MODERATE",
            "voice": "EXHALED_CALM",
            "visual": "SOFT_DIFFUSED_WARM",
            "audio": "GENTLE_RESOLVING_HARMONY",
        },
        EmotionType.SATISFACTION: {
            "pacing": "STEADY",
            "voice": "REASSURING_WARM",
            "visual": "CLEAN_BALANCED_CRISP",
            "audio": "WARM_FULL_CHORD_CLOSURE",
        },
        EmotionType.TENSION: {
            "pacing": "MEASURED",
            "voice": "EDGY_FIRM",
            "visual": "CONTRAST_SHARP_ANGLES",
            "audio": "TICKING_METRONOME_BASS",
        },
        EmotionType.ANTICIPATION: {
            "pacing": "MODERATE_BUILDING",
            "voice": "EXPECTANT_FOCUSED",
            "visual": "DYNAMIC_DEPTH_FORWARD",
            "audio": "RHYTHMIC_ASCENDING_SYNTH",
        },
        EmotionType.WONDER: {
            "pacing": "GENTLE",
            "voice": "AWESTRUCK_REVERENT",
            "visual": "LUMINESCENT_ETHEREAL",
            "audio": "SPARKLE_CHIMES_AIRY_PAD",
        },
        EmotionType.AWE: {
            "pacing": "STATELY",
            "voice": "QUIET_MAJESTIC",
            "visual": "GRAND_WIDE_SWEEPING",
            "audio": "SWEEPING_CHORAL_ORCHESTRAL",
        },
        EmotionType.NOSTALGIA: {
            "pacing": "SLOW",
            "voice": "REFLECTIVE_FOND",
            "visual": "WARM_SEPIA_FILM_GRAIN",
            "audio": "VINTAGE_TAPE_ACOUSTIC",
        },
        EmotionType.EMPATHY: {
            "pacing": "GENTLE",
            "voice": "CARING_INTIMATE",
            "visual": "CLOSE_WARMTH_PORTRAIT",
            "audio": "WARM_CELLO_GENTLE",
        },
        EmotionType.LOVE: {
            "pacing": "MODERATE",
            "voice": "AFFECTIONATE_TENDER",
            "visual": "SOFT_GLOW_PASTEL",
            "audio": "ROMANTIC_MELODY_STRINGS",
        },
        EmotionType.ANGER: {
            "pacing": "RAPID_PUNCHY",
            "voice": "SHARP_FORCEFUL",
            "visual": "STARK_RED_TINT_JAGGED",
            "audio": "HEAVY_PERCUSSION_DISTORTED",
        },
    }

    def design_arc(
        self,
        genre_or_category: str,
        scene_count: int = 4,
        duration_seconds: float = 60.0,
        custom_hook_emotion: Optional[EmotionType] = None,
        custom_payoff_emotion: Optional[EmotionType] = None,
    ) -> EmotionalArcPlan:
        """Constructs an emotional arc across scenes based on narrative genre and duration."""
        normalized_genre = genre_or_category.upper().strip()
        template = self.GENRE_ARC_TEMPLATES.get(normalized_genre, [
            EmotionType.CURIOSITY,
            EmotionType.ANTICIPATION,
            EmotionType.EXCITEMENT,
            EmotionType.SATISFACTION,
        ])

        # Interpolate or expand template to match target scene count
        arc_emotions: List[EmotionType] = []
        if scene_count <= len(template):
            step = len(template) / scene_count
            for i in range(scene_count):
                idx = min(int(i * step), len(template) - 1)
                arc_emotions.append(template[idx])
        else:
            for i in range(scene_count):
                idx = min(int(i * (len(template) - 1) / (scene_count - 1)), len(template) - 1)
                arc_emotions.append(template[idx])

        if custom_hook_emotion and len(arc_emotions) > 0:
            arc_emotions[0] = custom_hook_emotion
        if custom_payoff_emotion and len(arc_emotions) > 0:
            arc_emotions[-1] = custom_payoff_emotion

        scene_states: List[SceneEmotionalState] = []
        for idx, emotion in enumerate(arc_emotions, start=1):
            # Calculate intensity curve: rising tension peaking near the end, resolving in final scene
            if idx == 1:
                intensity = 0.6  # Strong hook
            elif idx == scene_count:
                intensity = 0.7  # Payoff resolution
            else:
                intensity = min(1.0, 0.5 + (idx / scene_count) * 0.4)

            mapping = self.MOOD_MAPPINGS.get(emotion, {
                "pacing": "MODERATE",
                "voice": "NATURAL",
                "visual": "BALANCED",
                "audio": "BALANCED_BACKGROUND",
            })

            scene_states.append(
                SceneEmotionalState(
                    scene_number=idx,
                    primary_emotion=emotion,
                    intensity=round(intensity, 2),
                    pacing_speed=mapping["pacing"],
                    voice_delivery_direction=mapping["voice"],
                    visual_atmosphere=mapping["visual"],
                    recommended_audio_mood=mapping["audio"],
                )
            )

        payoff_goal = f"Deliver authentic emotional satisfaction through {arc_emotions[-1].value} payoff."

        return EmotionalArcPlan(
            arc_name=f"{genre_or_category.title()} {len(scene_states)}-Scene Progression",
            target_category=genre_or_category,
            target_duration_seconds=duration_seconds,
            scene_states=scene_states,
            payoff_satisfaction_goal=payoff_goal,
        )
