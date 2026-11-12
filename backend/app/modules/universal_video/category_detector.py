"""
CREATOR OS — Universal Video Category Intelligence (Part 3 & Part 4)
Classifies incoming video across specialized content domains using multi-modal evidence:
transcription keywords, audio dynamics, scene cut frequency, and pacing.
Provides category-tailored scoring profiles for Shorts extraction.
"""

from enum import Enum
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field


class VideoCategory(str, Enum):
    GAMING = "GAMING"
    TECHNOLOGY = "TECHNOLOGY"
    MOVIES_FILMS = "MOVIES_FILMS"
    PODCASTS_INTERVIEWS = "PODCASTS_INTERVIEWS"
    SPORTS = "SPORTS"
    EDUCATION = "EDUCATION"
    TRAVEL_VLOGS = "TRAVEL_VLOGS"
    ANIMATION = "ANIMATION"
    COOKING = "COOKING"
    FOOD = "FOOD"
    COMEDY = "COMEDY"
    HORROR = "HORROR"
    MYSTERY = "MYSTERY"
    HORROR_MYSTERY = "HORROR_MYSTERY"
    FITNESS = "FITNESS"
    DOCUMENTARY = "DOCUMENTARY"
    COMMENTARY = "COMMENTARY"
    ORIGINAL_STORYTELLING = "ORIGINAL_STORYTELLING"
    MIXED = "MIXED"
    UNKNOWN = "UNKNOWN"
    GENERAL_ENTERTAINMENT = "GENERAL_ENTERTAINMENT"


class CategoryEvidence(BaseModel):
    category: VideoCategory
    confidence_score: float = Field(ge=0.0, le=1.0)
    matched_signals: List[str]
    acoustic_profile_match: str
    scene_tempo_match: str


class VideoCategoryAnalysis(BaseModel):
    primary_category: VideoCategory
    secondary_category: Optional[VideoCategory] = None
    overall_confidence: float
    evidence: List[CategoryEvidence]
    is_owner_override: bool = False
    scoring_profile_applied: str


