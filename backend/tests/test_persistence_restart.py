import os
import tempfile
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.app.core.security import hash_password
from backend.app.db.models import Base, CreatorMemory, CreatorPlan, Project, ProjectSettings, User


def test_complete_application_restart_persistence():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp_file:
        tmp_db_path = tmp_file.name

    try:
        db_url = f"sqlite:///{tmp_db_path}"

        # 1. First Lifecycle Session
        engine_1 = create_engine(db_url, connect_args={"check_same_thread": False})
        Base.metadata.create_all(bind=engine_1)
        Session_1 = sessionmaker(bind=engine_1)
        session_1 = Session_1()

        # Create User
        user = User(username="persistent_creator", hashed_password=hash_password("pass123"), role="OWNER")
        session_1.add(user)
        session_1.flush()

        # Create Project & Settings
        proj = Project(
            owner_id=user.id,
            name="Tamil Standup Series",
            project_type="ORIGINAL_CREATION",
            language="ta-en",
            status="DRAFT"
        )
        session_1.add(proj)
        session_1.flush()

        settings = ProjectSettings(
            project_id=proj.id,
            target_duration_seconds=60,
            target_aspect_ratio="9:16",
            burned_captions=True
        )
        session_1.add(settings)

        # Create Creator Memory
        mem = CreatorMemory(
            category="BRAND_VOICE",
            key="comedy_tone",
            content="Fast-paced witty Tamil-English humor with tech puns",
            confidence=0.98,
            is_owner_approved=True
        )
        session_1.add(mem)

        # Create Creator Plan
        plan = CreatorPlan(
            id="plan-restart-test-01",
            project_id=proj.id,
            intent_type="CREATE_ORIGINAL_VIDEO",
            original_prompt="Oru 60s witty Tamil tech comedy create pannu",
            language="ta-en",
            status="PENDING",
            steps=[{"id": "step-1", "name": "Scripting", "tool": "generate_script"}],
            estimated_cost=0.02
        )
        session_1.add(plan)
        session_1.commit()

        saved_user_id = user.id
        saved_proj_id = proj.id
        saved_plan_id = plan.id
        saved_mem_id = mem.id

        # Explicitly close and dispose all connections (Process Shutdown)
        session_1.close()
        engine_1.dispose()

        # 2. Second Lifecycle Session (Process Rebirth / Restart)
        engine_2 = create_engine(db_url, connect_args={"check_same_thread": False})
        Session_2 = sessionmaker(bind=engine_2)
        session_2 = Session_2()

        # Verify User survived
        reloaded_user = session_2.query(User).filter(User.id == saved_user_id).first()
        assert reloaded_user is not None
        assert reloaded_user.username == "persistent_creator"

        # Verify Project and Settings survived
        reloaded_proj = session_2.query(Project).filter(Project.id == saved_proj_id).first()
        assert reloaded_proj is not None
        assert reloaded_proj.name == "Tamil Standup Series"
        assert reloaded_proj.settings is not None
        assert reloaded_proj.settings.target_duration_seconds == 60
        assert reloaded_proj.settings.target_aspect_ratio == "9:16"

        # Verify Creator Memory survived
        reloaded_mem = session_2.query(CreatorMemory).filter(CreatorMemory.id == saved_mem_id).first()
        assert reloaded_mem is not None
        assert reloaded_mem.key == "comedy_tone"
        assert "tech puns" in reloaded_mem.content

        # Verify Creator Plan survived
        reloaded_plan = session_2.query(CreatorPlan).filter(CreatorPlan.id == saved_plan_id).first()
        assert reloaded_plan is not None
        assert reloaded_plan.intent_type == "CREATE_ORIGINAL_VIDEO"
        assert len(reloaded_plan.steps) == 1

        session_2.close()
        engine_2.dispose()

    finally:
        if os.path.exists(tmp_db_path):
            os.remove(tmp_db_path)
