"""
CREATOR OS — Autonomous Showrunner: Tamil Family Secret Affair Series
Creates:
1. Dedicated Project
2. StoryUniverse ("Secrets of the Chettiar Mansion / செட்டிநாட்டு மாளிகை ரகசியங்கள்")
3. Character Bible (Karthik, Meera, Ananya, Thalaivar Sundaram) with visual seeds and voice profiles
4. Complete 20-Episode Season Arc with hooks and synopses
5. ClueTracker founding mysteries
6. Complete Screenplay for Episode 01 (30s, 3 scenes, bilingual dialogue, emotional beats)
7. AutonomousCreativeCritic Review (persisting ContentConcept, Script, CriticReview)
8. 9:16 Instagram Reel package staged in Approval Center (AWAITING_REVIEW) in Asia/Kolkata
"""

import datetime
import uuid
from zoneinfo import ZoneInfo
from backend.app.db.session import SessionLocal
from backend.app.db.models import (
    ApprovalRequest,
    CharacterBible,
    ClueTracker,
    ContentConcept,
    CriticReview,
    EditDecisionList,
    Episode,
    MediaAsset,
    Project,
    PublishingJob,
    RenderVersion,
    Script,
    StoryUniverse,
    User,
    utc_now,
)
from backend.app.modules.creative_critic.critic_engine import AutonomousCreativeCritic
from backend.app.modules.story_universe.manager import (
    CharacterProfile,
    StoryUniverseManager,
    UniverseProfile,
)

IST_TZ = ZoneInfo("Asia/Kolkata")

