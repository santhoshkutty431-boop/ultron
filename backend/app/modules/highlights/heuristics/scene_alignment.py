from typing import List, Optional
from backend.app.modules.analysis.scene_detector import SceneCut


class SceneAlignmentHeuristic:
    """Evaluates whether clip boundaries align with visual scene transitions."""

    def evaluate(
        self,
        start_time: float,
        end_time: float,
        scene_cuts: Optional[List[SceneCut]] = None
    ) -> float:
        if not scene_cuts:
            return 75.0  # Baseline when scene cuts are not available

        score = 75.0
        # Award bonus if start or end timestamp is within 0.8s of a scene transition
        start_aligned = any(abs(c.timestamp_seconds - start_time) <= 0.8 for c in scene_cuts)
        end_aligned = any(abs(c.timestamp_seconds - end_time) <= 0.8 for c in scene_cuts)

        if start_aligned:
            score += 10.0
        if end_aligned:
            score += 10.0

        return min(98.0, max(50.0, score))
