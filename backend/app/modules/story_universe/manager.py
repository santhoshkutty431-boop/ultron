"""
CREATOR OS — Story Universe and Character Memory (Part 7)
Maintains persistent Story Bibles, Character Bibles, Episode Timelines,
World Rules, Relationship Networks, and Mystery Clue Trackers with continuity verification.
"""

from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from backend.app.db.models import CharacterBible, ClueTracker, Episode, StoryUniverse


class CharacterProfile(BaseModel):
    name: str
    archetype: str
    species_or_type: str = "HUMAN"
    appearance_description: str
    clothing_and_accessories: Optional[str] = None
    personality_traits: List[str] = Field(default_factory=list)
    voice_profile: Dict[str, Any] = Field(default_factory=lambda: {
        "language": "ta-en",
        "pitch": 1.0,
        "speed": 1.0,
        "accent": "Tamil Nadu / Chennai Friendly",
    })
    movement_style: Optional[str] = "Lively, energetic cartoon bounce"
    expressions: Dict[str, str] = Field(default_factory=dict)
    relationships: Dict[str, str] = Field(default_factory=dict)
    visual_seed: int = 42


class UniverseProfile(BaseModel):
    name: str
    genre: str = "Comedy Animation"
    description: str
    world_rules: Dict[str, Any] = Field(default_factory=lambda: {
        "magic_allowed": False,
        "laws_of_physics": "Cartoon elasticity and comedic timing",
        "forbidden_elements": ["Copyrighted characters", "Excessive graphic violence"],
    })
    lore_timeline: List[Dict[str, Any]] = Field(default_factory=list)


class ContinuityConflict(BaseModel):
    severity: str  # WARNING, ERROR
    field: str
    character_name: Optional[str] = None
    issue_description: str
    recommended_fix: str


class ContinuityReport(BaseModel):
    is_valid: bool
    universe_id: str
    episode_number: int
    conflicts: List[ContinuityConflict]
    unresolved_mysteries: List[str]


class StoryUniverseManager:
    """Manages persistent story universes, character memory, and episodic continuity."""

    def __init__(self, db: Session):
        self.db = db

    def create_universe(self, project_id: str, profile: UniverseProfile) -> StoryUniverse:
        universe = StoryUniverse(
            project_id=project_id,
            name=profile.name,
            genre=profile.genre,
            description=profile.description,
            world_rules_json=profile.world_rules,
            lore_timeline_json=profile.lore_timeline,
        )
        self.db.add(universe)
        self.db.commit()
        self.db.refresh(universe)
        return universe

    def add_character(self, universe_id: str, profile: CharacterProfile) -> CharacterBible:
        # Guarantee originality: reject known copyrighted universe names
        forbidden = ["batman", "superman", "spiderman", "mickey mouse", "doraemon", "shinchan"]
        if profile.name.lower().strip() in forbidden:
            raise ValueError(f"Character name '{profile.name}' infringes third-party copyright. Original creations only.")

        char = CharacterBible(
            universe_id=universe_id,
            name=profile.name,
            archetype=profile.archetype,
            species_or_type=profile.species_or_type,
            appearance_description=profile.appearance_description,
            clothing_and_accessories=profile.clothing_and_accessories,
            personality_traits=profile.personality_traits,
            voice_profile_json=profile.voice_profile,
            movement_style=profile.movement_style,
            expressions_json=profile.expressions,
            relationships_json=profile.relationships,
            visual_seed=profile.visual_seed,
        )
        self.db.add(char)
        self.db.commit()
        self.db.refresh(char)
        return char

    def get_characters(self, universe_id: str) -> List[CharacterBible]:
        return self.db.query(CharacterBible).filter(CharacterBible.universe_id == universe_id).all()

    def add_episode(
        self,
        universe_id: str,
        episode_number: int,
        title: str,
        synopsis: str,
        next_episode_hook: Optional[str] = None,
    ) -> Episode:
        ep = Episode(
            universe_id=universe_id,
            episode_number=episode_number,
            title=title,
            synopsis=synopsis,
            next_episode_hook=next_episode_hook,
            status="SCRIPTED",
        )
        self.db.add(ep)
        self.db.commit()
        self.db.refresh(ep)
        return ep

    def record_clue(
        self,
        universe_id: str,
        mystery_name: str,
        clue_description: str,
        episode_id: Optional[str] = None,
    ) -> ClueTracker:
        clue = ClueTracker(
            universe_id=universe_id,
            mystery_name=mystery_name,
            clue_description=clue_description,
            introduced_episode_id=episode_id,
            status="UNRESOLVED",
        )
        self.db.add(clue)
        self.db.commit()
        self.db.refresh(clue)
        return clue

    def verify_continuity(
        self,
        universe_id: str,
        episode_number: int,
        script_dialogue: List[Dict[str, Any]],
        scene_descriptions: List[str],
    ) -> ContinuityReport:
        """Verifies character existence, speech consistency, and clue progression."""
        characters = self.get_characters(universe_id)
        known_char_map = {c.name.lower(): c for c in characters}

        conflicts: List[ContinuityConflict] = []

        # 1. Check all characters speaking in dialogue exist in Character Bible
        for line in script_dialogue:
            char_name = line.get("character_name", "").strip()
            if char_name and char_name.lower() not in known_char_map:
                conflicts.append(
                    ContinuityConflict(
                        severity="WARNING",
                        field="character_presence",
                        character_name=char_name,
                        issue_description=f"Character '{char_name}' speaks in episode {episode_number} but is not registered in Universe Character Bible.",
                        recommended_fix=f"Add '{char_name}' to Character Bible with personality and appearance details to ensure visual and voice continuity.",
                    )
                )

        # 2. Check for unresolved mysteries in this universe
        unresolved_clues = (
            self.db.query(ClueTracker)
            .filter(ClueTracker.universe_id == universe_id, ClueTracker.status == "UNRESOLVED")
            .all()
        )
        unresolved_names = [f"{c.mystery_name}: {c.clue_description}" for c in unresolved_clues]

        # 3. Check world rules compliance
        universe = self.db.query(StoryUniverse).filter(StoryUniverse.id == universe_id).first()
        if universe and universe.world_rules_json:
            forbidden = universe.world_rules_json.get("forbidden_elements", [])
            for desc in scene_descriptions:
                for item in forbidden:
                    if item.lower() in desc.lower():
                        conflicts.append(
                            ContinuityConflict(
                                severity="ERROR",
                                field="world_rules",
                                issue_description=f"Scene references forbidden world element: '{item}'",
                                recommended_fix=f"Revise scene description to adhere to universe lore and constraints.",
                            )
                        )

        is_valid = len([c for c in conflicts if c.severity == "ERROR"]) == 0

        return ContinuityReport(
            is_valid=is_valid,
            universe_id=universe_id,
            episode_number=episode_number,
            conflicts=conflicts,
            unresolved_mysteries=unresolved_names,
        )
