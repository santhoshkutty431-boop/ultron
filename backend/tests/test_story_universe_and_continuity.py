import pytest
import uuid
from backend.app.db.models import Project, User
from backend.app.modules.story_universe.manager import (
    CharacterProfile,
    StoryUniverseManager,
    UniverseProfile,
)


def test_story_universe_creation_and_character_memory(db_session):
    manager = StoryUniverseManager(db_session)
    user = User(username=f"u_{uuid.uuid4().hex[:6]}", hashed_password="pwd")
    db_session.add(user)
    db_session.commit()

    proj = Project(owner_id=user.id, name="Universe Project", project_type="ORIGINAL_CREATION")
    db_session.add(proj)
    db_session.commit()

    # 1. Create Universe
    univ = manager.create_universe(
        project_id=proj.id,
        profile=UniverseProfile(
            name="Tamil Nadu Cyber Detectives",
            genre="Mystery",
            description="Futuristic Chennai with quirky mystery-solving companions.",
            world_rules={"magic_allowed": False, "forbidden_elements": ["Copyrighted Superheroes"]},
        ),
    )
    assert univ.id is not None
    assert univ.name == "Tamil Nadu Cyber Detectives"

    # 2. Add Character
    char = manager.add_character(
        universe_id=univ.id,
        profile=CharacterProfile(
            name="Velu",
            archetype="Cynical Cyber Detective",
            species_or_type="HUMAN",
            appearance_description="Sharp-eyed middle aged detective with glowing augmented spectacles.",
            personality_traits=["Observant", "Dry Humor", "Relatable"],
            visual_seed=505,
        ),
    )
    assert char.id is not None
    assert char.visual_seed == 505

    # 3. Copyright protection test: Rejects known copyrighted names
    with pytest.raises(ValueError, match="infringes third-party copyright"):
        manager.add_character(
            universe_id=univ.id,
            profile=CharacterProfile(
                name="Batman",
                archetype="Vigilante",
                appearance_description="Dark cowl and cape",
            ),
        )


def test_episodic_continuity_verification(db_session):
    manager = StoryUniverseManager(db_session)
    user = User(username=f"u_{uuid.uuid4().hex[:6]}", hashed_password="pwd")
    db_session.add(user)
    db_session.commit()

    proj = Project(owner_id=user.id, name="Continuity Project", project_type="ORIGINAL_CREATION")
    db_session.add(proj)
    db_session.commit()

    univ = manager.create_universe(
        project_id=proj.id,
        profile=UniverseProfile(
            name="Mystery Manor",
            genre="Mystery",
            description="A haunted estate with strict rules.",
            world_rules={"forbidden_elements": ["Lethal weapons"]},
        ),
    )

    manager.add_character(
        universe_id=univ.id,
        profile=CharacterProfile(
            name="Arun",
            archetype="Investigator",
            appearance_description="Young journalist with notebook",
        ),
    )

    # Record an unresolved clue
    manager.record_clue(
        universe_id=univ.id,
        mystery_name="The Locked Room Safe",
        clue_description="An antique key was found in the garden fountain.",
    )

    # Verify continuity with an unregistered character and forbidden element
    report = manager.verify_continuity(
        universe_id=univ.id,
        episode_number=2,
        script_dialogue=[
            {"character_name": "Arun", "text": "I found the key!"},
            {"character_name": "UnknownGhost", "text": "Who enters my room?"},  # Unregistered
        ],
        scene_descriptions=[
            "Arun reaches into the desk and pulls out a lethal weapons box."  # Forbidden world element
        ],
    )

    assert not report.is_valid  # Has an ERROR conflict due to forbidden element
    assert len(report.conflicts) == 2
    assert report.conflicts[0].field == "character_presence"
    assert report.conflicts[1].field == "world_rules"
    assert len(report.unresolved_mysteries) == 1
