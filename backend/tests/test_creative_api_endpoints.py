import pytest
import uuid
from fastapi.testclient import TestClient

from backend.app.db.models import Project, Session as UserSession, User
from backend.app.main import app


def test_creative_api_lifecycle(client, db_session):
    # 1. Setup authenticated user
    user = User(username=f"creative_u_{uuid.uuid4().hex[:6]}", hashed_password="pwd")
    db_session.add(user)
    db_session.commit()

    token = f"tok_{uuid.uuid4().hex}"
    sess = UserSession(user_id=user.id, session_token=token, expires_at=pytest.importorskip("datetime").datetime.now(pytest.importorskip("datetime").timezone.utc) + pytest.importorskip("datetime").timedelta(hours=2))
    db_session.add(sess)
    db_session.commit()

    headers = {"X-Session-Token": token}

    # 2. Setup Project
    proj = Project(owner_id=user.id, name="Creative Studio Project", project_type="ORIGINAL_CREATION")
    db_session.add(proj)
    db_session.commit()

    # 3. Create Story Universe
    res_univ = client.post(
        "/api/v1/creative/universes",
        headers=headers,
        json={
            "project_id": proj.id,
            "name": "Animated Cafe",
            "genre": "Comedy",
            "description": "Talking coffee mugs and snacks.",
        },
    )
    assert res_univ.status_code == 200
    univ_id = res_univ.json()["id"]

    # 4. Add Character
    res_char = client.post(
        "/api/v1/creative/characters",
        headers=headers,
        json={
            "universe_id": univ_id,
            "name": "Muggy",
            "archetype": "Excited Beverage",
            "species_or_type": "TALKING_OBJECT",
            "appearance_description": "Blue ceramic mug with steam hair.",
            "visual_seed": 777,
        },
    )
    assert res_char.status_code == 200
    assert res_char.json()["name"] == "Muggy"

    # 5. Generate Concept
    res_concept = client.post(
        "/api/v1/creative/concepts/generate",
        headers=headers,
        json={
            "project_id": proj.id,
            "creative_direction": "Muggy tries iced coffee for the first time",
            "target_category": "ANIMATION",
        },
    )
    assert res_concept.status_code == 200
    concept_id = res_concept.json()["id"]
    assert len(res_concept.json()["alternatives_json"]) == 4

    # 6. Generate Script
    res_script = client.post(
        "/api/v1/creative/scripts/generate",
        headers=headers,
        json={
            "concept_id": concept_id,
            "universe_id": univ_id,
            "language": "ta-en",
            "scene_count": 3,
        },
    )
    assert res_script.status_code == 200
    script_id = res_script.json()["id"]
    assert len(res_script.json()["dialogue_json"]) == 3

    # 7. Detect Category Endpoint
    res_cat = client.post(
        "/api/v1/creative/category/detect",
        headers=headers,
        json={
            "transcript_text": "Here is the new smartphone speed test and display review.",
            "scene_cut_count": 10,
            "duration_seconds": 60.0,
            "has_speech": True,
        },
    )
    assert res_cat.status_code == 200
    assert res_cat.json()["primary_category"] == "TECHNOLOGY"

    # 8. Critic Evaluation Endpoint
    res_critic = client.post(
        f"/api/v1/creative/critic/evaluate-script/{script_id}",
        headers=headers,
    )
    assert res_critic.status_code == 200
    assert "verdict" in res_critic.json()

    # 9. Creative Genome Endpoint
    res_genome = client.get("/api/v1/creative/genome", headers=headers)
    assert res_genome.status_code == 200
    assert res_genome.json()["channel_name"] == "Creator OS Originals"

    # 10. Trends Endpoint
    res_trends = client.get("/api/v1/creative/trends", headers=headers)
    assert res_trends.status_code == 200
    assert len(res_trends.json()) >= 1
