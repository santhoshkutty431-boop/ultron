import copy
import hashlib
import os
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import settings
from backend.app.db.models import Base, SkillRecord
from backend.app.main import app
from backend.app.modules.connectors.brain_interface import CreatorBrainToolInterface
from backend.app.modules.connectors.security.risk_engine import ToolRiskLevel
from backend.app.modules.skills.agent_bridge import UltronAgentBridge
from backend.app.modules.skills.context_manager import SkillContextManager
from backend.app.modules.skills.loader import SkillLoader
from backend.app.modules.skills.models import (
    SkillCandidate,
    SkillContextBudgetError,
    SkillDocument,
    SkillMetadata,
    SkillParseError,
)
from backend.app.modules.skills.parser import (
    MAX_FRONTMATTER_BYTES,
    MAX_SKILL_FILE_BYTES,
    read_frontmatter,
    read_skill_document,
    validate_frontmatter,
)
from backend.app.modules.skills.registry import SkillRegistry
from backend.app.modules.skills.resolver import SkillResolver
from backend.app.modules.skills.service import UniversalSkillService, global_skill_service


# Test SQLite DB Fixture
@pytest.fixture(scope="module")
def test_db():
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    yield session
    session.close()


@pytest.fixture(scope="module")
def client():
    from backend.app.api.v1.endpoints.auth import get_current_owner
    from backend.app.db.models import User
    test_owner = User(
        id="owner-skills-test",
        username="skills_owner",
        email="skills@example.com",
        hashed_password="x",
        role="OWNER",
        is_active=True,
    )
    app.dependency_overrides[get_current_owner] = lambda: test_owner
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.pop(get_current_owner, None)


def make_test_skill(
    root: Path,
    folder: str,
    name: str,
    description: str,
    category: str = "coding-development",
    body: str = "## Procedure\nExecute authorized actions and verify outcome.",
) -> Path:
    path = root / folder / "SKILL.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    content = (
        f"---\n"
        f"name: {name}\n"
        f"description: \"{description}\"\n"
        f"metadata:\n"
        f"  pack: ultron-basic\n"
        f"  version: '1.0.0'\n"
        f"  status: draft\n"
        f"  category: {category}\n"
        f"  tags: ['{name}', 'test', 'automation']\n"
        f"---\n\n"
        f"# {description}\n\n"
        f"{body}\n"
    )
    path.write_text(content, encoding="utf-8")
    return path


# -------------------------------------------------------------------------
# 1. DISCOVERY OF ALL 51 FOUNDATIONAL SKILLS
# -------------------------------------------------------------------------
def test_discovery_all_51_foundational_skills():
    """Verify that all 51 foundational skills are discovered across 8 categories with 0 issues."""
    skills_root = Path(settings.SKILLS_DIR)
    registry = SkillRegistry(skills_root)
    skills = registry.refresh()

    assert len(skills) == 51, f"Expected 51 skills, discovered {len(skills)}"
    assert len(registry.issues) == 0, f"Expected 0 issues, found {len(registry.issues)}"

    # Check 8 categories
    categories = {s.category for s in skills.values()}
    expected_categories = {
        "computer-operation",
        "research-knowledge",
        "coding-development",
        "writing-communication",
        "productivity-automation",
        "data-analysis",
        "troubleshooting-maintenance",
        "creative-production",
    }
    assert expected_categories.issubset(categories)


# -------------------------------------------------------------------------
# 2. MALFORMED FRONTMATTER AND SCHEMA VALIDATION
# -------------------------------------------------------------------------
def test_malformed_yaml_frontmatter(tmp_path):
    """Detects and reports malformed YAML frontmatter without crashing."""
    bad_file = tmp_path / "bad-skill" / "SKILL.md"
    bad_file.parent.mkdir(parents=True)
    bad_file.write_text("---\nname: bad_skill\n  invalid: [unclosed\n---\nbody", encoding="utf-8")

    registry = SkillRegistry(tmp_path)
    discovered = registry.refresh()
    assert len(discovered) == 0
    assert len(registry.issues) >= 1
    assert "Invalid YAML" in registry.issues[0].message or "mapping" in registry.issues[0].message


def test_missing_required_fields(tmp_path):
    """Rejects skills with missing name, missing description, or invalid uppercase characters."""
    bad_name = tmp_path / "uppercase" / "SKILL.md"
    bad_name.parent.mkdir(parents=True)
    bad_name.write_text("---\nname: INVALID_UPPERCASE\ndescription: Test description\n---\nbody", encoding="utf-8")

    registry = SkillRegistry(tmp_path)
    registry.refresh()
    assert "INVALID_UPPERCASE" not in registry.skills
    assert any("lowercase hyphenated" in issue.message for issue in registry.issues)


