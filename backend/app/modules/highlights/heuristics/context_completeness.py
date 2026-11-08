from typing import List
from backend.app.modules.transcription.schemas import TranscriptSegmentSchema

DANGLING_OPENERS = [
    "but", "and", "so", "however", "therefore", "moreover",
    "ஆனால்", "மேலும்", "எனவே", "ஆகையால்", "appo", "aanaal"
]


class ContextCompletenessHeuristic:
    """
    Guards sentence completeness and ensures clips do not begin with dangling
    dependent conjunctions or truncate concluding thoughts.
    """

    def evaluate(self, segments: List[TranscriptSegmentSchema]) -> float:
        if not segments:
            return 50.0

        score = 80.0
        first_seg_text = segments[0].text.strip().lower()
        last_seg_text = segments[-1].text.strip()

        # Deduct if starting with dangling dependent conjunction
        for dangling in DANGLING_OPENERS:
            if first_seg_text.startswith(f"{dangling} "):
                score -= 15.0
                break

        # Bonus for terminal punctuation indicating complete thought
        if last_seg_text.endswith((".", "!", "?", "...", "।")):
            score += 10.0
        else:
            score -= 10.0

        return min(98.0, max(40.0, score))
