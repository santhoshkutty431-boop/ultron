import os
import pytest
import uuid
from pathlib import Path

from backend.app.db.models import Project, User
from backend.app.modules.production_manager.autonomous_manager import AutonomousProductionManager


def test_workflow_a_autonomous_animation_pipeline(db_session, tmp_path):
    user = User(username=f"u_{uuid.uuid4().hex[:6]}", hashed_password="pwd")
    db_session.add(user)
    db_session.commit()

    proj = Project(owner_id=user.id, name="Autonomous Animation Proj", project_type="ORIGINAL_CREATION")
    db_session.add(proj)
    db_session.commit()

    manager = AutonomousProductionManager(db_session, base_storage_dir=str(tmp_path))

    result = manager.execute_original_animation_pipeline(
        project_id=proj.id,
        creative_direction="A mischievous mango tries to avoid getting blended into mango shake",
        language="ta-en",
        budget_limit_usd=5.0,
    )

    assert result.status == "COMPLETED"
    assert result.pipeline_type == "ORIGINAL_ANIMATION"
    assert result.rendered_version_number == 1
    assert result.output_mp4_path is not None
    assert Path(result.output_mp4_path).exists()
    assert Path(result.output_mp4_path).stat().st_size > 0
    assert result.qa_status == "PASSED"
    assert result.critic_overall_score > 70.0
    assert result.storyboard_count >= 3
    assert result.animation_assets_count == 2
