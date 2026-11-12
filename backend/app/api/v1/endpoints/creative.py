"""
CREATOR OS — Autonomous Creative Intelligence REST Endpoints (Stage 5)
Provides API access to Creative Director, Story Universes, Character Bibles,
Universal Video Category Detection, Storyboards, Animation, Critic, Trends, and Genome.
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.db.models import (
    CharacterBible,
    ContentConcept,
    CreativeGenome,
    CriticReview,
    Episode,
    ProductionJob,
    Project,
    Script,
    Storyboard,
    StoryUniverse,
    TrendItem,
    User,
)
from backend.app.db.session import get_db
from backend.app.modules.animation.production_engine import AnimationProductionEngine
from backend.app.modules.creative_critic.critic_engine import AutonomousCreativeCritic
from backend.app.modules.creative_director.concept_engine import ConceptEngine
from backend.app.modules.creative_director.scriptwriter import AutonomousScriptwriter
from backend.app.modules.creative_director.storyboard_planner import StoryboardPlanner
from backend.app.modules.creative_genome.genome_manager import CreativeGenomeManager, GenomeProfile
from backend.app.modules.emotion.arc_designer import EmotionalArcDesigner, EmotionType
from backend.app.modules.production_manager.autonomous_manager import (
    AutonomousProductionManager,
    ProductionPipelineResult,
)
from backend.app.modules.story_universe.manager import (
    CharacterProfile,
    ContinuityReport,
    StoryUniverseManager,
    UniverseProfile,
)
from backend.app.modules.trends.trend_service import TrendIntelligenceService, TrendTopic
from backend.app.modules.universal_video.category_detector import (
    UniversalVideoCategoryDetector,
    VideoCategory,
    VideoCategoryAnalysis,
)

router = APIRouter()


# -------------------------------------------------------------------------
# Schemas
# -------------------------------------------------------------------------
class CreateUniverseRequest(BaseModel):
    project_id: str
    name: str
    genre: str = "Comedy Animation"
    description: str
    world_rules: Optional[Dict[str, Any]] = None


class AddCharacterRequest(BaseModel):
    universe_id: str
    name: str
    archetype: str
    species_or_type: str = "HUMAN"
    appearance_description: str
    clothing_and_accessories: Optional[str] = None
    personality_traits: Optional[List[str]] = None
    voice_profile: Optional[Dict[str, Any]] = None
    movement_style: Optional[str] = None
    visual_seed: int = 42


class GenerateConceptRequest(BaseModel):
    project_id: str
    creative_direction: str
    target_category: str = "ANIMATION"
    language: str = "ta-en"
    trend_topic: Optional[str] = None


class GenerateScriptRequest(BaseModel):
    concept_id: str
    universe_id: Optional[str] = None
    language: str = "ta-en"
    scene_count: int = 3


class DetectCategoryRequest(BaseModel):
    transcript_text: str
    scene_cut_count: int = 5
    duration_seconds: float = 60.0
    has_speech: bool = True
    owner_override: Optional[VideoCategory] = None


class StartAnimationPipelineRequest(BaseModel):
    project_id: str
    creative_direction: str = "A funny misadventure between a talking mango and a wise coconut"
    language: str = "ta-en"
    budget_limit_usd: float = 5.0


# -------------------------------------------------------------------------
# Story Universes & Character Memory
# -------------------------------------------------------------------------
@router.post("/universes")
def create_story_universe(
    payload: CreateUniverseRequest,
    current_user: User = Depends(get_current_owner),
    db: Session = Depends(get_db),
):
    manager = StoryUniverseManager(db)
    prof = UniverseProfile(
        name=payload.name,
        genre=payload.genre,
        description=payload.description,
        world_rules=payload.world_rules or {},
    )
    univ = manager.create_universe(payload.project_id, prof)
    return univ


@router.get("/universes/{project_id}")
def list_story_universes(
    project_id: str,
    current_user: User = Depends(get_current_owner),
    db: Session = Depends(get_db),
):
    return db.query(StoryUniverse).filter(StoryUniverse.project_id == project_id).all()


@router.post("/characters")
def add_character(
    payload: AddCharacterRequest,
    current_user: User = Depends(get_current_owner),
    db: Session = Depends(get_db),
):
    manager = StoryUniverseManager(db)
    prof = CharacterProfile(
        name=payload.name,
        archetype=payload.archetype,
        species_or_type=payload.species_or_type,
        appearance_description=payload.appearance_description,
        clothing_and_accessories=payload.clothing_and_accessories,
        personality_traits=payload.personality_traits or [],
        voice_profile=payload.voice_profile or {},
        movement_style=payload.movement_style,
        visual_seed=payload.visual_seed,
    )
    try:
        char = manager.add_character(payload.universe_id, prof)
        return char
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/characters/{universe_id}")
def list_characters(
    universe_id: str,
    current_user: User = Depends(get_current_owner),
    db: Session = Depends(get_db),
):
    manager = StoryUniverseManager(db)
    return manager.get_characters(universe_id)


# -------------------------------------------------------------------------
# Concept & Scriptwriting Engine
# -------------------------------------------------------------------------
@router.post("/concepts/generate")
def generate_concept(
    payload: GenerateConceptRequest,
    current_user: User = Depends(get_current_owner),
    db: Session = Depends(get_db),
):
    engine = ConceptEngine(db)
    concept = engine.generate_concept_from_direction(
        project_id=payload.project_id,
        creative_direction=payload.creative_direction,
        target_category=payload.target_category,
        language=payload.language,
        trend_topic=payload.trend_topic,
    )
    return concept


@router.get("/concepts/{project_id}")
def list_concepts(
    project_id: str,
    current_user: User = Depends(get_current_owner),
    db: Session = Depends(get_db),
):
    return db.query(ContentConcept).filter(ContentConcept.project_id == project_id).all()


@router.post("/scripts/generate")
def generate_script(
    payload: GenerateScriptRequest,
    current_user: User = Depends(get_current_owner),
    db: Session = Depends(get_db),
):
    concept = db.query(ContentConcept).filter(ContentConcept.id == payload.concept_id).first()
    if not concept:
        raise HTTPException(status_code=404, detail="Concept not found")

    chars = []
    if payload.universe_id:
        chars = db.query(CharacterBible).filter(CharacterBible.universe_id == payload.universe_id).all()

    emotion_designer = EmotionalArcDesigner()
    arc = emotion_designer.design_arc(
        genre_or_category=concept.category,
        scene_count=payload.scene_count,
        duration_seconds=float(concept.estimated_duration_seconds),
    )

    writer = AutonomousScriptwriter(db)
    script = writer.write_script_from_concept(
        concept=concept,
        characters=chars,
        emotional_arc=arc,
        language=payload.language,
    )
    return script


@router.get("/scripts/{concept_id}")
def get_scripts_for_concept(
    concept_id: str,
    current_user: User = Depends(get_current_owner),
    db: Session = Depends(get_db),
):
    return db.query(Script).filter(Script.concept_id == concept_id).all()


# -------------------------------------------------------------------------
# Universal Video Category Intelligence
# -------------------------------------------------------------------------
@router.post("/category/detect", response_model=VideoCategoryAnalysis)
def detect_video_category(
    payload: DetectCategoryRequest,
    current_user: User = Depends(get_current_owner),
):
    detector = UniversalVideoCategoryDetector()
    return detector.detect_category(
        transcript_text=payload.transcript_text,
        scene_cut_count=payload.scene_cut_count,
        duration_seconds=payload.duration_seconds,
        has_speech=payload.has_speech,
        owner_override=payload.owner_override,
    )


# -------------------------------------------------------------------------
# Creative Critic & Quality Evaluation
# -------------------------------------------------------------------------
@router.post("/critic/evaluate-script/{script_id}")
def evaluate_script_quality(
    script_id: str,
    iteration_number: int = Query(default=1),
    current_user: User = Depends(get_current_owner),
    db: Session = Depends(get_db),
):
    script = db.query(Script).filter(Script.id == script_id).first()
    if not script:
        raise HTTPException(status_code=404, detail="Script not found")

    critic = AutonomousCreativeCritic(db)
    review = critic.evaluate_script(script, iteration_number=iteration_number)
    return review


# -------------------------------------------------------------------------
# Creative Genome & Brand Memory
# -------------------------------------------------------------------------
@router.get("/genome")
def get_user_creative_genome(
    current_user: User = Depends(get_current_owner),
    db: Session = Depends(get_db),
):
    mgr = CreativeGenomeManager(db)
    return mgr.get_or_create_genome(current_user.id)


@router.patch("/genome")
def update_user_creative_genome(
    updates: Dict[str, Any],
    current_user: User = Depends(get_current_owner),
    db: Session = Depends(get_db),
):
    mgr = CreativeGenomeManager(db)
    return mgr.update_genome(current_user.id, updates)


# -------------------------------------------------------------------------
# Social Trend Intelligence
# -------------------------------------------------------------------------
@router.get("/trends")
def get_trend_intelligence(
    category: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_owner),
    db: Session = Depends(get_db),
):
    svc = TrendIntelligenceService(db)
    svc.discover_opportunities()
    return svc.get_recent_trends(category=category)


# -------------------------------------------------------------------------
# Autonomous Production Pipeline (Workflow A)
# -------------------------------------------------------------------------
@router.post("/production/start-animation", response_model=Any)
def start_animation_pipeline(
    payload: StartAnimationPipelineRequest,
    require_temporal: Optional[bool] = None,
    current_user: User = Depends(get_current_owner),
    db: Session = Depends(get_db),
):
    from fastapi.responses import JSONResponse
    from backend.app.core.config import settings
    from backend.app.modules.animation.prep_service import AnimationPrepService
    from backend.app.modules.workflows.temporal_client import TemporalUnavailableError

    proj = db.query(Project).filter(Project.id == payload.project_id).first()
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")

    db_url = str(getattr(getattr(db, "bind", None), "url", "") or "")
    is_in_memory_test = ":memory:" in db_url or settings.APP_ENV == "testing"
    use_temporal = bool(require_temporal) if require_temporal is not None else (not is_in_memory_test)
    svc = AnimationPrepService(db)
    try:
        if use_temporal:
            queued = svc.start_animation_prep(
                project_id=payload.project_id,
                creative_direction=payload.creative_direction,
                language=payload.language,
                budget_limit_usd=payload.budget_limit_usd,
                trigger_workflow=True,
                require_temporal=True,
            )
            return JSONResponse(status_code=status.HTTP_202_ACCEPTED, content=queued)

        manager = AutonomousProductionManager(db)
        return manager.execute_original_animation_pipeline(
            project_id=payload.project_id,
            creative_direction=payload.creative_direction,
            language=payload.language,
            budget_limit_usd=payload.budget_limit_usd,
        )
    except TemporalUnavailableError as te:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=f"{te.error_code}: {te}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Animation production pipeline failed: {str(e)}")


@router.get("/production/jobs/{job_id}")
def get_production_job(
    job_id: str,
    current_user: User = Depends(get_current_owner),
    db: Session = Depends(get_db),
):
    job = db.query(ProductionJob).filter(ProductionJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Production job not found")
    return job