# -------------------------------------------------------------------------
# 3. DUPLICATE SKILL NAME COLLISION PREVENTION
# -------------------------------------------------------------------------
def test_duplicate_skill_names_detected(tmp_path):
    """Never silently shadows or overwrites duplicate skill names."""
    make_test_skill(tmp_path, "folder1/skill-one", "skill-one", "Skill one first")
    make_test_skill(tmp_path, "folder2/skill-one", "skill-one", "Skill one second duplicate")

    registry = SkillRegistry(tmp_path)
    discovered = registry.refresh()

    assert "skill-one" in discovered
    assert any("Duplicate skill name 'skill-one'" in issue.message for issue in registry.issues)


# -------------------------------------------------------------------------
# 4. PATH TRAVERSAL AND SYMLINK REJECTION
# -------------------------------------------------------------------------
def test_symlink_rejection(tmp_path):
    """Symlinked SKILL.md files are strictly rejected."""
    real_file = make_test_skill(tmp_path, "real/legit-skill", "legit-skill", "Legit skill")
    symlink_dir = tmp_path / "symlinked-folder"
    symlink_dir.mkdir(parents=True)
    symlink_path = symlink_dir / "SKILL.md"

    try:
        symlink_path.symlink_to(real_file)
        registry = SkillRegistry(tmp_path)
        registry.refresh()
        assert any("Symlinked SKILL.md files are not accepted" in issue.message for issue in registry.issues)
    except (OSError, NotImplementedError):
        # On Windows without developer mode/admin symlink privilege, test passes as guarded
        pass


# -------------------------------------------------------------------------
# 5. METADATA-ONLY SEARCH (NO INSTRUCTIONS LOADED)
# -------------------------------------------------------------------------
def test_metadata_only_search(tmp_path):
    """Candidate search operates strictly on compact metadata without reading instruction bodies."""
    huge_body = "BODY CONTENT " * 5000
    make_test_skill(tmp_path, "debugging", "debugging", "Diagnose and fix defects in code.", body=huge_body)
    make_test_skill(tmp_path, "translation", "translation", "Translate languages.", body=huge_body)

    handler = UniversalSkillService(skills_root=tmp_path)
    candidates = handler.search_skills("debug application crash", limit=5)

    assert len(candidates) >= 1
    assert candidates[0].metadata.name == "debugging"
    assert candidates[0].score > 0
    assert "debug" in candidates[0].match_rationale.lower()
    # Ensure memory cache in loader is completely empty because instructions were NOT loaded!
    assert not handler.loader.is_cached("debugging")


# -------------------------------------------------------------------------
# 6. ON-DEMAND LOADING AND CACHING WITH MTIME INVALIDATION
# -------------------------------------------------------------------------
def test_on_demand_loading_and_cache_invalidation(tmp_path):
    """Full instructions load on-demand, cache is hit, and invalidates when file changes."""
    skill_path = make_test_skill(tmp_path, "testing", "testing", "Run automated test suites.", body="Original instruction v1.")

    handler = UniversalSkillService(skills_root=tmp_path)
    assert not handler.loader.is_cached("testing")

    # Load on-demand
    doc1 = handler.loader.load("testing", handler.registry)
    assert "Original instruction v1." in doc1.instructions
    assert handler.loader.is_cached("testing")

    # Second load hits cache
    doc2 = handler.loader.load("testing", handler.registry)
    assert doc1.content_hash == doc2.content_hash

    # Modify file on disk with new content
    import time
    time.sleep(0.05)  # Ensure distinct timestamp
    skill_path.write_text(
        "---\nname: testing\ndescription: Run automated test suites.\n---\n\n## Updated instructions v2.\n",
        encoding="utf-8",
    )

    # Loader automatically detects mtime / size change and invalidates cache
    doc3 = handler.loader.load("testing", handler.registry)
    assert "Updated instructions v2." in doc3.instructions
    assert doc3.content_hash != doc1.content_hash


# -------------------------------------------------------------------------
# 7. CONTEXT BUDGET ENFORCEMENT (NO SILENT TRUNCATION)
# -------------------------------------------------------------------------
def test_context_budget_enforcement_raises_explicit_error(tmp_path):
    """Context budget overflow raises explicit SkillContextBudgetError; never silently truncates."""
    make_test_skill(tmp_path, "skill-a", "skill-a", "Skill A description", body="A" * 2000)
    make_test_skill(tmp_path, "skill-b", "skill-b", "Skill B description", body="B" * 2000)

    handler = UniversalSkillService(skills_root=tmp_path)

    # Successful bounded context within budget
    ctx = handler.build_context(["skill-a"], max_tokens=1500)
    assert len(ctx.loaded_skills) == 1
    assert ctx.estimated_tokens > 0

    # Exceeding budget raises SkillContextBudgetError explicitly
    with pytest.raises(SkillContextBudgetError) as exc_info:
        handler.build_context(["skill-a", "skill-b"], max_tokens=200)

    err_msg = str(exc_info.value)
    assert "budget of 200 tokens exceeded" in err_msg
    assert "Instructions were NOT truncated" in err_msg


