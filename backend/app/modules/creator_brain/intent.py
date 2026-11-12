import re
from typing import Optional, Tuple
from backend.app.modules.creator_brain.schemas import (
    IntentCategory,
    IntentRequest,
    LanguageMode,
    ProjectType,
    ValidatedIntent,
)

TAMIL_UNICODE_PATTERN = re.compile(r"[\u0B80-\u0BFF]")
DURATION_PATTERN = re.compile(r"(\d+)\s*(?:s|sec|seconds|வினாடி|வினாடிகள்)", re.IGNORECASE)


def detect_language(text: str) -> LanguageMode:
    """Detect if text is Tamil, English, or mixed Tanglish."""
    has_tamil = bool(TAMIL_UNICODE_PATTERN.search(text))
    # Look for common Tanglish-specific markers and loan words
    tanglish_keywords = ["pannu", "podu", "pathi", "oru", "kadha", "solra", "tamil", "tanglish", "enna", "epdi", "parunga", "vaanga"]
    lower = text.lower()
    has_tanglish_keyword = any(kw in lower for kw in tanglish_keywords)
    has_latin = bool(re.search(r"[a-zA-Z]", text))

    if has_tamil and has_latin:
        return LanguageMode.TANGLISH
    elif has_tamil:
        return LanguageMode.TAMIL
    elif has_tanglish_keyword:
        return LanguageMode.TANGLISH
    elif has_latin:
        return LanguageMode.ENGLISH
    return LanguageMode.UNKNOWN


class IntentParser:
    """Parses creator instructions into typed, validated intents."""

    def parse(self, request: IntentRequest) -> ValidatedIntent:
        prompt = request.prompt.strip()
        lang = request.preferred_language or detect_language(prompt)
        lower = prompt.lower()

        # 1. Extract Target Duration
        duration = 45  # default duration in seconds
        duration_match = DURATION_PATTERN.search(prompt)
        if duration_match:
            try:
                duration = int(duration_match.group(1))
            except ValueError:
                pass

        # 2. Determine Category
        category = IntentCategory.UNKNOWN
        proj_type = None
        topic = prompt
        clarification = None

        ep_match = re.search(r"\b(?:continue|resume|அடுத்த)?\s*(?:the\s+)?(?:episode|ep|series|எபிசோட்)\s*(\d*)", lower)
        if (ep_match and (ep_match.group(1) or "continue" in lower or "resume" in lower)) or "continue episode" in lower or "continue the series" in lower:
            category = IntentCategory.CONTINUE_EPISODE
            proj_type = ProjectType.ORIGINAL_CREATION
            if ep_match and ep_match.group(1):
                topic = f"Episode {int(ep_match.group(1)):02d}"
            else:
                topic = "Continue Series"
        elif any(w in lower for w in ["today's content", "todays content", "today content", "இன்றைய உள்ளடக்கம்", "இன்றைய கன்டென்ட்"]):
            category = IntentCategory.PREPARE_DAILY_CONTENT
            proj_type = ProjectType.ORIGINAL_CREATION
            topic = "Daily Content Preparation"
        elif any(w in lower for w in ["make something entertaining", "entertaining", "surprise me with a new idea", "surprise me", "think of something better", "something better"]):
            category = IntentCategory.CREATE_ENTERTAINMENT_CONCEPT
            proj_type = ProjectType.ORIGINAL_CREATION
            topic = "Entertaining Concept Discovery"
        elif any(w in lower for w in ["start a mystery story", "start a mystery", "new original series", "new series", "create a series", "create an original series", "create a complete season", "start a series", "புதிய தொடர்"]):
            category = IntentCategory.CREATE_SERIES
            proj_type = ProjectType.ORIGINAL_CREATION
        elif any(w in lower for w in ["pending reels", "pending reel", "show pending", "draft reels"]):
            category = IntentCategory.SHOW_PENDING_REELS
        elif any(w in lower for w in ["comments that need my attention", "audience comments", "need my attention", "respond to comments", "audience inbox", "கருத்துகள்"]):
            category = IntentCategory.AUDIENCE_COMMENTS
        elif any(w in lower for w in ["improve my channel", "improve channel", "last 10 reels", "reels performance", "analyse my", "analyze my", "performed better", "reels analytics"]):
            category = IntentCategory.ANALYZE_REELS
        elif any(w in lower for w in ["publish", "upload", "approve", "வெளியிடு", "அனுமதி"]):
            category = IntentCategory.REQUEST_APPROVAL
        elif any(w in lower for w in ["status", "progress", "state", "நிலைமை", "முடிந்ததா"]):
            category = IntentCategory.QUERY_STATUS
        elif any(w in lower for w in ["highlight", "clip", "podcast", "long video", "வெட்டு", "துண்டு"]):
            category = IntentCategory.REPURPOSE_LONG_VIDEO
            proj_type = ProjectType.LONG_TO_SHORTS
        elif any(w in lower for w in ["create", "generate", "make", "story", "brief", "உருவாக்கு", "படைக்க", "video"]):
            category = IntentCategory.CREATE_ORIGINAL_VIDEO
            proj_type = ProjectType.ORIGINAL_CREATION
        elif any(w in lower for w in ["remember", "style", "brand", "நினைவில் கொள்", "குரல்"]):
            category = IntentCategory.MANAGE_MEMORY
        else:
            category = IntentCategory.CREATE_ORIGINAL_VIDEO
            proj_type = ProjectType.ORIGINAL_CREATION
            clarification = "Defaulting to Original Creation. Specify if you want to repurpose an existing video."

        # Extract topic by stripping common action verbs
        clean_topic = re.sub(
            r"(?i)^(please\s+)?(create|generate|make|oru|podu|pannu|video|short|shorts|about|pathi|\d+\s*s|\d+\s*seconds)\s*",
            "",
            prompt
        ).strip()
        if clean_topic:
            topic = clean_topic

        return ValidatedIntent(
            category=category,
            raw_prompt=prompt,
            detected_language=lang,
            target_duration_seconds=duration,
            project_type=proj_type,
            extracted_topic=topic,
            clarification_needed=clarification,
            confidence=0.95
        )
