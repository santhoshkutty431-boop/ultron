from typing import Optional

TAMIL_HOOK_CUES = [
    "முக்கியமான", "ரகசியம்", "பாருங்கள்", "சூப்பர்", "கண்டிப்பா", "முடிவுல",
    "தெரியுமா", "ஆச்சரியம்", "உண்மை", "புதிய", "வணக்கம்", "கேளுங்கள்", "அதிர்ச்சி"
]

ENGLISH_HOOK_CUES = [
    "secret", "never", "important", "revealed", "stop", "mistake",
    "watch until", "truth", "discover", "hack", "best", "how to", "why",
    "the biggest", "don't do this", "warning"
]

TANGLISH_HOOK_CUES = [
    "super", "miss pannadheenga", "solren", "kandippa", "secret", "oru",
    "romba", "mukkiyamaana", "innaiku", "theriyuma", "paaru", "koodadhu"
]


class HookHeuristic:
    """Evaluates opening curiosity and engagement markers in first 3-5 seconds."""

    def evaluate(self, first_segment_text: str, language: str = "ta-en") -> float:
        score = 65.0
        text_lower = first_segment_text.lower()

        # Language-specific cue checks
        if language in ("ta", "ta-en"):
            for cue in TAMIL_HOOK_CUES:
                if cue in first_segment_text:
                    score += 8.0

        if language in ("en", "ta-en"):
            for cue in ENGLISH_HOOK_CUES:
                if cue in text_lower:
                    score += 7.0

        if language in ("ta-en", "tanglish"):
            for cue in TANGLISH_HOOK_CUES:
                if cue in text_lower:
                    score += 8.0

        # Question / Curiosity hook bonus
        if "?" in first_segment_text or "theriyuma" in text_lower or text_lower.startswith("why"):
            score += 10.0

        return min(98.0, max(50.0, score))
