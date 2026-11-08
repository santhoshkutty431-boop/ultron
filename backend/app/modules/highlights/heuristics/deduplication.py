from typing import List


class ClipDeduplicator:
    """Non-maximum suppression for overlapping highlight candidates."""

    @staticmethod
    def deduplicate(candidates: list, max_clips: int = 5, max_overlap_seconds: float = 6.0) -> list:
        # Sort candidates descending by overall score
        candidates.sort(key=lambda c: getattr(c, "overall_score", 0.0), reverse=True)
        selected = []

        for cand in candidates:
            cand_start = cand.start_time
            cand_end = cand.end_time

            # Compute overlap with all already accepted candidates
            has_excessive_overlap = False
            for accepted in selected:
                overlap = max(0.0, min(cand_end, accepted.end_time) - max(cand_start, accepted.start_time))
                if overlap > max_overlap_seconds:
                    has_excessive_overlap = True
                    break

            if not has_excessive_overlap:
                selected.append(cand)

            if len(selected) >= max_clips:
                break

        return selected
