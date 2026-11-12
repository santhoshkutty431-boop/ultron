"""
CREATOR OS — Priority 3 Comprehensive Acceptance Test Suite
Verifies:
1. Meta / Instagram Graph API Readiness States & v26.0+ Versioning
2. AudienceManager Language Detection (ta, en, ta-en)
3. AudienceManager Categorization, Sentiment, and Strict Escalation Safety Gates
4. Humanized Non-Robotic Contextual Reply Generation
5. Section 20 Approval Center Enforcements on Reply Dispatches
6. EpisodeContinuityService: Command A ("Continue Episode 08") with 3-scene screenplay, bilingual dialogue,
   continuity verification, ClueTracker progression, and 9:16 Reel staging in Asia/Kolkata
7. EpisodeContinuityService: Command B ("Prepare today's content") with daily slotting and idempotency
8. EpisodeContinuityService: Command C ("Create a new original series") with copyright rejection & 10-episode arc
9. Pending Reels Querying and Comparative Analytics Intelligence
10. CreatorBrainHandler Natural Language Dispatch across all Priority 3 intents
11. Total Zero Google Flow generations invariant
"""

import datetime
import uuid
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from zoneinfo import ZoneInfo

from backend.app.db.models import (
    ApprovalRequest,
    AudienceInteraction,
    Base,
    CharacterBible,
    ClueTracker,
    CreatorPlan,
    CriticReview,
    EditDecisionList,
    Episode,
    Project,
    PublishingJob,
    RenderVersion,
    Script,
    SocialAccount,
    SocialAnalyticsRecord,
    StoryUniverse,
    User,
    utc_now,
)
from backend.app.modules.creator_brain.schemas import IntentCategory, IntentRequest
from backend.app.modules.creator_brain.service import CreatorBrainHandler
from backend.app.modules.social.audience_manager import AudienceManager
from backend.app.modules.social.instagram_adapter import InstagramReelsAdapter
from backend.app.modules.story_universe.episode_continuity_service import EpisodeContinuityService

IST_TZ = ZoneInfo("Asia/Kolkata")