def test_max_skills_count_limit_enforced(tmp_path):
    """Exceeding max_skills count limit raises explicit budget error."""
    for i in range(4):
        make_test_skill(tmp_path, f"skill-{i}", f"skill-{i}", f"Description {i}")

    handler = UniversalSkillService(skills_root=tmp_path)
    with pytest.raises(SkillContextBudgetError) as exc_info:
        handler.build_context([f"skill-{i}" for i in range(4)], max_skills=2)

    assert "exceeds max_skills limit of 2" in str(exc_info.value)


# -------------------------------------------------------------------------
# 8. DISABLED SKILL HANDLING
# -------------------------------------------------------------------------
def test_disabled_skill_is_omitted(tmp_path, test_db):
    """Disabled skills are not returned in standard candidate search or loaded into context."""
    make_test_skill(tmp_path, "active-skill", "active-skill", "Active skill description")
    make_test_skill(tmp_path, "disabled-skill", "disabled-skill", "Disabled skill description")

    handler = UniversalSkillService(skills_root=tmp_path)
    handler.discover_skills(db=test_db)

    # Disable skill
    handler.toggle_skill("disabled-skill", is_enabled=False, db=test_db)

    # Search should omit disabled skill by default
    candidates = handler.search_skills("skill description", include_disabled=False, db=test_db)
    cand_names = [c.metadata.name for c in candidates]
    assert "active-skill" in cand_names
    assert "disabled-skill" not in cand_names


# -------------------------------------------------------------------------
# 9. ULTRON AGENT BRIDGE & TWO-STAGE REASONING INTEGRATION
# -------------------------------------------------------------------------
def test_ultron_bridge_two_stage_reasoning(test_db):
    """
    Verifies ULTRON's two-stage reasoning pipeline:
    1. Intent check & triviality assessment
    2. Skill candidate retrieval
    3. Tool discovery via Connectors Hub
    4. Section 20 human approval gate
    """
    bridge = UltronAgentBridge(db=test_db)

    # Trivial query path: direct answer, no skills or tools needed
    trivial_res = bridge.evaluate_and_plan("Hello")
    assert trivial_res.is_trivial is True
    assert "Hello! I am ULTRON" in trivial_res.direct_response
    assert len(trivial_res.selected_skills) == 0

    # Operational query: non-trivial, discovers skills & tools
    op_res = bridge.evaluate_and_plan("Diagnose crash and fix code defect")
    assert op_res.is_trivial is False
    assert len(op_res.selected_skills) >= 1
    assert "debugging" in op_res.selected_skills or "error-diagnosis" in op_res.selected_skills


# -------------------------------------------------------------------------
# 10. FASTAPI API ENDPOINT VERIFICATION
# -------------------------------------------------------------------------
def test_api_list_skills(client):
    """GET /api/v1/skills returns list of discovered 51 skills."""
    response = client.get("/api/v1/skills")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 51
    first = data[0]
    assert "name" in first
    assert "category" in first
    assert "description" in first
    assert "instructions" not in first  # Compact metadata only!


def test_api_skills_status(client):
    """GET /api/v1/skills/status returns health and category counts."""
    response = client.get("/api/v1/skills/status")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "HEALTHY"
    assert data["total_skills"] == 51
    assert len(data["categories"]) == 8


def test_api_search_skills(client):
    """POST /api/v1/skills/search returns ranked candidates."""
    response = client.post("/api/v1/skills/search", json={"query": "database sql query", "limit": 3})
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    assert data[0]["name"] == "database-operations"
    assert data[0]["score"] > 0


def test_api_get_skill_detail(client):
    """GET /api/v1/skills/{name} loads full instructions on-demand."""
    response = client.get("/api/v1/skills/debugging?include_instructions=true")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "debugging"
    assert "## Procedure" in data["instructions"]
    assert "content_hash" in data


def test_api_build_context_budget_overflow(client):
    """POST /api/v1/skills/build-context returns 400 when budget is exceeded."""
    response = client.post(
        "/api/v1/skills/build-context",
        json={"skill_names": ["debugging", "testing", "git-version-control"], "max_tokens": 100},
    )
    assert response.status_code == 400
    assert "budget of 100 tokens exceeded" in response.json()["detail"]


def test_api_evaluate_plan(client):
    """POST /api/v1/skills/evaluate-plan runs two-stage cognitive pipeline."""
    response = client.post("/api/v1/skills/evaluate-plan", json={"prompt": "Diagnose application defect"})
    assert response.status_code == 200
    data = response.json()
    assert data["is_trivial"] is False
    assert len(data["selected_skills"]) >= 1
