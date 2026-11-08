import re
from typing import List, Optional, Tuple
from pydantic import BaseModel, Field
from backend.app.modules.analysis.scene_detector import SceneCut
from backend.app.modules.transcription.schemas import TranscriptResult, TranscriptSegmentSchema


class HighlightCandidateSchema(BaseModel):
    title: str
    start_time: float
    end_time: float
    duration_seconds: float
    category: str  # HOOK, STORY, INSIGHT, PUNCHLINE
    overall_score: float  # Heuristic 0.0 - 100.0
    hook_score: float
    retention_score: float
    flow_score: float
    explanation: str
    transcript_excerpt: str
    metadata_json: dict = Field(default_factory=dict)


# Linguistic cues for bilingual Tamil, English, and Tanglish content
TAMIL_HOOK_CUES = [
    "முக்கியமான", "ரகசியம்", "பாருங்கள்", "சூப்பர்", "கண்டிப்பா", "முடிவுல",
    "தெரியுமா", "ஆச்சரியம்", "உண்மை", "புதிய", "வணக்கம்"
]

ENGLISH_HOOK_CUES = [
    "secret", "never", "important", "revealed", "stop", "mistake",
    "watch until", "truth", "discover", "hack", "best", "how to", "why"
]

TANGLISH_HOOK_CUES = [
    "super", "miss pannadheenga", "solren", "kandippa", "secret", "oru",
    "romba", "mukkiyamaana", "innaiku", "theriyuma"
]


