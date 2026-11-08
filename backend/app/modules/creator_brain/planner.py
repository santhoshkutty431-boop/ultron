import uuid
from typing import List
from backend.app.modules.creator_brain.schemas import (
    IntentCategory,
    PlanStep,
    StepStatus,
    TaskPlan,
    ValidatedIntent,
)


class TaskPlanner:
    """Decomposes validated intents into typed, dependency-ordered task plans (DAGs)."""

    def plan(self, intent: ValidatedIntent) -> TaskPlan:
        plan_id = f"plan-{uuid.uuid4().hex[:8]}"
        steps: List[PlanStep] = []

        if intent.category == IntentCategory.CREATE_ORIGINAL_VIDEO:
            steps = [
                PlanStep(
                    id="step-1",
                    name="Script Generation",
                    tool_name="generate_script",
                    parameters={
                        "topic": intent.extracted_topic,
                        "duration": intent.target_duration_seconds,
                        "language": intent.detected_language.value
                    },
                    dependencies=[],
                    estimated_cost=0.01
                ),
                PlanStep(
                    id="step-2",
                    name="Storyboard & Prompt Generation",
                    tool_name="generate_storyboard",
                    parameters={"duration": intent.target_duration_seconds},
                    dependencies=["step-1"],
                    estimated_cost=0.01
                ),
                PlanStep(
                    id="step-3",
                    name="Tamil/English Voice Synthesis",
                    tool_name="synthesize_speech",
                    parameters={"language": intent.detected_language.value},
                    dependencies=["step-1"],
                    estimated_cost=0.03
                ),
                PlanStep(
                    id="step-4",
                    name="Scene Visual Generation",
                    tool_name="generate_scene_assets",
                    parameters={"aspect_ratio": "9:16"},
                    dependencies=["step-2"],
                    estimated_cost=0.05
                ),
                PlanStep(
                    id="step-5",
                    name="FFmpeg 9:16 Video Composition & Captions",
                    tool_name="render_video_composition",
                    parameters={
                        "aspect_ratio": "9:16",
                        "burn_captions": True,
                        "font": "NotoSansTamil"
                    },
                    dependencies=["step-3", "step-4"],
                    estimated_cost=0.00
                ),
                PlanStep(
                    id="step-6",
                    name="Submit to Human Approval Queue",
                    tool_name="stage_for_approval",
                    parameters={"requires_owner_review": True},
                    dependencies=["step-5"],
                    estimated_cost=0.00
                )
            ]
        elif intent.category == IntentCategory.REPURPOSE_LONG_VIDEO:
            steps = [
                PlanStep(
                    id="step-1",
                    name="Extract Audio Stream",
                    tool_name="extract_audio",
                    parameters={"codec": "aac"},
                    dependencies=[],
                    estimated_cost=0.00
                ),
                PlanStep(
                    id="step-2",
                    name="Speech Transcription & Timestamps",
                    tool_name="transcribe_audio",
                    parameters={"language": intent.detected_language.value},
                    dependencies=["step-1"],
                    estimated_cost=0.02
                ),
                PlanStep(
                    id="step-3",
                    name="Scene & Shot Boundary Detection",
                    tool_name="detect_scenes",
                    parameters={"threshold": 0.3},
                    dependencies=[],
                    estimated_cost=0.00
                ),
                PlanStep(
                    id="step-4",
                    name="Multi-Signal Highlight Candidate Scoring",
                    tool_name="generate_highlight_candidates",
                    parameters={"target_duration": intent.target_duration_seconds},
                    dependencies=["step-2", "step-3"],
                    estimated_cost=0.02
                ),
                PlanStep(
                    id="step-5",
                    name="Render Preview Clips with Tamil Captions",
                    tool_name="render_preview_clips",
                    parameters={"aspect_ratio": "9:16"},
                    dependencies=["step-4"],
                    estimated_cost=0.00
                ),
                PlanStep(
                    id="step-6",
                    name="Submit Candidate Cards to Review Center",
                    tool_name="stage_for_approval",
                    parameters={"requires_owner_review": True},
                    dependencies=["step-5"],
                    estimated_cost=0.00
                )
            ]
        else:
            steps = [
                PlanStep(
                    id="step-1",
                    name="Execute Intent Operation",
                    tool_name=intent.category.value.lower(),
                    parameters={"raw_prompt": intent.raw_prompt},
                    dependencies=[],
                    estimated_cost=0.00
                )
            ]

        total_cost = sum(s.estimated_cost for s in steps)
        return TaskPlan(
            plan_id=plan_id,
            intent=intent,
            steps=steps,
            status=StepStatus.PENDING,
            total_estimated_cost=round(total_cost, 4)
        )