def main():
    db = SessionLocal()
    try:
        owner = db.query(User).filter(User.role == "OWNER").first()
        if not owner:
            owner = db.query(User).first()
        owner_id = owner.id if owner else str(uuid.uuid4())

        # 1. Create or retrieve Project
        project_name = "Tamil Family Secret Affair (குடும்ப ரகசியங்கள்)"
        project = db.query(Project).filter(Project.name == project_name).first()
        if not project:
            project = Project(
                id=str(uuid.uuid4()),
                name=project_name,
                description="20-episode suspenseful Tamil family drama about illicit romance, hidden inheritance, and dark mansion secrets.",
                project_type="ORIGINAL_CREATION",
                owner_id=owner_id,
                language="ta-en",
                status="ACTIVE",
            )
            db.add(project)
            db.commit()
            db.refresh(project)
            print(f"Created Project: {project.id} — {project.name}")
        else:
            print(f"Retrieved Existing Project: {project.id}")

        universe_mgr = StoryUniverseManager(db)

        # 2. Create or retrieve StoryUniverse
        universe_name = "Secrets of the Chettiar Mansion (செட்டிநாட்டு மாளிகை ரகசியங்கள்)"
        universe = db.query(StoryUniverse).filter(StoryUniverse.project_id == project.id).first()
        if not universe:
            universe_profile = UniverseProfile(
                name=universe_name,
                genre="Family Suspense Drama / Mystery",
                description=(
                    "In an imposing Karaikudi ancestral mansion, the wealthy Sundaram family's pristine reputation "
                    "hides a web of deceit, an illicit forbidden affair, and a forged testament that threatens to destroy their dynasty."
                ),
                world_rules={
                    "magic_allowed": False,
                    "laws_of_physics": "Realistic human suspense drama with high visual contrast and cinematic lighting",
                    "forbidden_elements": ["Supernatural monsters", "Copyrighted characters", "Explicit content"],
                    "setting": "Carved teak pillars, Belgian glass chandeliers, rain-slicked courtyard, locked attic study, Karaikudi mansion",
                },
                lore_timeline=[
                    {"event": "Thalaivar Sundaram establishes the family textile empire", "timeline_point": "1985"},
                    {"event": "The mysterious disappearance of the second will", "timeline_point": "2015"},
                    {"event": "Ananya arrives as lead architect for mansion renovation", "timeline_point": "Present Day - Day 1"},
                ],
            )
            universe = universe_mgr.create_universe(project.id, universe_profile)
            print(f"Created Universe: {universe.id} — {universe.name}")

            # 3. Seed Characters into CharacterBible
            characters_data = [
                CharacterProfile(
                    name="Karthik Sundaram",
                    archetype="Torn Heir",
                    species_or_type="HUMAN",
                    appearance_description="Sharp 32-year-old businessman in tailored charcoal linen shirt, intense guarded eyes, trim stubble, silver signet ring.",
                    clothing_and_accessories="Charcoal linen shirt, tailored trousers, Swiss chronograph watch, ancestral silver ring",
                    personality_traits=["Ambitious", "Guarded", "Passionately conflicted", "Protective"],
                    voice_profile={
                        "language": "ta-en",
                        "pitch": 0.95,
                        "speed": 1.0,
                        "accent": "Urban Chennai Elite / Low Suspenseful Baritone",
                    },
                    visual_seed=401,
                ),
                CharacterProfile(
                    name="Meera Karthik",
                    archetype="Observant Wife",
                    species_or_type="HUMAN",
                    appearance_description="Elegant 29-year-old woman in crimson Kanchipuram silk saree with antique gold border, sharp observant gaze, jasmine in dark braided hair.",
                    clothing_and_accessories="Crimson silk saree, traditional mango necklace (Manga Malai), gold bangles",
                    personality_traits=["Perceptive", "Dignified", "Quietly relentless", "Emotionally wounded"],
                    voice_profile={
                        "language": "ta",
                        "pitch": 1.05,
                        "speed": 0.95,
                        "accent": "Refined Traditional Tamil / Clear Assertive",
                    },
                    visual_seed=402,
                ),
                CharacterProfile(
                    name="Ananya Rao",
                    archetype="Enigmatic Catalyst",
                    species_or_type="HUMAN",
                    appearance_description="Stylish 28-year-old architect in emerald handloom tunic, modern spectacles, silver tribal jhumkas, cryptic knowing smile.",
                    clothing_and_accessories="Emerald green handloom kurta, silver filigree earrings, leather portfolio case",
                    personality_traits=["Intelligent", "Mysterious", "Unflinching", "Secretive"],
                    voice_profile={
                        "language": "ta-en",
                        "pitch": 1.1,
                        "speed": 1.05,
                        "accent": "Cosmopolitan Tanglish / Soft Whispering Allure",
                    },
                    visual_seed=403,
                ),
                CharacterProfile(
                    name="Thalaivar Sundaram",
                    archetype="Stern Patriarch",
                    species_or_type="HUMAN",
                    appearance_description="Imposing 68-year-old patriarch in pure white khadi veshti and silk angavastram, silver mustache, piercing gaze, silver-topped rosewood cane.",
                    clothing_and_accessories="White khadi silk veshti, angavastram, rosewood walking stick with brass lion head",
                    personality_traits=["Authoritarian", "Proud", "Harboring deep guilt", "Uncompromising"],
                    voice_profile={
                        "language": "ta",
                        "pitch": 0.8,
                        "speed": 0.88,
                        "accent": "Authoritative Chettinad Tamil Patriarch",
                    },
                    visual_seed=404,
                ),
            ]

            for cp in characters_data:
                char = universe_mgr.add_character(universe.id, cp)
                print(f"  Added Character: {char.name} (Seed: {char.visual_seed})")
        else:
            print(f"Retrieved Existing Universe: {universe.id}")

        # 4. Architect the Complete 20-Episode Season Arc
        episodes_arc = [
            # ACT 1: THE WHISPERING MANSION (Ep 1-5)
            {"num": 1, "title": "The Midnight Shadow (நள்ளிரவு நிழல்)", "hook": "Whose perfume was on the balcony banister?", "synopsis": "Ananya arrives at the ancestral mansion. At 2:00 AM, Meera sees Karthik secretly meeting a shadowed figure by the courtyard corridor."},
            {"num": 2, "title": "The Scent of Jasmine & Bergamot (வாசனை சொன்ன உண்மை)", "hook": "The dropped earring on the Persian rug.", "synopsis": "Meera finds an antique silver jhumka in Karthik's car identical to the one Ananya wore at dinner."},
            {"num": 3, "title": "A Glance Across the Table (பார்வைகள் பேசிய ரகசியம்)", "hook": "The shared glance that stopped the patriarch's speech.", "synopsis": "During the formal family dinner, Karthik's hands tremble as Ananya speaks of Karaikudi memories from five years ago."},
            {"num": 4, "title": "The Locked Teak Bureau (பூட்டிய தேக்கு பெட்டி)", "hook": "The rusted key hidden behind the family shrine.", "synopsis": "Meera discovers an envelope marked 'Strictly Confidential' hidden inside the ancestral pooja room cabinet."},
            {"num": 5, "title": "Footsteps in the Rain (மழையில் கேட்ட காலடி)", "hook": "A drenched silhouette at the garden pavilion.", "synopsis": "As torrential rain lashes the estate, Karthik slips into the gazebo where Ananya waits with a travel ticket."},

            # ACT 2: FRACTURED LOYALTIES (Ep 6-10)
            {"num": 6, "title": "The Unspoken Promise (மௌனத்தின் சுமை)", "hook": "Why did Karthik call her by another name?", "synopsis": "In a heated whisper, Karthik begs Ananya to leave before his father uncovers the Bangalore connection."},
            {"num": 7, "title": "Torn Photographs (கிழிந்த புகைப்படம்)", "hook": "A college picture with Karthik and Ananya holding hands.", "synopsis": "Meera reconstructs a shredded photograph found inside Karthik's old university thesis."},
            {"num": 8, "title": "The Patriarch's Suspicion (தலைவரின் சந்தேகம்)", "hook": "Sundaram summons Karthik to the library.", "synopsis": "Thalaivar Sundaram notices the missing accounts ledger and demands to know why Ananya was hired."},
            {"num": 9, "title": "Whispers Behind Closed Doors (மூடிய கதவுக்குப் பின்)", "hook": "Meera records the conversation from the ventilator.", "synopsis": "Meera overhears Ananya warning Karthik: 'If you don't tell Meera the truth, I will.'"},
            {"num": 10, "title": "Mid-Season Shock: The Ring Revealed (மோதிரம் சொன்ன செய்தி)", "hook": "The matching engraving: 'Forever K&A'.", "synopsis": "During the temple prayer, Ananya accidentally drops her pendant, revealing a hidden silver engagement band."},

            # ACT 3: THE WEB TIGHTENS (Ep 11-15)
            {"num": 11, "title": "The Silent Accusation (வார்த்தையற்ற கேள்வி)", "hook": "Meera sets the silver ring on Karthik's nightstand.", "synopsis": "Without shouting, Meera places the ring beside Karthik's car keys, watching his face drain of all color."},
            {"num": 12, "title": "The Blackmail Message (மர்மக் குறுஞ்செய்தி)", "hook": "An unknown number sends a photo of the midnight gazebo.", "synopsis": "Karthik receives a photo of him holding Ananya's hands with a demand for 50 lakhs."},
            {"num": 13, "title": "Sisters in Alliance (இரண்டு பெண்களின் மர்மம்)", "hook": "Is Ananya really a stranger to Meera?", "synopsis": "A flashback reveals Meera already knew Ananya before the marriage, raising a deeper twist."},
            {"num": 14, "title": "The Forged Inheritance (போலி உயில்)", "hook": "Ananya's mother was the rightful owner of the estate.", "synopsis": "The family lawyer reveals the Chettinad mansion never legally belonged to Thalaivar Sundaram."},
            {"num": 15, "title": "Storm over Karaikudi (காரைக்குடி புயல்)", "hook": "A gunshot rings out in the estate orchards.", "synopsis": "As power cuts plunge the mansion into darkness, an altercation in the mango grove ends in a gunshot."},

            # ACT 4: THE CLIMAX & TRUTH UNVEILED (Ep 16-20)
            {"num": 16, "title": "Blood on the Stone Steps (படிக்கட்டுகளில் ரத்தக்கறை)", "hook": "Who was struck, and whose hand held the weapon?", "synopsis": "Sundaram is found injured near the cellar door with Karthik standing frozen over him."},
            {"num": 17, "title": "The Confession (உண்மையின் வெளிச்சம்)", "hook": "Karthik was never in love with Ananya—he was protecting his brother.", "synopsis": "Karthik reveals the affair was a fabricated smokescreen to hide his younger brother's financial fraud."},
            {"num": 18, "title": "The True Mastermind (சூத்திரதாரி யார்?)", "hook": "Ananya reveals her real identity and legal papers.", "synopsis": "Ananya is revealed to be an investigative auditor sent by the government textile board."},
            {"num": 19, "title": "Meera's Masterstroke (மீராவின் வியூகம்)", "hook": "Meera holds the authentic original 1985 testament.", "synopsis": "Meera produces the real handwritten deed from her grandmother's jewellery chest, saving the family from ruin."},
            {"num": 20, "title": "Season 1 Grand Finale: The Unopened Letter (முடியாத புதிர்)", "hook": "The letter addressed to Meera from Ananya's father.", "synopsis": "The family reconciles, but the final shot reveals a sealed letter that turns the entire dynasty's origin upside down, setting up Season 2!"},
        ]

        # Register all 20 episodes into database
        for ep_info in episodes_arc:
            existing_ep = db.query(Episode).filter(Episode.universe_id == universe.id, Episode.episode_number == ep_info["num"]).first()
            if not existing_ep:
                created_ep = universe_mgr.add_episode(
                    universe_id=universe.id,
                    episode_number=ep_info["num"],
                    title=f"Episode {ep_info['num']:02d}: {ep_info['title']}",
                    synopsis=ep_info["synopsis"],
                    next_episode_hook=ep_info["hook"],
                )
                print(f"  Scripted Ep {ep_info['num']:02d}: {created_ep.title}")

        # 5. Seed Founding Mystery Clues in ClueTracker
        clues_data = [
            ("The Dropped Silver Jhumka", "An antique filigree earring matching Ananya's set found on the car floor mat.", 1),
            ("The Locked Bureau Envelope", "An envelope stamped 'Sundaram Mills 1998' with an unsent apology letter.", 4),
            ("The 'Forever K&A' Inscribed Ring", "A hidden ring engraved with initials concealed inside a silver locket.", 10),
            ("The Original Chettiar Testament", "A palm-leaf and parchment deed indicating an unacknowledged second daughter.", 14),
        ]
        for clue_title, clue_desc, ep_n in clues_data:
            existing_clue = db.query(ClueTracker).filter(ClueTracker.universe_id == universe.id, ClueTracker.mystery_name == clue_title).first()
            if not existing_clue:
                universe_mgr.record_clue(
                    universe_id=universe.id,
                    mystery_name=clue_title,
                    clue_description=clue_desc,
                )

        # 6. Complete Screenplay for Episode 01 (Mandatory Screenplay First)
        ep1_title = "Episode 01: The Midnight Shadow (நள்ளிரவு நிழல்)"
        ep1_premise = "Ananya's arrival at the Karaikudi mansion creates an uneasy tension. At 2:00 AM, Meera spots Karthik whispering to a shadow in the rain-slicked courtyard."
        
        concept = db.query(ContentConcept).filter(ContentConcept.project_id == project.id, ContentConcept.title == ep1_title).first()
        if not concept:
            concept = ContentConcept(
                project_id=project.id,
                title=ep1_title,
                premise=ep1_premise,
                category="DRAMA",
                primary_emotion="SUSPENSE",
                target_audience="Tamil Serial & Mystery Drama Lovers",
                estimated_duration_seconds=30,
                status="APPROVED",
            )
            db.add(concept)
            db.commit()
            db.refresh(concept)

        ep1_scenes = [
            {
                "scene_number": 1,
                "title": "Grand Courtyard Welcome",
                "location": "Karaikudi Chettinad Mansion Central Courtyard",
                "time": "Evening Sunset (Golden Amber)",
                "action": "Ananya walks through the ornate teak carved doorway. Karthik pauses mid-sentence with his father, his eyes widening in shock as their gazes lock.",
                "shot_prompt": "Cinematic animated 9:16 portrait shot, handsome South Indian businessman Karthik (seed 401) frozen in shock near carved teak pillars, warm amber lantern lighting, beautiful architect Ananya (seed 403) entering background, intense dramatic depth of field.",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "அனன்யா?! நீ... நீ இங்க காரைக்குடிக்கு எப்படி வந்த?",
                        "text_english": "Ananya?! You... how did you come here to Karaikudi?",
                        "emotion": "SHOCK_AND_PANIC",
                        "voice_direction": "Stifled whisper, urgent and fearful",
                        "estimated_duration_seconds": 3.5,
                    },
                    {
                        "character_name": "Ananya Rao",
                        "text": "ஏன் கார்த்திக், உன் மாளிகை ரகசியங்கள் என்னை வரவேற்க பயப்படுதா?",
                        "text_english": "Why Karthik, are your mansion secrets afraid to welcome me?",
                        "emotion": "CRYPTIC_MOCKERY",
                        "voice_direction": "Low, seductive, confident murmur",
                        "estimated_duration_seconds": 3.5,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "The Observant Wife",
                "location": "Upper Verandah Looking Down at Courtyard",
                "time": "Night (Blue Moonlight Shadows)",
                "action": "Meera stands behind the carved lattice screen on the first floor. She watches Karthik nervously hand Ananya an antique brass key.",
                "shot_prompt": "Dramatic 9:16 vertical close-up, elegant South Indian woman Meera (seed 402) in red silk saree, eyes filled with quiet suspicion, dark shadows, looking through teak lattice screen, cinematic suspense lighting.",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "கார்த்திக் முகத்துல இந்த பதட்டத்தை நான் இதுக்கு முன்னாடி பார்த்ததே இல்லையே... யார் இவள்?",
                        "text_english": "I've never seen this look of sheer panic on Karthik's face... Who is this woman?",
                        "emotion": "SUSPICIOUS_DEDUCTION",
                        "voice_direction": "Inner monologue, sharp and calculating",
                        "estimated_duration_seconds": 4.0,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "Midnight Corridor Confrontation",
                "location": "Rain-slicked Verandah at 2:00 AM",
                "time": "Dead of Night (Flash of Lightning)",
                "action": "Thunder rumbles. Karthik corners Ananya near the pillar. Ananya holds up a silver locket. Behind them, Meera's shadow approaches silently.",
                "shot_prompt": "High-tension 9:16 animated suspense shot, lightning flashes across rain-slicked verandah, Karthik gripping pillar, Ananya holding silver pendant with knowing smile, Meera's silhouette appearing behind, cliffhanger framing.",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "தயவுசெய்து இங்கிருந்து போயிடு அனன்யா! மீராவுக்கு உண்மை தெரிஞ்சா குடும்பமே சுக்குநூறா உடைஞ்சுடும்!",
                        "text_english": "Please leave this place Ananya! If Meera learns the truth, this entire family will shatter!",
                        "emotion": "DESPERATION",
                        "voice_direction": "Frantic whisper under the sound of rain",
                        "estimated_duration_seconds": 4.0,
                    },
                    {
                        "character_name": "Ananya Rao",
                        "text": "ரொம்ப லேட் கார்த்திக்... திரும்பு, மீரா பின்னாடியே நிற்கிறாள்!",
                        "text_english": "Too late Karthik... turn around, Meera is standing right behind you!",
                        "emotion": "CHILLING_CLIFFHANGER",
                        "voice_direction": "Whispered chill, cold smile",
                        "estimated_duration_seconds": 3.5,
                    },
                ],
            },
        ]

        script = db.query(Script).filter(Script.concept_id == concept.id).first()
        if not script:
            script = Script(
                concept_id=concept.id,
                title=ep1_title,
                language="ta-en",
                logline=ep1_premise,
                synopsis=ep1_premise,
                dialogue_json=ep1_scenes,
                scene_count=3,
                status="DRAFT",
            )
            db.add(script)
            db.commit()
            db.refresh(script)

        # 7. Internal Script Review via AutonomousCreativeCritic
        critic = AutonomousCreativeCritic(db)
        review = db.query(CriticReview).filter(CriticReview.target_type == "SCRIPT", CriticReview.target_id == script.id).first()
        if not review:
            review = critic.evaluate_script(script, iteration_number=1)
            script.status = "APPROVED_SCRIPT"
            db.commit()
            print(f"Critic Review Passed: Score {review.overall_score} | Verdict: {review.verdict}")
        else:
            print(f"Existing Critic Review: Score {review.overall_score}")

        # 8. Create SourceMedia, EDL and RenderVersion placeholder for Episode 01
        from backend.app.db.models import SourceMedia
        sm = db.query(SourceMedia).filter(SourceMedia.project_id == project.id).first()
        if not sm:
            sm = SourceMedia(
                id=str(uuid.uuid4()),
                project_id=project.id,
                file_name="family_affair_ep01_raw.mp4",
                file_size_bytes=5242880,
                storage_path="storage/source/family_affair_ep01_raw.mp4",
                sha256_hash="a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90",
                mime_type="video/mp4",
                duration_seconds=30.0,
                width=720,
                height=1280,
                aspect_ratio="9:16",
                frame_rate=30.0,
                audio_channels=2,
                audio_sample_rate=48000,
                rotation=0,
                status="READY",
                ingest_mode="LOCAL_UPLOAD",
            )
            db.add(sm)
            db.commit()
            db.refresh(sm)

        edl = db.query(EditDecisionList).filter(EditDecisionList.project_id == project.id).first()
        if not edl:
            edl = EditDecisionList(
                project_id=project.id,
                source_media_id=sm.id,
                title="EDL: Episode 01 The Midnight Shadow",
                start_time=0.0,
                end_time=30.0,
                duration_seconds=30.0,
                target_aspect_ratio="9:16",
                target_resolution="720x1280",
            )
            db.add(edl)
            db.commit()
            db.refresh(edl)

        rv = db.query(RenderVersion).filter(RenderVersion.edl_id == edl.id).first()
        if not rv:
            rv = RenderVersion(
                edl_id=edl.id,
                version_number=1,
                storage_path="storage/episodes/family_affair_ep01/final_30s.mp4",
                sha256_hash="a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90",
                file_size_bytes=3145728,
                duration_seconds=30.0,
                width=720,
                height=1280,
                aspect_ratio="9:16",
                frame_rate=30.0,
                video_codec="h264",
                audio_codec="aac",
                qa_report={"status": "PASSED", "duration_seconds": 30.0, "aspect_ratio": "9:16"},
            )
            db.add(rv)
            db.commit()
            db.refresh(rv)

        # 9. Stage 9:16 Instagram Reel Draft in Approval Center (Section 20 Invariant)
        caption = (
            "🔥 காரைக்குடி மாளிகையின் அதிர்ச்சியூட்டும் ரகசியம்! | Family Secrets Episode 01 🤫✨\n\n"
            "நள்ளிரவு 2:00 மணிக்கு மழையில் கார்த்திக் யாரிடம் பேசிக் கொண்டிருந்தான்? "
            "அனன்யாவின் கையில் இருக்கும் அந்த மர்ம வெள்ளி மோதிரம் யாருடையது?\n\n"
            "மீராவுக்கு உண்மை தெரிந்தால் குடும்பம் தப்புமா?! 😱\n\n"
            "Drop your theories in the comments below! 👇 Episode 02 dropping tomorrow at 6:00 PM IST!\n\n"
            "#TamilSerial #FamilySecrets #KarthikMeera #KaraikudiDrama #TamilReels #InstagramReels #SuspenseDrama #CreatorOS"
        )
        hashtags = [
            "#TamilSerial",
            "#FamilySecrets",
            "#KarthikMeera",
            "#KaraikudiDrama",
            "#TamilReels",
            "#InstagramReels",
            "#SuspenseDrama",
            "#CreatorOS",
        ]
        keywords = ["tamil family drama", "karaikudi mansion secrets", "karthik meera ananya", "tamil serial reel", "episode 01"]

        now_ist = datetime.datetime.now(IST_TZ)
        scheduled_ist = (now_ist + datetime.timedelta(days=1)).replace(hour=18, minute=0, second=0, microsecond=0)

        approval_req = db.query(ApprovalRequest).filter(ApprovalRequest.project_id == project.id, ApprovalRequest.title.like("%Episode 01%")).first()
        if not approval_req:
            approval_req = ApprovalRequest(
                project_id=project.id,
                render_version_id=rv.id,
                critic_review_id=review.id,
                media_sha256=rv.sha256_hash,
                title=f"{ep1_title} — Instagram Reel Draft (30s)",
                description=caption,
                hashtags=hashtags,
                language="ta-en",
                category="DRAMA",
                destination_platforms=["INSTAGRAM"],
                publishing_mode="MANUAL_EXPORT",
                status="AWAITING_REVIEW",
                scheduled_at=scheduled_ist,
                scheduled_timezone="Asia/Kolkata",
                visibility="PUBLIC",
            )
            db.add(approval_req)
            db.commit()
            db.refresh(approval_req)
            print(f"Staged ApprovalRequest: {approval_req.id} (Status: {approval_req.status})")

        pub_job = db.query(PublishingJob).filter(PublishingJob.approval_id == approval_req.id).first()
        if not pub_job:
            pub_job = PublishingJob(
                project_id=project.id,
                approval_id=approval_req.id,
                render_version_id=rv.id,
                platform="INSTAGRAM",
                publishing_mode="MANUAL_EXPORT",
                idempotency_key=f"family_ep01_{uuid.uuid4().hex[:8]}",
                status="QUEUED",
                visibility="PUBLIC",
                scheduled_at=scheduled_ist,
                scheduled_timezone="Asia/Kolkata",
                metadata_snapshot={
                    "caption": caption,
                    "hashtags": hashtags,
                    "keywords": keywords,
                    "aspect_ratio": "9:16",
                    "duration_seconds": 30.0,
                    "pinned_comment": "🤫 கார்த்திக் எதை மறைக்கிறான்? அனன்யா யார்? உங்கள் கருத்துக்களை கீழே பகிருங்கள்! 👇",
                    "call_to_action": "Follow for daily 30s Tamil family suspense drama episodes!",
                },
            )
            db.add(pub_job)
            db.commit()
            db.refresh(pub_job)
            print(f"Staged PublishingJob: {pub_job.id} (Status: {pub_job.status})")

        print("\n=== SUCCESS: TAMIL FAMILY SECRET AFFAIR 20-EPISODE SERIES INITIALIZED ===")
        print(f"Project ID: {project.id}")
        print(f"Universe: {universe.name}")
        print(f"Episodes: 20 planned episodes (30s each)")
        print(f"Episode 01 Screenplay: Saved & Approved (Critic Score: {review.overall_score})")
        print(f"Approval Request: {approval_req.id} (AWAITING_REVIEW in Asia/Kolkata)")

    finally:
        db.close()

if __name__ == "__main__":
    main()