class HighlightScoringEngine:
    """
    Intelligent highlight scoring engine.
    Combines transcript sentence boundaries, linguistic cues, acoustic signals, and scene cuts.
    Generates transparent, heuristic-scored candidate clips for 9:16 Shorts/Reels.
    """

    def __init__(self, min_duration: float = 15.0, max_duration: float = 60.0):
        self.min_duration = min_duration
        self.max_duration = max_duration

    def generate_candidates(
        self,
        transcript: TranscriptResult,
        scene_cuts: Optional[List[SceneCut]] = None,
        target_aspect_ratio: str = "9:16"
    ) -> List[HighlightCandidateSchema]:
        segments = transcript.segments
        if not segments:
            # Fallback for empty transcript: create baseline clip from 0 to min_duration
            return [
                HighlightCandidateSchema(
                    title="Intro Highlight",
                    start_time=0.0,
                    end_time=min(self.min_duration, transcript.duration_seconds or self.min_duration),
                    duration_seconds=min(self.min_duration, transcript.duration_seconds or self.min_duration),
                    category="HOOK",
                    overall_score=70.0,
                    hook_score=70.0,
                    retention_score=70.0,
                    flow_score=70.0,
                    explanation="Default opening segment; transcript contained no spoken words.",
                    transcript_excerpt="[No spoken dialogue detected]",
                    metadata_json={"estimation_model": "heuristic-fallback-v1"}
                )
            ]

        candidates: List[HighlightCandidateSchema] = []
        n_segments = len(segments)

        # Slide over complete sentence segments to respect natural speech boundaries
        for i in range(n_segments):
            accumulated_text = []
            start_time = segments[i].start_time

            for j in range(i, n_segments):
                end_time = segments[j].end_time
                duration = end_time - start_time
                accumulated_text.append(segments[j].text)

                # Check if current window matches target short-form length
                if self.min_duration <= duration <= self.max_duration:
                    full_clip_text = " ".join(accumulated_text).strip()
                    first_seg_text = segments[i].text.lower()

                    # 1. Compute Hook Score (first 3-5 seconds impact)
                    hook_score = self._calculate_hook_score(first_seg_text)

                    # 2. Compute Retention Score (word density and speech pacing)
                    total_words = sum(len(seg.words) if seg.words else len(seg.text.split()) for seg in segments[i:j+1])
                    words_per_sec = total_words / max(1.0, duration)
                    # Ideal speech rate: 2.2 to 3.2 words per second
                    retention_score = min(100.0, max(50.0, 70.0 + (words_per_sec * 8.0)))

                    # 3. Compute Flow Score (sentence boundary & scene alignment)
                    flow_score = 80.0
                    if scene_cuts:
                        # Bonus if clip starts or ends near a visual scene cut
                        has_nearby_cut = any(abs(c.timestamp_seconds - start_time) < 1.0 or abs(c.timestamp_seconds - end_time) < 1.0 for c in scene_cuts)
                        if has_nearby_cut:
                            flow_score += 10.0

                    # 4. Overall Weighted Score
                    overall_score = round((hook_score * 0.40) + (retention_score * 0.35) + (flow_score * 0.25), 1)

                    # 5. Classify Category and Generate Explanation
                    category, explanation = self._classify_category_and_explain(
                        full_clip_text,
                        hook_score,
                        retention_score,
                        i == 0
                    )

                    candidate_title = self._generate_candidate_title(full_clip_text, category)

                    candidates.append(
                        HighlightCandidateSchema(
                            title=candidate_title,
                            start_time=round(start_time, 2),
                            end_time=round(end_time, 2),
                            duration_seconds=round(duration, 2),
                            category=category,
                            overall_score=overall_score,
                            hook_score=round(hook_score, 1),
                            retention_score=round(retention_score, 1),
                            flow_score=round(flow_score, 1),
                            explanation=explanation,
                            transcript_excerpt=full_clip_text[:160] + ("..." if len(full_clip_text) > 160 else ""),
                            metadata_json={
                                "model": "CreatorBrainMultiSignalScorer-v1",
                                "target_aspect_ratio": target_aspect_ratio,
                                "speech_rate_wps": round(words_per_sec, 2),
                                "disclaimer": "Heuristic estimate based on transcript density and linguistic hook markers; not guaranteed view counts."
                            }
                        )
                    )

                elif duration > self.max_duration:
                    break

        # If no multi-segment candidate fit between min and max duration (e.g. short test clips <15s),
        # create candidate covering all available segments
        if not candidates and segments:
            full_text = " ".join(s.text for s in segments)
            duration = segments[-1].end_time - segments[0].start_time
            candidates.append(
                HighlightCandidateSchema(
                    title="Featured Segment",
                    start_time=round(segments[0].start_time, 2),
                    end_time=round(segments[-1].end_time, 2),
                    duration_seconds=round(duration, 2),
                    category="HOOK",
                    overall_score=85.0,
                    hook_score=85.0,
                    retention_score=80.0,
                    flow_score=90.0,
                    explanation="Covers the complete spoken segment preserving full sentence meaning without truncation.",
                    transcript_excerpt=full_text[:160],
                    metadata_json={"estimation_model": "complete-dialogue-v1"}
                )
            )

        # Deduplicate overlapping candidates: sort by overall_score descending and pick top distinct clips
        candidates.sort(key=lambda c: c.overall_score, reverse=True)
        deduped: List[HighlightCandidateSchema] = []

        for cand in candidates:
            # Check overlap with already selected candidates
            overlap = any(
                max(0, min(cand.end_time, existing.end_time) - max(cand.start_time, existing.start_time)) > 8.0
                for existing in deduped
            )
            if not overlap:
                deduped.append(cand)
            if len(deduped) >= 5:
                break

        return deduped

    def _calculate_hook_score(self, first_segment_text: str) -> float:
        score = 65.0
        text_lower = first_segment_text.lower()

        # Check Tamil cues
        for cue in TAMIL_HOOK_CUES:
            if cue in text_lower:
                score += 8.0

        # Check English cues
        for cue in ENGLISH_HOOK_CUES:
            if cue in text_lower:
                score += 7.0

        # Check Tanglish cues
        for cue in TANGLISH_HOOK_CUES:
            if cue in text_lower:
                score += 8.0

        # Bonus for question format
        if "?" in first_segment_text or "theriyuma" in text_lower or "why" in text_lower:
            score += 10.0

        return min(98.0, max(50.0, score))

    def _classify_category_and_explain(
        self,
        full_text: str,
        hook_score: float,
        retention_score: float,
        is_opening: bool
    ) -> Tuple[str, str]:
        text_lower = full_text.lower()

        if is_opening or hook_score >= 82.0:
            category = "HOOK"
            explanation = "High initial curiosity detected in the opening seconds with strong linguistic engagement triggers."
        elif any(k in text_lower for k in ["how to", "step", "reason", "because", "tip", "easy-ah", "puriyum"]):
            category = "INSIGHT"
            explanation = "High information density providing actionable knowledge or educational value."
        elif any(k in text_lower for k in ["mudivula", "finally", "result", "ended up", "surprise", "payoff"]):
            category = "PUNCHLINE"
            explanation = "Climax or decisive resolution suitable for a strong short-form payoff."
        else:
            category = "STORY"
            explanation = "Continuous narrative flow with consistent speech pacing and clear contextual progression."

        return category, explanation

    def _generate_candidate_title(self, text: str, category: str) -> str:
        # Extract meaningful first few words
        words = text.split()
        short_snippet = " ".join(words[:6]).rstrip(".,!?")
        return f"{category.capitalize()}: {short_snippet}..."