class UniversalVideoCategoryDetector:
    """Multi-signal video content classification and domain-specific profiling."""

    # Domain Lexicons (Tamil, English, Tanglish keywords)
    CATEGORY_LEXICONS: Dict[VideoCategory, List[str]] = {
        VideoCategory.GAMING: [
            "gameplay", "kill", "clutch", "headshot", "respawn", "fps", "loot", "boss fight",
            "level up", "pubg", "free fire", "bgmi", "gta", "minecraft", "defeat", "victory",
            "gaming", "game", "match", "noob", "pro player", "streamer", "round", "stream",
        ],
        VideoCategory.TECHNOLOGY: [
            "smartphone", "processor", "benchmark", "unboxing", "review", "ram", "display",
            "camera test", "battery life", "android", "iphone", "laptop", "specifications",
            "features", "gadget", "software", "tech", "hardware", "speed test", "ai tool",
            "chipset", "update", "mobile",
        ],
        VideoCategory.MOVIES_FILMS: [
            "movie", "cinema", "director", "actor", "scene", "climax", "trailer", "teaser",
            "story", "interval", "screenplay", "performance", "soundtrack", "review", "film",
            "padam", "acting", "dialogue", "theatre", "box office", "blockbuster",
        ],
        VideoCategory.PODCASTS_INTERVIEWS: [
            "podcast", "interview", "guest", "conversation", "opinion", "journey", "career",
            "experience", "host", "perspective", "advice", "discussion", "talk", "episode",
            "pesurom", "kadhai", "life story", "questions",
        ],
        VideoCategory.SPORTS: [
            "cricket", "football", "goal", "wicket", "sixer", "boundary", "penalty", "match",
            "ipl", "world cup", "tournament", "champion", "overs", "striker", "score", "referee",
            "player", "stadium", "sports",
        ],
        VideoCategory.EDUCATION: [
            "tutorial", "how to", "concept", "explanation", "learn", "study", "formula", "method",
            "guide", "tips", "step by step", "course", "meaning", "definition", "solution",
            "solve", "physics", "coding", "exam", "lesson",
        ],
        VideoCategory.COOKING: [
            "recipe", "cooking", "kitchen", "ingredients", "taste", "masala", "dish", "fry",
            "boil", "oil", "salt", "spicy", "sweet", "samayal", "food", "cook", "curry",
        ],
        VideoCategory.TRAVEL_VLOGS: [
            "travel", "vlog", "trip", "hotel", "resort", "explore", "journey", "flight", "tour",
            "place", "visit", "destination", "nature", "mountains", "beach", "road trip",
        ],
        VideoCategory.COMEDY: [
            "comedy", "funny", "joke", "prank", "laugh", "meme", "parody", "sirippu", "roast",
            "hilarious", "humour", "humor",
        ],
        VideoCategory.HORROR_MYSTERY: [
            "ghost", "horror", "mystery", "creepy", "scary", "paranormal", "pei", "bayama",
            "unsolved", "haunted", "dark", "supernatural", "thriller",
        ],
        VideoCategory.ANIMATION: [
            "animation", "cartoon", "anime", "2d", "3d", "character", "drawing", "illustrated",
            "chibi", "pixar",
        ],
        VideoCategory.FOOD: [
            "food", "dish", "street food", "biryani", "tasting", "restaurant", "eating",
            "foodie", "meal", "snack", "culinary",
        ],
        VideoCategory.HORROR: [
            "horror", "scary", "haunted", "ghost", "nightmare", "supernatural", "creepy",
            "terrifying", "cursed", "paranormal",
        ],
        VideoCategory.MYSTERY: [
            "mystery", "detective", "investigation", "clue", "unsolved", "whodunit",
            "conspiracy", "secret", "suspense", "missing",
        ],
        VideoCategory.FITNESS: [
            "fitness", "workout", "gym", "exercise", "cardio", "strength", "training",
            "bodybuilding", "calisthenics", "yoga",
        ],
        VideoCategory.DOCUMENTARY: [
            "documentary", "history", "biography", "archival", "chronicle", "investigation",
            "real story", "case study", "profile",
        ],
        VideoCategory.COMMENTARY: [
            "commentary", "opinion", "reaction", "analysis", "breakdown", "critique",
            "essay", "hot take", "review",
        ],
        VideoCategory.ORIGINAL_STORYTELLING: [
            "original story", "short film", "cinema", "fiction", "drama", "protagonist",
            "screenplay", "narrative", "character arc", "original storytelling",
        ],
        VideoCategory.MIXED: [
            "mixed", "hybrid", "compilation", "mashup", "multi-genre", "anthology",
            "variety",
        ],
    }

    def detect_category(
        self,
        transcript_text: str,
        scene_cut_count: int,
        duration_seconds: float,
        has_speech: bool = True,
        owner_override: Optional[VideoCategory] = None,
    ) -> VideoCategoryAnalysis:
        """Classifies video based on multi-signal evidence with owner override support."""
        if owner_override:
            return VideoCategoryAnalysis(
                primary_category=owner_override,
                secondary_category=None,
                overall_confidence=1.0,
                evidence=[
                    CategoryEvidence(
                        category=owner_override,
                        confidence_score=1.0,
                        matched_signals=["Owner explicit category assignment"],
                        acoustic_profile_match="MANUAL_OVERRIDE",
                        scene_tempo_match="MANUAL_OVERRIDE",
                    )
                ],
                is_owner_override=True,
                scoring_profile_applied=f"{owner_override.value}_PROFILE",
            )

        text_lower = transcript_text.lower()
        cuts_per_minute = (scene_cut_count / max(duration_seconds, 1.0)) * 60.0

        scores: List[Tuple[VideoCategory, float, List[str], str, str]] = []

        for category, lexicon in self.CATEGORY_LEXICONS.items():
            matched_words = [kw for kw in lexicon if kw in text_lower]
            keyword_score = min(len(matched_words) * 0.12, 0.70)

            # Tempo heuristics
            scene_tempo = "MODERATE"
            tempo_bonus = 0.0
            if category in (VideoCategory.GAMING, VideoCategory.SPORTS, VideoCategory.COMEDY):
                if cuts_per_minute > 15:
                    tempo_bonus = 0.15
                    scene_tempo = "HIGH_FAST_PACED"
            elif category in (VideoCategory.PODCASTS_INTERVIEWS, VideoCategory.EDUCATION):
                if cuts_per_minute < 10:
                    tempo_bonus = 0.15
                    scene_tempo = "STEADY_LONG_TAKES"

            # Acoustic heuristics
            acoustic_profile = "BALANCED"
            acoustic_bonus = 0.0
            if not has_speech and category == VideoCategory.GAMING:
                acoustic_bonus = 0.10
                acoustic_profile = "HIGH_SFX_LOW_DIALOGUE"

            total_conf = round(min(1.0, keyword_score + tempo_bonus + acoustic_bonus), 2)
            if total_conf > 0.05:
                scores.append((category, total_conf, matched_words, acoustic_profile, scene_tempo))

        scores.sort(key=lambda x: x[1], reverse=True)

        if not scores or scores[0][1] < 0.20:
            primary = VideoCategory.GENERAL_ENTERTAINMENT
            secondary = None
            top_conf = 0.40
            evidence = [
                CategoryEvidence(
                    category=primary,
                    confidence_score=top_conf,
                    matched_signals=["Generic dialogue and scene flow without specialized domain vocabulary"],
                    acoustic_profile_match="STANDARD_SPEECH",
                    scene_tempo_match="MODERATE",
                )
            ]
        else:
            primary = scores[0][0]
            top_conf = scores[0][1]
            secondary = scores[1][0] if len(scores) > 1 and scores[1][1] > 0.25 else None
            evidence = [
                CategoryEvidence(
                    category=item[0],
                    confidence_score=item[1],
                    matched_signals=item[2] if item[2] else ["Pacing alignment"],
                    acoustic_profile_match=item[3],
                    scene_tempo_match=item[4],
                )
                for item in scores[:3]
            ]

        return VideoCategoryAnalysis(
            primary_category=primary,
            secondary_category=secondary,
            overall_confidence=top_conf,
            evidence=evidence,
            is_owner_override=False,
            scoring_profile_applied=f"{primary.value}_PROFILE",
        )

    def get_category_scoring_weights(self, category: VideoCategory) -> Dict[str, float]:
        """Provides domain-tailored highlight weightings based on content category."""
        if category == VideoCategory.GAMING:
            return {"hook": 0.35, "retention": 0.25, "flow": 0.40, "energy_bonus": 1.2}
        elif category == VideoCategory.TECHNOLOGY:
            return {"hook": 0.30, "retention": 0.45, "flow": 0.25, "energy_bonus": 1.0}
        elif category == VideoCategory.PODCASTS_INTERVIEWS:
            return {"hook": 0.40, "retention": 0.40, "flow": 0.20, "energy_bonus": 0.9}
        elif category == VideoCategory.EDUCATION:
            return {"hook": 0.25, "retention": 0.55, "flow": 0.20, "energy_bonus": 0.8}
        elif category == VideoCategory.SPORTS:
            return {"hook": 0.40, "retention": 0.20, "flow": 0.40, "energy_bonus": 1.3}
        elif category == VideoCategory.COMEDY:
            return {"hook": 0.45, "retention": 0.35, "flow": 0.20, "energy_bonus": 1.1}
        return {"hook": 0.35, "retention": 0.35, "flow": 0.30, "energy_bonus": 1.0}
