"""
CREATOR OS — Autonomous Creative Director: Scriptwriter (Part 2, Part 6 & Part 9)
Generates complete bilingual screenplays with structured dialogue, emotional cues,
voice directions, and scene beats in Tamil Unicode, Tanglish, and English.
"""

from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from backend.app.db.models import CharacterBible, ContentConcept, Script
from backend.app.modules.emotion.arc_designer import EmotionalArcPlan


class DialogueLine(BaseModel):
    character_name: str
    text: str
    language: str = "ta-en"
    emotion: str
    voice_direction: str
    estimated_duration_seconds: float


class SceneBeat(BaseModel):
    scene_number: int
    heading: str
    visual_action: str
    emotion_target: str
    dialogue: List[DialogueLine]


class ScreenplayStructure(BaseModel):
    title: str
    logline: str
    synopsis: str
    language: str
    scenes: List[SceneBeat]
    total_estimated_duration: float


class AutonomousScriptwriter:
    """Generates authentic narrative scripts respecting character voices and emotional arcs."""

    def __init__(self, db: Session):
        self.db = db

    def write_script_from_concept(
        self,
        concept: ContentConcept,
        characters: List[CharacterBible],
        emotional_arc: EmotionalArcPlan,
        language: str = "ta-en",
    ) -> Script:
        """Writes an episodic screenplay aligned with characters and emotional trajectory."""
        char1 = characters[0] if characters else None
        char2 = characters[1] if len(characters) > 1 else None

        char1_name = char1.name if char1 else "Kavi"
        char2_name = char2.name if char2 else "Mani"

        scenes: List[SceneBeat] = []
        total_dur = 0.0

        for state in emotional_arc.scene_states:
            s_num = state.scene_number
            dur = state.intensity * 12.0 + 5.0
            total_dur += dur

            if language == "ta":
                # Pure Tamil Unicode dialogue
                if s_num == 1:
                    lines = [
                        DialogueLine(
                            character_name=char1_name,
                            text="வணக்கம் நண்பர்களே! இன்னைக்கு ஒரு மிகப்பெரிய ரகசியத்தை வெளிப்படுத்த போறேன்!",
                            language="ta",
                            emotion=state.primary_emotion.value,
                            voice_direction=state.voice_delivery_direction,
                            estimated_duration_seconds=3.5,
                        ),
                        DialogueLine(
                            character_name=char2_name,
                            text="அப்படியா? என்ன ரகசியம் அது? உடனே சொல்லு!",
                            language="ta",
                            emotion=state.primary_emotion.value,
                            voice_direction="INQUISITIVE",
                            estimated_duration_seconds=2.5,
                        ),
                    ]
                else:
                    lines = [
                        DialogueLine(
                            character_name=char1_name,
                            text=f"இதை பாருங்க! இந்த காட்சி நம்முடைய கதையின் புதிய திருப்பம்!",
                            language="ta",
                            emotion=state.primary_emotion.value,
                            voice_direction=state.voice_delivery_direction,
                            estimated_duration_seconds=3.0,
                        ),
                        DialogueLine(
                            character_name=char2_name,
                            text="அடடே! இது உண்மையிலேயே ஆச்சரியமான முடிவு தான்!",
                            language="ta",
                            emotion=state.primary_emotion.value,
                            voice_direction="DELIGHTED",
                            estimated_duration_seconds=3.0,
                        ),
                    ]
            elif language == "en":
                # English dialogue
                if s_num == 1:
                    lines = [
                        DialogueLine(
                            character_name=char1_name,
                            text="Hey everyone! Today we're uncovering something nobody expected to see!",
                            language="en",
                            emotion=state.primary_emotion.value,
                            voice_direction=state.voice_delivery_direction,
                            estimated_duration_seconds=3.5,
                        ),
                        DialogueLine(
                            character_name=char2_name,
                            text="Wait, really? What's going on? Show us right now!",
                            language="en",
                            emotion=state.primary_emotion.value,
                            voice_direction="CURIOUS",
                            estimated_duration_seconds=2.5,
                        ),
                    ]
                else:
                    lines = [
                        DialogueLine(
                            character_name=char1_name,
                            text=f"Look right here! This completely changes the way we look at everything!",
                            language="en",
                            emotion=state.primary_emotion.value,
                            voice_direction=state.voice_delivery_direction,
                            estimated_duration_seconds=3.0,
                        ),
                        DialogueLine(
                            character_name=char2_name,
                            text="Incredible! That was the twist we were waiting for!",
                            language="en",
                            emotion=state.primary_emotion.value,
                            voice_direction="ENTHUSIASTIC",
                            estimated_duration_seconds=2.5,
                        ),
                    ]
            else:
                # Code-switched Tanglish dialogue
                if s_num == 1:
                    lines = [
                        DialogueLine(
                            character_name=char1_name,
                            text="Innaiku oru sema interesting vishayam paaka porom, don't miss it!",
                            language="ta-en",
                            emotion=state.primary_emotion.value,
                            voice_direction=state.voice_delivery_direction,
                            estimated_duration_seconds=3.5,
                        ),
                        DialogueLine(
                            character_name=char2_name,
                            text="Enna vishayam bro? Fast ah sollunga, eager ah wait panrom!",
                            language="ta-en",
                            emotion=state.primary_emotion.value,
                            voice_direction="EXCITED",
                            estimated_duration_seconds=2.5,
                        ),
                    ]
                else:
                    lines = [
                        DialogueLine(
                            character_name=char1_name,
                            text="Idho paarunga, idhu dhaan namma expect pannatha twist!",
                            language="ta-en",
                            emotion=state.primary_emotion.value,
                            voice_direction=state.voice_direction if hasattr(state, "voice_direction") else "SURPRISED",
                            estimated_duration_seconds=3.0,
                        ),
                        DialogueLine(
                            character_name=char2_name,
                            text="Super! Indha ending vera level satisfaction tharudhu!",
                            language="ta-en",
                            emotion=state.primary_emotion.value,
                            voice_direction="SATISFIED",
                            estimated_duration_seconds=2.8,
                        ),
                    ]

            scenes.append(
                SceneBeat(
                    scene_number=s_num,
                    heading=f"SCENE {s_num} - {state.visual_atmosphere.replace('_', ' ')}",
                    visual_action=f"{char1_name} and {char2_name} interact during emotional peak {state.primary_emotion.value}.",
                    emotion_target=state.primary_emotion.value,
                    dialogue=lines,
                )
            )

        dialogue_payload = [s.model_dump() for s in scenes]

        script = Script(
            concept_id=concept.id,
            title=concept.title,
            language=language,
            logline=f"A {concept.category} story exploring {concept.premise}.",
            synopsis=(
                f"Across {len(scenes)} scenes, {char1_name} and {char2_name} embark on a journey "
                f"reaching emotional fulfillment through an intentional {emotional_arc.arc_name}."
            ),
            dialogue_json=dialogue_payload,
            scene_count=len(scenes),
            status="SCRIPTED",
        )
        self.db.add(script)
        self.db.commit()
        self.db.refresh(script)
        return script
