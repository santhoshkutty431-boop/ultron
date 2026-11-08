import pytest
import uuid
from backend.app.db.models import Project, User
from backend.app.modules.creative_director.concept_engine import ConceptEngine
from backend.app.modules.creative_director.scriptwriter import AutonomousScriptwriter
from backend.app.modules.creative_director.storyboard_planner import StoryboardPlanner
from backend.app.modules.emotion.arc_designer import EmotionalArcDesigner
from backend.app.modules.story_universe.manager import CharacterProfile, StoryUniverseManager, UniverseProfile


def test_concept_engine_generates_4_treatments(db_session):
    user = User(username=f"u_{uuid.uuid4().hex[:6]}", hashed_password="pwd")
    db_session.add(user)
    db_session.commit()

    proj = Project(owner_id=user.id, name="Creative Project", project_type="ORIGINAL_CREATION")
    db_session.add(proj)
    db_session.commit()

    engine = ConceptEngine(db_session)
    concept = engine.generate_concept_from_direction(
        project_id=proj.id,
        creative_direction="A robot learning the meaning of Chennai filter coffee",
        target_category="COMEDY",
        language="ta-en",
    )

    assert concept.id is not None
    assert len(concept.alternatives_json) == 4
    treatment_names = [t["treatment_name"] for t in concept.alternatives_json]
    assert "COMEDY_ANIMATION" in treatment_names
    assert "SUSPENSE_MYSTERY" in treatment_names
    assert "EMOTIONAL_INSPIRATION" in treatment_names
    assert "FAST_PACED_ENTERTAINMENT" in treatment_names


def test_scriptwriter_bilingual_dialogue_and_storyboard(db_session):
    user = User(username=f"u_{uuid.uuid4().hex[:6]}", hashed_password="pwd")
    db_session.add(user)
    db_session.commit()

    proj = Project(owner_id=user.id, name="Script Project", project_type="ORIGINAL_CREATION")
    db_session.add(proj)
    db_session.commit()

    # Universe & Characters
    univ_mgr = StoryUniverseManager(db_session)
    univ = univ_mgr.create_universe(
        project_id=proj.id,
        profile=UniverseProfile(name="Filter Coffee Chronicles", description="Robots in Chennai cafes."),
    )
    char1 = univ_mgr.add_character(
        universe_id=univ.id,
        profile=CharacterProfile(name="Robo-01", archetype="Curious Robot", species_or_type="TALKING_OBJECT", appearance_description="Brass robot"),
    )
    char2 = univ_mgr.add_character(
        universe_id=univ.id,
        profile=CharacterProfile(name="Murugan", archetype="Master Barista", species_or_type="HUMAN", appearance_description="Friendly cafe master"),
    )

    # Concept & Arc
    concept_eng = ConceptEngine(db_session)
    concept = concept_eng.generate_concept_from_direction(
        project_id=proj.id,
        creative_direction="Robo-01 attempts to brew the perfect filter coffee with Murugan.",
        target_category="ANIMATION",
    )

    designer = EmotionalArcDesigner()
    arc = designer.design_arc(genre_or_category="COMEDY", scene_count=3)

    # Scriptwriter
    writer = AutonomousScriptwriter(db_session)
    script_tamil = writer.write_script_from_concept(
        concept=concept,
        characters=[char1, char2],
        emotional_arc=arc,
        language="ta",
    )

    assert script_tamil.id is not None
    assert len(script_tamil.dialogue_json) == 3
    # Verify Tamil Unicode present in dialogue
    first_line = script_tamil.dialogue_json[0]["dialogue"][0]["text"]
    assert "வணக்கம்" in first_line

    # Storyboard Planner
    planner = StoryboardPlanner(db_session)
    storyboards = planner.plan_storyboard(script=script_tamil, characters=[char1, char2])
    assert len(storyboards) == 3
    assert storyboards[0].camera_direction in planner.CAMERA_DIRECTIONS
    assert "visual_prompt" in storyboards[0].__dict__
