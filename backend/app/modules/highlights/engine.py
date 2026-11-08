from typing import List, Optional, Tuple
from pydantic import BaseModel, Field
from backend.app.modules.analysis.scene_detector import SceneCut
from backend.app.modules.highlights.heuristics.context_completeness import ContextCompletenessHeuristic
from backend.app.modules.highlights.heuristics.deduplication import ClipDeduplicator
from backend.app.modules.highlights.heuristics.hook import HookHeuristic
from backend.app.modules.highlights.heuristics.pacing import SpeechPacingHeuristic
from backend.app.modules.highlights.heuristics.scene_alignment import SceneAlignmentHeuristic
from backend.app.modules.highlights.heuristics.story_payoff import StoryPayoffHeuristic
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


class HighlightScoringEngine:
    """
    Modular intelligent highlight scoring engine.
    Combines sentence boundaries, linguistic hook cues, speech pacing,
    context completeness, story payoff detection, and visual scene transitions.
    """

    def __init__(self, min_duration: float = 15.0, max_duration: float = 60.0):
        self.min_duration = min_duration
        self.max_duration = max_duration
        self.hook_heuristic = HookHeuristic()
        self.pacing_heuristic = SpeechPacingHeuristic()
        self.context_heuristic = ContextCompletenessHeuristic()
        self.scene_heuristic = SceneAlignmentHeuristic()
        self.story_heuristic = StoryPayoffHeuristic()
        self.deduplicator = ClipDeduplicator()

    def generate_candidates(
        self,
        transcript: TranscriptResult,
        scene_cuts: Optional[List[SceneCut]] = None,
        target_aspect_ratio: str = "9:16"
    ) -> List[HighlightCandidateSchema]:
        segments = transcript.segments
        language = transcript.language or "ta-en"

        if not segments:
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
                    explanation="Default opening segment; transcript contained no spoken dialogue.",
                    transcript_excerpt="[No spoken dialogue detected]",
                    metadata_json={
                        "estimation_model": "heuristic-fallback-v2",
                        "disclaimer": "Heuristic estimate only; not actual retention, virality or guaranteed view counts."
                    }
                )
            ]

        candidates: List[HighlightCandidateSchema] = []
        n_segments = len(segments)

        for i in range(n_segments):
            accumulated_text = []
            start_time = segments[i].start_time

            for j in range(i, n_segments):
                end_time = segments[j].end_time
                duration = end_time - start_time
                accumulated_text.append(segments[j].text)

                if self.min_duration <= duration <= self.max_duration:
                    sub_segments = segments[i:j+1]
                    full_clip_text = " ".join(accumulated_text).strip()
                    first_seg_text = segments[i].text

                    # 1. Hook Score
                    hook_score = self.hook_heuristic.evaluate(first_seg_text, language=language)

                    # 2. Speech Pacing Score
                    total_words = sum(len(seg.words) if seg.words else len(seg.text.split()) for seg in sub_segments)
                    pacing_score = self.pacing_heuristic.evaluate(total_words, duration, language=language)

                    # 3. Context Completeness Score
                    context_score = self.context_heuristic.evaluate(sub_segments)

                    # 4. Scene Alignment Score
                    scene_score = self.scene_heuristic.evaluate(start_time, end_time, scene_cuts)

                    # 5. Story Payoff & Category
                    category, explanation, payoff_score = self.story_heuristic.evaluate(
                        full_clip_text,
                        hook_score,
                        is_opening=(i == 0)
                    )

                    # Retention combined score: 65% pacing + 35% context completeness
                    retention_score = round((pacing_score * 0.65) + (context_score * 0.35), 1)
                    # Flow score: 60% scene alignment + 40% payoff
                    flow_score = round((scene_score * 0.60) + (payoff_score * 0.40), 1)

                    # Overall Weighted Score
                    overall_score = round((hook_score * 0.40) + (retention_score * 0.35) + (flow_score * 0.25), 1)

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
                                "model": "CreatorBrainMultiSignalScorer-v2",
                                "target_aspect_ratio": target_aspect_ratio,
                                "speech_rate_wps": round(total_words / max(1.0, duration), 2),
                                "language_profile": language,
                                "context_score": round(context_score, 1),
                                "disclaimer": "Heuristic estimate based on dialogue pacing, linguistic hook markers, and scene boundaries. Never claims actual virality or predicted platform views."
                            }
                        )
                    )
                elif duration > self.max_duration:
                    break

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
                    metadata_json={
                        "estimation_model": "complete-dialogue-v2",
                        "disclaimer": "Heuristic estimate based on dialogue pacing. Never claims actual virality or predicted views."
                    }
                )
            )

        return self.deduplicator.deduplicate(candidates, max_clips=5, max_overlap_seconds=6.0)

    @staticmethod
    def _generate_candidate_title(text: str, category: str) -> str:
        words = text.split()
        short_snippet = " ".join(words[:6]).rstrip(".,!?")
        return f"{category.capitalize()}: {short_snippet}..."
