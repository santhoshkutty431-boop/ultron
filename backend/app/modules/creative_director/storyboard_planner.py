"""
CREATOR OS — Autonomous Creative Director: Storyboard Planner (Part 2 & Part 8)
Breaks down screenplay scenes into visual shot sequences with framing,
camera motion, character composition, visual prompts, and audio cues.
"""

from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from backend.app.db.models import CharacterBible, Script, Storyboard


class ShotPrompt(BaseModel):
    scene_number: int
    scene_heading: str
    camera_direction: str
    visual_description: str
    visual_prompt: str
    emotion_target: str
    dialogue_line: str
    duration_seconds: float
    audio_cue: str


class StoryboardPlanner:
    """Plans visual shot sequences, camera framing, and generative visual prompts."""

    CAMERA_DIRECTIONS = ["WIDE_ESTABLISHING", "MEDIUM_TWO_SHOT", "CLOSE_UP_REACTION", "DYNAMIC_LOW_ANGLE"]

    def __init__(self, db: Session):
        self.db = db

    def plan_storyboard(
        self,
        script: Script,
        characters: Optional[List[CharacterBible]] = None,
        style_preset: str = "2D_CARTOON",
    ) -> List[Storyboard]:
        """Translates script scene beats into persistent storyboard shots."""
        scenes_data: List[Dict[str, Any]] = script.dialogue_json or []
        storyboards: List[Storyboard] = []

        char_names = [c.name for c in characters] if characters else ["Kavi", "Mani"]

        for idx, scene in enumerate(scenes_data, start=1):
            cam = self.CAMERA_DIRECTIONS[(idx - 1) % len(self.CAMERA_DIRECTIONS)]
            emotion = scene.get("emotion_target", "CURIOSITY")
            heading = scene.get("heading", f"SCENE {idx}")
            dialogue_list = scene.get("dialogue", [])
            first_line = dialogue_list[0].get("text", "") if dialogue_list else ""

            prompt_desc = (
                f"High quality {style_preset.lower().replace('_', ' ')} illustration of {', '.join(char_names)} in "
                f"{heading}, {cam.lower().replace('_', ' ')}, expression: {emotion.lower()}, "
                f"vibrant clean colors, cinematic composition, award winning cartoon style."
            )

            sb = Storyboard(
                script_id=script.id,
                scene_number=idx,
                scene_heading=heading,
                visual_description=scene.get("visual_action", f"Shot {idx} depicting {heading}"),
                camera_direction=cam,
                emotion_target=emotion,
                character_ids=char_names,
                dialogue_line=first_line,
                duration_seconds=round(max(4.0, len(first_line) * 0.08 + 2.0), 1),
                visual_prompt=prompt_desc,
                audio_cue=f"{emotion}_BACKGROUND_SCORE",
            )
            self.db.add(sb)
            storyboards.append(sb)

        self.db.commit()
        for sb in storyboards:
            self.db.refresh(sb)

        return storyboards