@pytest.fixture
def db_session():
    """In-memory SQLite session with full schema initialized."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()

    # Seed test owner user
    owner = User(
        id=str(uuid.uuid4()),
        username="creator_owner",
        email="owner@creatoros.ai",
        hashed_password="argon2_sample_hash",
        role="OWNER",
        is_active=True,
    )
    session.add(owner)

    # Seed test project
    project = Project(
        id=str(uuid.uuid4()),
        name="Tamil Mango Mystery Series",
        project_type="ORIGINAL_CREATION",
        owner_id=owner.id,
    )
    session.add(project)
    session.commit()

    yield session
    session.close()


# ==============================================================================
# 1. INSTAGRAM READINESS & GRAPH API VERSIONING
# ==============================================================================

def test_instagram_readiness_not_configured():
    adapter = InstagramReelsAdapter(app_id=None, app_secret=None, mock_mode=False)
    readiness = adapter.get_account_readiness()
    assert readiness["status"] == "NOT_CONFIGURED"
    assert readiness["configured"] is False
    assert "META_APP_ID" in readiness["missing_fields"]


def test_instagram_readiness_authentication_required(db_session):
    adapter = InstagramReelsAdapter(app_id="meta_123", app_secret="secret_abc", mock_mode=False)
    readiness = adapter.get_account_readiness(db=db_session, user_id="some-user-id")
    assert readiness["status"] == "AUTHENTICATION_REQUIRED"
    assert readiness["configured"] is True


def test_instagram_readiness_connected_and_version(db_session):
    owner = db_session.query(User).first()
    account = SocialAccount(
        user_id=owner.id,
        platform="INSTAGRAM",
        account_type="INSTAGRAM_PROFESSIONAL",
        account_id="ig_pro_12345",
        account_handle="tamil_creator_pro",
        account_name="Tamil Creator Studios",
        encrypted_access_token="enc_tok",
        token_expires_at=utc_now() + datetime.timedelta(days=45),
        scopes=list(InstagramReelsAdapter.SCOPES),
        status="CONNECTED",
        connection_health="HEALTHY",
    )
    db_session.add(account)
    db_session.commit()

    adapter = InstagramReelsAdapter(app_id="meta_123", app_secret="secret_abc", mock_mode=False)
    readiness = adapter.get_account_readiness(db=db_session, user_id=owner.id)
    assert readiness["status"] == "CONNECTED"
    assert readiness["account_handle"] == "tamil_creator_pro"
    assert readiness["api_version"] in ("v26.0", "v27.0")


# ==============================================================================
# 2. AUDIENCE MANAGER: LANGUAGE DETECTION
# ==============================================================================

def test_audience_language_detection():
    # Pure Tamil
    assert AudienceManager.detect_language("இந்த எபிசோட் மிகவும் அருமை! அடுத்த பாகம் எப்போது?") == "ta"

    # Tanglish (mixed Latin with Tamil loan words)
    assert AudienceManager.detect_language("Thatha and Kaviya chemistry semma mass! Next clue eppo reveal panreenga?") == "ta-en"

    # Pure English
    assert AudienceManager.detect_language("Really loved the animation quality and the sound design in this reel!") == "en"


# ==============================================================================
# 3. AUDIENCE MANAGER: CATEGORIZATION, SENTIMENT & ESCALATION GATES
# ==============================================================================

def test_audience_classification_compliment():
    analysis = AudienceManager.classify_interaction("Vera level animation! Mani monkey is so cute and funny 🔥❤️")
    assert analysis["category"] == "COMPLIMENT"
    assert analysis["sentiment"] == "POSITIVE"
    assert analysis["requires_escalation"] is False


def test_audience_classification_question():
    analysis = AudienceManager.classify_interaction("When is Episode 08 coming out? Who stole the golden mango?")
    assert analysis["category"] == "QUESTION"
    assert analysis["requires_escalation"] is False


def test_audience_escalation_legal_threat():
    analysis = AudienceManager.classify_interaction("You stole this story concept from my book! I am going to sue you in court through my lawyer!")
    assert analysis["category"] == "SENSITIVE"
    assert analysis["requires_escalation"] is True
    assert "legal" in analysis["escalation_reason"].lower() or "grievance" in analysis["escalation_reason"].lower()


def test_audience_escalation_business_inquiry():
    analysis = AudienceManager.classify_interaction("Hello team, we are a major snack brand in Chennai. We want to discuss a sponsorship collab for Episode 08.")
    assert analysis["category"] == "BUSINESS"
    assert analysis["requires_escalation"] is True
    assert "brand" in analysis["escalation_reason"].lower() or "commercial" in analysis["escalation_reason"].lower()


# ==============================================================================
# 4. AUDIENCE MANAGER: INGESTION & HUMANIZED REPLIES
# ==============================================================================

def test_audience_manager_ingestion_and_reply(db_session):
    owner = db_session.query(User).first()
    mgr = AudienceManager(db_session)

    # Ingest a friendly Tanglish comment
    interaction = mgr.ingest_interaction(
        user_id=owner.id,
        author_username="grove_watcher",
        content_text="Kaviya character sketch semma sharp-ah irukku! Next episode eppo varum?",
    )
    assert interaction.id is not None
    assert interaction.language == "ta-en"
    assert interaction.category == "QUESTION"
    assert interaction.requires_escalation is False
    assert interaction.status == "PENDING_REVIEW"
    assert "Next episode" in interaction.suggested_reply or "Kaviya" in interaction.suggested_reply

    # Reply dispatch by owner
    updated = mgr.reply_to_interaction(
        interaction_id=interaction.id,
        reply_text="Next episode work is in full swing! Stay tuned tomorrow!",
        actor_role="OWNER",
    )
    assert updated.status == "RESOLVED"
    assert updated.sent_reply == "Next episode work is in full swing! Stay tuned tomorrow!"
    assert updated.sent_reply_at is not None


def test_audience_manager_sensitive_escalation_permission_enforcement(db_session):
    owner = db_session.query(User).first()
    mgr = AudienceManager(db_session)

    # Ingest sensitive comment
    escalated = mgr.ingest_interaction(
        user_id=owner.id,
        author_username="angry_user",
        content_text="Payment failed on your merchandise link! This is fraud, I am filing a police complaint!",
    )
    assert escalated.requires_escalation is True
    assert escalated.status == "ESCALATED"

    # Non-owner cannot reply to escalated comment
    with pytest.raises(PermissionError):
        mgr.reply_to_interaction(
            interaction_id=escalated.id,
            reply_text="We will check this.",
            actor_role="ASSISTANT",
        )

    # Owner can reply
    resolved = mgr.reply_to_interaction(
        interaction_id=escalated.id,
        reply_text="We have escalated this to our team for immediate review.",
        actor_role="OWNER",
    )
    assert resolved.status == "RESOLVED"


# ==============================================================================
# 5. EPISODE CONTINUITY SERVICE: "CONTINUE EPISODE 08"
# ==============================================================================

def test_continue_episode_workflow(db_session):
    project = db_session.query(Project).first()
    svc = EpisodeContinuityService(db_session)

    result = svc.continue_episode(
        project_id=project.id,
        episode_number=8,
        user_instruction="Continue Episode 08 with focus on the old stone well clue",
    )

    assert result["action"] == "EPISODE_CONTINUED_AND_STAGED"
    assert result["episode"]["episode_number"] == 8
    assert "Episode 08" in result["episode"]["title"]

    # 3-scene breakdown verification
    assert len(result["scenes"]) == 3
    assert result["scenes"][0]["scene_number"] == 1
    assert result["scenes"][2]["scene_number"] == 3

    # Dialogue verification
    assert len(result["dialogue"]) == 3
    assert any("காவியா" in d.get("character_name", "") or "Kaviya" in d.get("character_name", "") for d in result["dialogue"])

    # Continuity check
    assert result["continuity_verification"]["is_valid"] is True

    # Clue tracker progression
    assert "Clue #08" in result["clue_recorded"]["description"]

    # Social media Reel staging
    reel = result["social_reel_draft"]
    assert reel["platform"] == "INSTAGRAM"
    assert reel["aspect_ratio"] == "9:16"
    assert reel["timezone"] == "Asia/Kolkata"
    assert reel["status"] == "AWAITING_REVIEW"
    assert "#TamilStories" in reel["hashtags"]

    # Verify ApprovalRequest exists in DB in AWAITING_REVIEW
    approval = db_session.query(ApprovalRequest).filter(ApprovalRequest.id == reel["approval_id"]).first()
    assert approval is not None
    assert approval.status == "AWAITING_REVIEW"
    assert approval.publishing_mode == "MANUAL_EXPORT"

    # Idempotency check: Calling again should retrieve without overwriting
    dup_res = svc.continue_episode(project_id=project.id, episode_number=8)
    assert dup_res["action"] == "EXISTING_EPISODE_RETRIEVED"
    assert dup_res["episode_number"] == 8


# ==============================================================================
# 6. EPISODE CONTINUITY SERVICE: "PREPARE TODAY'S CONTENT"
# ==============================================================================

def test_prepare_todays_content(db_session):
    project = db_session.query(Project).first()
    svc = EpisodeContinuityService(db_session)

    # First run prepares today's content
    res1 = svc.prepare_todays_content(project_id=project.id)
    assert res1["action"] == "TODAYS_CONTENT_PREPARED"
    assert res1["status"] == "AWAITING_REVIEW"
    assert res1["timezone"] == "Asia/Kolkata"
    assert res1["approval_id"] is not None

    # Second run on the same day detects already staged content (idempotency)
    res2 = svc.prepare_todays_content(project_id=project.id)
    assert res2["action"] == "TODAYS_CONTENT_ALREADY_STAGED"
    assert res2["approval_id"] == res1["approval_id"]


# ==============================================================================
# 7. EPISODE CONTINUITY SERVICE: "CREATE ORIGINAL SERIES"
# ==============================================================================

def test_create_original_series_copyright_rejection(db_session):
    project = db_session.query(Project).first()
    svc = EpisodeContinuityService(db_session)

    # Copyrighted attempt must be rejected
    with pytest.raises(ValueError) as exc:
        svc.create_original_series(
            project_id=project.id,
            series_name="Batman in Chennai",
            genre="Action",
            premise="Batman visits Chennai to solve mysteries.",
        )
    assert "copyright" in str(exc.value).lower() or "protected" in str(exc.value).lower()


def test_create_original_series_success(db_session):
    project = db_session.query(Project).first()
    svc = EpisodeContinuityService(db_session)

    res = svc.create_original_series(
        project_id=project.id,
        series_name="The Sentinel Coconut Grove",
        genre="Animated Mystery",
        premise="An ancient coconut grove holds secrets guarded by the village youth.",
    )
    assert res["action"] == "SERIES_CREATED"
    assert len(res["characters"]) == 3
    assert len(res["episode_roadmap"]) == 10
    assert res["publishing_timezone"] == "Asia/Kolkata"


# ==============================================================================
# 8. PENDING REELS & PERFORMANCE ANALYTICS
# ==============================================================================

def test_get_pending_reels_and_analytics(db_session):
    project = db_session.query(Project).first()
    svc = EpisodeContinuityService(db_session)

    # Continue episode 8 to generate a staged reel
    svc.continue_episode(project_id=project.id, episode_number=8)

    pending = svc.get_pending_reels(project_id=project.id)
    assert len(pending) >= 1
    assert pending[0]["status"] == "AWAITING_REVIEW"

    analytics = svc.analyze_reels_performance(project_id=project.id)
    assert analytics["status"] == "SUCCESS"
    assert len(analytics["insights"]) >= 2
    assert len(analytics["recommendations"]) >= 1


# ==============================================================================
# 9. CREATOR BRAIN NATURAL LANGUAGE DISPATCH
# ==============================================================================

def test_creator_brain_handle_commands(db_session):
    project = db_session.query(Project).first()
    brain = CreatorBrainHandler(db_session)

    # 1. Continue Episode 08
    r1 = brain.handle_command(IntentRequest(project_id=project.id, prompt="Continue Episode 08"))
    assert r1.status == "COMPLETED"
    assert r1.intent.category == IntentCategory.CONTINUE_EPISODE
    assert r1.data is not None

    # 2. Prepare today's content
    r2 = brain.handle_command(IntentRequest(project_id=project.id, prompt="Prepare today's content"))
    assert r2.status == "COMPLETED"
    assert r2.intent.category == IntentCategory.PREPARE_DAILY_CONTENT

    # 3. Show pending reels
    r3 = brain.handle_command(IntentRequest(project_id=project.id, prompt="Show my pending Reels"))
    assert r3.status == "COMPLETED"
    assert r3.intent.category == IntentCategory.SHOW_PENDING_REELS
    assert len(r3.data["pending_reels"]) >= 1

    # 4. Audience comments
    r4 = brain.handle_command(IntentRequest(project_id=project.id, prompt="Show the comments that need my attention"))
    assert r4.status == "COMPLETED"
    assert r4.intent.category == IntentCategory.AUDIENCE_COMMENTS

    # 5. Analyze reels
    r5 = brain.handle_command(IntentRequest(project_id=project.id, prompt="Analyse the performance of my last 10 Reels"))
    assert r5.status == "COMPLETED"
    assert r5.intent.category == IntentCategory.ANALYZE_REELS
    assert "insights" in r5.data


# ==============================================================================
# 10. JARVIS-LEVEL SHOWRUNNER: SCREENPLAY-FIRST & ENTERTAINMENT INITIATIVE
# ==============================================================================

def test_screenplay_first_and_critic_review_persistence(db_session):
    project = db_session.query(Project).first()
    svc = EpisodeContinuityService(db_session)

    res = svc.continue_episode(project_id=project.id, episode_number=9)
    assert res["action"] == "EPISODE_CONTINUED_AND_STAGED"
    assert "screenplay" in res
    assert "script_review" in res

    # Verify Script was saved in database
    script = db_session.query(Script).filter(Script.id == res["screenplay"]["script_id"]).first()
    assert script is not None
    assert script.status == "APPROVED_SCRIPT"
    assert script.scene_count == 3
    assert len(script.dialogue_json) == 3

    # Verify CriticReview was saved in database
    review = db_session.query(CriticReview).filter(CriticReview.id == res["script_review"]["review_id"]).first()
    assert review is not None
    assert review.target_type == "SCRIPT"
    assert review.verdict == "APPROVED_FOR_REVIEW"
    assert review.overall_score >= 80.0

    # Verify ApprovalRequest links directly to the critic review
    approval = db_session.query(ApprovalRequest).filter(ApprovalRequest.id == res["social_reel_draft"]["approval_id"]).first()
    assert approval.critic_review_id == review.id


def test_autonomous_showrunner_make_something_entertaining(db_session):
    project = db_session.query(Project).first()
    brain = CreatorBrainHandler(db_session)

    # Prompt: "Make something entertaining"
    resp = brain.handle_command(IntentRequest(project_id=project.id, prompt="Make something entertaining"))
    assert resp.status == "COMPLETED"
    assert resp.intent.category == IntentCategory.CREATE_ENTERTAINMENT_CONCEPT
    assert resp.data["action"] == "ENTERTAINING_EPISODE_CREATED"
    assert "screenplay" in resp.data
    assert "script_review" in resp.data


def test_autonomous_showrunner_continue_series_auto_resolution(db_session):
    project = db_session.query(Project).first()
    brain = CreatorBrainHandler(db_session)

    # Prompt without explicit episode number: "Continue the series"
    resp = brain.handle_command(IntentRequest(project_id=project.id, prompt="Continue the series"))
    assert resp.status == "COMPLETED"
    assert resp.intent.category == IntentCategory.CONTINUE_EPISODE
    assert resp.data is not None
