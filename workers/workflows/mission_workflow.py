"""
CREATOR OS — Durable Temporal Autonomous Mission Workflow
Orchestrates long-running creative missions safely across worker restarts, pause/resume
signals, scene generation checkpoints, and multi-scene FFmpeg assembly & QA.
"""

from datetime import timedelta
from typing import Any, Dict, List
from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from workers.activities.mission_activities import (
        assemble_and_verify_mission_activity,
        checkpoint_scene_clip_activity,
        plan_mission_activity,
        prepare_flow_session_activity,
    )


@workflow.defn
class AutonomousMissionWorkflow:
    """
    Durable coordinator for an end-to-end CREATOR OS production mission.
    Coordinates planning -> scene ingestion signals -> multi-scene FFmpeg render -> Approval Center.
    """

    def __init__(self) -> None:
        self._paused: bool = False
        self._cancelled: bool = False
        self._pending_scene_clips: List[Dict[str, Any]] = []
        self._ready_to_assemble: bool = False
        self._last_status: str = "QUEUED"

    @workflow.signal
    def signal_scene_clip(self, scene_payload: Dict[str, Any]) -> None:
        self._pending_scene_clips.append(scene_payload)

    @workflow.signal
    def signal_pause(self) -> None:
        self._paused = True

    @workflow.signal
    def signal_resume(self) -> None:
        self._paused = False

    @workflow.signal
    def signal_cancel(self) -> None:
        self._cancelled = True

    @workflow.signal
    def signal_ready_to_assemble(self) -> None:
        self._ready_to_assemble = True

    @workflow.query
    def query_state(self) -> Dict[str, Any]:
        return {
            "paused": self._paused,
            "cancelled": self._cancelled,
            "ready_to_assemble": self._ready_to_assemble,
            "queued_scene_clips": len(self._pending_scene_clips),
            "last_status": self._last_status,
        }

    @workflow.run
    async def run(self, input_payload: Dict[str, Any]) -> Dict[str, Any]:
        retry_policy = RetryPolicy(
            initial_interval=timedelta(seconds=3),
            backoff_coefficient=2.0,
            maximum_interval=timedelta(seconds=30),
            maximum_attempts=3,
        )

        # Step 1: Idempotent creative planning
        snapshot = await workflow.execute_activity(
            plan_mission_activity,
            input_payload,
            start_to_close_timeout=timedelta(minutes=5),
            heartbeat_timeout=timedelta(seconds=60),
            retry_policy=retry_policy,
        )
        mission_id = snapshot["mission_id"]
        self._last_status = snapshot["status"]

        # Optional session update if browser info supplied up front
        if input_payload.get("browser_conversation_id") or input_payload.get("flow_account_status"):
            snapshot = await workflow.execute_activity(
                prepare_flow_session_activity,
                {
                    "mission_id": mission_id,
                    "browser_conversation_id": input_payload.get("browser_conversation_id"),
                    "browser_status": input_payload.get("browser_status"),
                    "flow_project_url": input_payload.get("flow_project_url"),
                    "flow_account_status": input_payload.get("flow_account_status"),
                    "credit_allowance": input_payload.get("credit_allowance"),
                },
                start_to_close_timeout=timedelta(minutes=2),
                heartbeat_timeout=timedelta(seconds=45),
                retry_policy=retry_policy,
            )

        # If caller only wanted durable planning (auto_assemble=False), wait for scene signals or finish phase cleanly
        if not input_payload.get("wait_for_scenes", False):
            if input_payload.get("auto_assemble", False):
                self._ready_to_assemble = True
            else:
                return snapshot

        # Step 2: Process incoming scene clip ingestion signals until cancelled or ready to assemble
        while not self._cancelled:
            while self._pending_scene_clips:
                clip_item = self._pending_scene_clips.pop(0)
                clip_item.setdefault("mission_id", mission_id)
                await workflow.execute_activity(
                    checkpoint_scene_clip_activity,
                    clip_item,
                    start_to_close_timeout=timedelta(minutes=10),
                    heartbeat_timeout=timedelta(seconds=60),
                    retry_policy=retry_policy,
                )

            if self._ready_to_assemble and not self._paused:
                break

            await workflow.wait_condition(
                lambda: bool(self._pending_scene_clips) or self._cancelled or (self._ready_to_assemble and not self._paused),
                timeout=timedelta(hours=24),
            )

        if self._cancelled:
            self._last_status = "CANCELLED"
            return {"mission_id": mission_id, "status": "CANCELLED"}

        # Step 3: Multi-scene FFmpeg assembly + RenderQA + Approval Center
        self._last_status = "RENDERING_FINAL"
        assemble_result = await workflow.execute_activity(
            assemble_and_verify_mission_activity,
            {
                "mission_id": mission_id,
                "bgm_path": input_payload.get("bgm_path"),
                "burn_subtitles": input_payload.get("burn_subtitles", True),
                "auto_tts_dialogue": input_payload.get("auto_tts_dialogue", False),
                "verify_genuine_motion": input_payload.get("verify_genuine_motion", True),
            },
            start_to_close_timeout=timedelta(minutes=25),
            heartbeat_timeout=timedelta(seconds=90),
            retry_policy=retry_policy,
        )
        self._last_status = assemble_result.get("status", "AWAITING_APPROVAL")
        return assemble_result
