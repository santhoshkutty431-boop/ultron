from typing import Tuple

PUNCHLINE_CUES = [
    "mudivula", "finally", "result", "ended up", "surprise", "payoff",
    "கடைசியில்", "முடிவுல", "ஆச்சரியம்", "வெற்றி", "முடிஞ்சது"
]

INSIGHT_CUES = [
    "how to", "step", "reason", "because", "tip", "easy-ah", "puriyum",
    "வழிமுறை", "காரணம்", "டெக்னிக்", "விளக்கம்", "solution"
]


class StoryPayoffHeuristic:
    """Classifies narrative category and detects punchline or insight payoffs."""

    def evaluate(
        self,
        full_text: str,
        hook_score: float,
        is_opening: bool
    ) -> Tuple[str, str, float]:
        text_lower = full_text.lower()
        payoff_score = 75.0

        if is_opening or hook_score >= 82.0:
            category = "HOOK"
            explanation = "Opening section with high hook curiosity and linguistic engagement markers."
            payoff_score = 80.0
        elif any(cue in text_lower for cue in PUNCHLINE_CUES):
            category = "PUNCHLINE"
            explanation = "Decisive conclusion or narrative payoff providing satisfying short-form resolution."
            payoff_score = 90.0
        elif any(cue in text_lower for cue in INSIGHT_CUES):
            category = "INSIGHT"
            explanation = "High informative density delivering actionable technique or educational concept."
            payoff_score = 85.0
        else:
            category = "STORY"
            explanation = "Continuous narrative arc with steady conversational pacing and context."
            payoff_score = 75.0

        return category, explanation, payoff_score
