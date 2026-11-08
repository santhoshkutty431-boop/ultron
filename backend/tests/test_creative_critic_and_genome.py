import pytest
import uuid
from backend.app.db.models import Project, Script, User
from backend.app.modules.creative_critic.critic_engine import AutonomousCreativeCritic
from backend.app.modules.creative_director.concept_engine import ConceptEngine
from backend.app.modules.creative_genome.genome_manager import CreativeGenomeManager, GenomeProfile


def test_creative_critic_script_evaluation(db_session):
    critic = AutonomousCreativeCritic(db_session)
    user = User(username=f"u_{uuid.uuid4().hex[:6]}", hashed_password="pwd")
    db_session.add(user)
    db_session.commit()

    proj = Project(owner_id=user.id, name="Critic Project", project_type="ORIGINAL_CREATION")
    db_session.add(proj)
    db_session.commit()

    concept = ConceptEngine(db_session).generate_concept_from_direction(
        project_id=proj.id,
        creative_direction="Test script for criticism",
    )

    script = Script(
        concept_id=concept.id,
        title="Test Script",
        logline="Logline",
        synopsis="Synopsis",
        dialogue_json=[
            {
                "scene_number": 1,
                "heading": "SCENE 1",
                "dialogue": [
                    {"character_name": "A", "text": "Why is this door locked? What is the secret?", "language": "en"}
                ],
            },
            {
                "scene_number": 2,
                "heading": "SCENE 2",
                "dialogue": [
                    {"character_name": "B", "text": "Look at the clue on the wall!", "language": "en"}
                ],
            },
            {
                "scene_number": 3,
                "heading": "SCENE 3",
                "dialogue": [
                    {"character_name": "A", "text": "We solved it! Amazing!", "language": "en"}
                ],
            },
        ],
        scene_count=3,
        status="SCRIPTED",
    )
    db_session.add(script)
    db_session.commit()

    review = critic.evaluate_script(script, iteration_number=1)
    assert review.id is not None
    assert review.overall_score > 70.0
    assert review.verdict == "APPROVED_FOR_REVIEW"
    assert len(review.strengths) > 0


def test_creative_critic_render_qa_evaluation(db_session):
    critic = AutonomousCreativeCritic(db_session)
    # Valid QA
    review_pass = critic.evaluate_render_qa(
        render_version_id="rv_123",
        qa_report={"status": "PASSED", "decode_check": True, "black_frames": 0},
    )
    assert review_pass.verdict == "APPROVED_FOR_REVIEW"
    assert review_pass.visual_quality_score == 95.0

    # Defective QA with black frames
    review_fail = critic.evaluate_render_qa(
        render_version_id="rv_456",
        qa_report={"status": "FAILED", "decode_check": False, "black_frames": 12},
    )
    assert review_fail.verdict == "REVISION_REQUESTED"
    assert review_fail.visual_quality_score < 60.0
    assert len(review_fail.revision_instructions) > 0


def test_creative_genome_and_experiment(db_session):
    user = User(username=f"u_{uuid.uuid4().hex[:6]}", hashed_password="pwd")
    db_session.add(user)
    db_session.commit()

    proj = Project(owner_id=user.id, name="Genome Project", project_type="ORIGINAL_CREATION")
    db_session.add(proj)
    db_session.commit()

    mgr = CreativeGenomeManager(db_session)
    genome = mgr.get_or_create_genome(user.id)
    assert genome.channel_name == "Creator OS Originals"

    # Update preferences
    updated = mgr.update_genome(user.id, {"humor_style": "SATIRICAL_WITTY", "channel_name": "Tamil Tech & Fun"})
    assert updated.humor_style == "SATIRICAL_WITTY"
    assert updated.channel_name == "Tamil Tech & Fun"

    # Record experiment
    exp = mgr.record_experiment(
        project_id=proj.id,
        hypothesis="Comedic animated shorts will achieve 30% higher completion than static slide shorts.",
        treatments={"treatment_a": "2D Animation", "treatment_b": "Slide Explainer"},
    )
    assert exp.id is not None
    assert exp.status == "ACTIVE"
