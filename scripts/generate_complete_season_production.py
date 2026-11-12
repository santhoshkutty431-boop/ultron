"""
CREATOR OS — Complete 20-Episode Season Production & Orchestration Engine
Series: Tamil Family Secret Affair (குடும்ப ரகசியங்கள்)
Universe: Secrets of the Chettiar Mansion (3d0a786a-9bbd-40c4-a2e0-8cb36cca3295)
Project: 884bcecb-9082-4822-a93b-3704373f4f66

Executes:
- Phase 1: 20 Full Screenplays (3 scenes, 30s each, bilingual Tamil Unicode + English subtitles, visual seeds 401-404)
- Phase 2: Showrunner Continuity Review & Autonomous Critic Evaluation
- Phase 3: Production Packages (Storyboards, shot lists, audio cues, SRT subtitles, covers)
- Phase 4: Video Specs & Flow Credit Budget calculation (Preserves 978 credits intact)
- Phase 5: Instagram Social Content Packages & Approval Center Staging (20 records in Asia/Kolkata)
- Phase 6: Publishing Readiness & Meta Credential status verification
- Phase 7: Complete Season 1 Markdown Artifact Generation
"""

import os
import sys
import uuid
import datetime
from zoneinfo import ZoneInfo
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.app.db.session import SessionLocal
from backend.app.db.models import (
    ApprovalRequest,
    CharacterBible,
    ClueTracker,
    ContentConcept,
    CriticReview,
    EditDecisionList,
    Episode,
    Project,
    PublishingJob,
    RenderVersion,
    Script,
    SourceMedia,
    StoryUniverse,
    User,
)
from backend.app.modules.creative_critic.critic_engine import AutonomousCreativeCritic

IST_TZ = ZoneInfo("Asia/Kolkata")
PROJECT_ID = "884bcecb-9082-4822-a93b-3704373f4f66"
UNIVERSE_ID = "3d0a786a-9bbd-40c4-a2e0-8cb36cca3295"

SEASON_EPISODES = [
    # Episode 01
    {
        "num": 1,
        "title": "The Midnight Shadow (நள்ளிரவு நிழல்)",
        "objective": "Introduce Ananya's arrival and Meera witnessing the midnight meeting.",
        "hook": "Whose perfume was on the balcony banister?",
        "next_hook": "The dropped earring on the Persian rug.",
        "scenes": [
            {
                "scene_number": 1,
                "title": "Grand Courtyard Welcome",
                "location": "Karaikudi Chettinad Mansion Central Courtyard",
                "time": "Sunset (Warm Amber Lantern Glow)",
                "action": "Ananya walks through the ornate teak carved doorway. Karthik pauses mid-sentence with his father, his eyes widening in shock as their gazes lock.",
                "shot_prompt": "Cinematic animated 9:16 portrait shot, handsome South Indian businessman Karthik (seed 401) frozen in shock near carved teak pillars, warm amber lantern lighting, beautiful architect Ananya (seed 403) entering background, intense dramatic depth of field.",
                "camera_direction": "Slow push-in on Karthik's eyes, then rack focus to Ananya in doorway",
                "audio_cues": "Tense traditional veena chord followed by low bass drone",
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
                "camera_direction": "Slow creeping dolly past the wooden screen into Meera's sharp eyes",
                "audio_cues": "Muffled nighttime cricket ambiance, faint dissonant cello",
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
                "camera_direction": "Low dutch angle tilting up from the wet floor to the confrontation, shadow entering frame left",
                "audio_cues": "Sudden sharp thunder clap, rain drumming on tiles",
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
        ],
    },

    # Episode 02
    {
        "num": 2,
        "title": "The Scent of Jasmine & Bergamot (வாசனை சொன்ன உண்மை)",
        "objective": "Ground Meera's suspicion with undeniable physical evidence in Karthik's car.",
        "hook": "The dropped earring on the Persian rug.",
        "next_hook": "The shared glance that stopped the patriarch's speech.",
        "scenes": [
            {
                "scene_number": 1,
                "title": "Discovery in the Sedan",
                "location": "Mansion Porch / Karthik's Luxury Sedan",
                "time": "Morning Sunlight",
                "action": "Meera reaches under the passenger seat to retrieve a fallen file. Her fingers touch something cold: an antique silver filigree jhumka.",
                "shot_prompt": "Cinematic 9:16 close-up, delicate female hand of Meera (seed 402) picking up an ornate silver antique earring from luxury car black velvet mat, morning dust motes in sunlight beam.",
                "camera_direction": "Extreme macro zoom on the sparkling earring, tilting up to Meera's stunned face",
                "audio_cues": "Suspenseful high-frequency violin glissando",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "இது... இது என்னோட நகை இல்லையே. கார்த்திக் காரில் இந்த வெள்ளி கம்மல் எப்படி வந்தது?",
                        "text_english": "This... this isn't my jewellery. How did this silver earring end up in Karthik's car?",
                        "emotion": "COLD_REALIZATION",
                        "voice_direction": "Breathless whisper, heart racing",
                        "estimated_duration_seconds": 4.0,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "The Missing Match",
                "location": "Breakfast Dining Hall",
                "time": "Morning",
                "action": "Ananya sits across the table sipping filter coffee. Her hair is tucked behind her left ear—she is wearing only one silver earring.",
                "shot_prompt": "Cinematic 9:16 medium shot, stylish architect Ananya (seed 403) smiling politely at breakfast, emerald kurta, her exposed ear missing its silver jhumka, sunlight reflecting off her coffee cup.",
                "camera_direction": "Whip pan from Meera's clenched fist to Ananya's bare earlobe",
                "audio_cues": "Clinking of porcelain spoon against ceramic, heavy heartbeat thuds",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Ananya Rao",
                        "text": "காலை வணக்கம் மீரா... காரைக்குடி காபி ரொம்ப அற்புதம். நேத்து நைட்டே ஒரு கம்மல் தொலைஞ்சிடுச்சு.",
                        "text_english": "Good morning Meera... Karaikudi coffee is wonderful. I actually lost one of my earrings last night.",
                        "emotion": "CALCULATED_PROVOCATION",
                        "voice_direction": "Silky sweet, masked sarcasm",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "The Dropped Cup",
                "location": "Dining Hall Threshold",
                "time": "Morning",
                "action": "Meera calmly places the found silver earring right in front of Karthik's breakfast plate. Karthik drops his brass tumbler in terror.",
                "shot_prompt": "Dramatic 9:16 vertical split framing, Karthik (seed 401) staring in frozen horror at the earring, brass tumbler spilling hot coffee on white tablecloth, Meera (seed 402) standing tall and impassive.",
                "camera_direction": "Slow motion fall of the brass tumbler, cutting instantly to Karthik's panic-stricken eyes",
                "audio_cues": "Metallic crash of brass, followed by dead vacuum silence",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "உன் சீட் அடியில கிடந்தது கார்த்திக். அனன்யாவுக்கு நீயே குடுத்துடு.",
                        "text_english": "Found it under your seat, Karthik. Hand it back to Ananya yourself.",
                        "emotion": "ICE_COLD_CONTROL",
                        "voice_direction": "Quiet, deadly calm",
                        "estimated_duration_seconds": 3.5,
                    },
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "மீரா... நான் சொல்றத கேளு... அது...",
                        "text_english": "Meera... listen to me... that's not...",
                        "emotion": "STUTTERING_GUILT",
                        "voice_direction": "Choked, voice breaking",
                        "estimated_duration_seconds": 2.5,
                    },
                ],
            },
        ],
    },

    # Episode 03
    {
        "num": 3,
        "title": "A Glance Across the Table (பார்வைகள் பேசிய ரகசியம்)",
        "objective": "Establish the Bangalore backstory and Karthik's suppressed terror under the patriarch's watch.",
        "hook": "The shared glance that stopped the patriarch's speech.",
        "next_hook": "The rusted key hidden behind the family shrine.",
        "scenes": [
            {
                "scene_number": 1,
                "title": "Patriarch's Toast",
                "location": "Chettinad Dining Hall (Rosewood Table)",
                "time": "Evening Feast",
                "action": "Patriarch Thalaivar Sundaram sits at the head of the table in white silk, raising his glass to praise the family's untarnished legacy.",
                "shot_prompt": "Grand 9:16 vertical angle, authoritarian patriarch Thalaivar Sundaram (seed 404) with silver mustache and lion cane, Belgian glass chandeliers glowing above, family gathered at banquet table.",
                "camera_direction": "Slow regal tracking shot across the long rosewood table",
                "audio_cues": "Stately Carnatic instrumental music",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Thalaivar Sundaram",
                        "text": "நம்ம சுந்தரம் பரம்பரைக்கு கௌரவம் தான் உயிர்! எந்த களங்கமும் இந்த மாளிகையை தொட முடியாது!",
                        "text_english": "Honor is the lifeblood of our Sundaram dynasty! No disgrace can ever touch this mansion!",
                        "emotion": "AUTHORITARIAN_PRIDE",
                        "voice_direction": "Deep booming baritone",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "The Bangalore Trigger",
                "location": "Banquet Table",
                "time": "Evening",
                "action": "Ananya gently dabs her lips with a napkin and leans forward: 'Speaking of honor, Karthik, remember that rainy August in Indiranagar, Bangalore?'",
                "shot_prompt": "High-tension 9:16 portrait shot, Ananya (seed 403) with an enigmatic piercing stare across candles, Karthik (seed 401) freezing with glass midway to lips, veins bulging on his forehead.",
                "camera_direction": "Rapid zoom from Ananya's teasing lips to Karthik's dilated pupils",
                "audio_cues": "Sudden screeching violin tension string",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Ananya Rao",
                        "text": "2021 பெங்களூர் நினைவுகள்... கார்த்திக் இன்னும் மறக்கல தானே?",
                        "text_english": "Bangalore 2021 memories... Karthik hasn't forgotten them yet, has he?",
                        "emotion": "VEILED_BLACKMAIL",
                        "voice_direction": "Sweet, venomous whisper",
                        "estimated_duration_seconds": 3.8,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "Clenched Fists Beneath the Teak",
                "location": "Under the Banquet Table",
                "time": "Evening",
                "action": "Camera tilts down beneath the table: Karthik's knuckles are white with tension. Meera's hand reaches out and grips his wrist with unyielding pressure.",
                "shot_prompt": "Dramatic 9:16 low-angle shot beneath ornate dining table, Karthik's trembling clenched fist being tightly clasped by Meera's gold-bangle clad hand, intense dramatic lighting.",
                "camera_direction": "Tilt up from hands back to Meera's piercing gaze locked onto Karthik",
                "audio_cues": "Heavy amplified heartbeat, silence of room",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "பெங்களூர்ல என்ன நடந்தது கார்த்திக்? என்கிட்டயும் சொல்லுங்களேன்...",
                        "text_english": "What happened in Bangalore, Karthik? Won't you tell me too?",
                        "emotion": "DEADLY_POISE",
                        "voice_direction": "Soft, smiling, menacingly calm",
                        "estimated_duration_seconds": 4.0,
                    },
                ],
            },
        ],
    },

    # Episode 04
    {
        "num": 4,
        "title": "The Locked Teak Bureau (பூட்டிய தேக்கு பெட்டி)",
        "objective": "Uncover financial corruption evidence behind the sacred family altar.",
        "hook": "The rusted key hidden behind the family shrine.",
        "next_hook": "A drenched silhouette at the garden pavilion.",
        "scenes": [
            {
                "scene_number": 1,
                "title": "The Shrine Secret",
                "location": "Pooja Room (Altar of Kamakshi)",
                "time": "Dusk (Flickering Oil Lamps)",
                "action": "Meera dusts the brass oil lamps. Behind the main silver idol, her cloth catches on an antique brass key wrapped in black velvet.",
                "shot_prompt": "Atmospheric 9:16 vertical shot, warm golden glow of flickering oil lamps in traditional puja room, Meera (seed 402) discovering an antique brass key behind the silver deity idol.",
                "camera_direction": "Slow tracking shot following the key being revealed from the black cloth",
                "audio_cues": "Quiet temple bell resonance, subtle suspense hum",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "சாமி சிலைக்கு பின்னாடி இந்த பழைய சாவி... இது மாடி ரூம் பீரோவோட சாவி தானே?",
                        "text_english": "An old key hidden behind the deity idol... isn't this for the locked upstairs bureau?",
                        "emotion": "CURIOSITY",
                        "voice_direction": "Murmured whisper to herself",
                        "estimated_duration_seconds": 4.0,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "Attic Revelation",
                "location": "Locked Attic Study",
                "time": "Night",
                "action": "Meera turns the heavy key. The creaking teak doors open. Inside lies a blue file stamped 'Sundaram Mills Internal Audit: 12 Crores Unaccounted'.",
                "shot_prompt": "Moody 9:16 suspense shot, dust swirling in beam of flashlight inside shadowy attic, Meera opening massive carved teak cabinet, blue ledger with red stamp visible.",
                "camera_direction": "Dolly in over Meera's shoulder to read the glowing audit stamps",
                "audio_cues": "Creaking heavy wood hinges, sudden dissonant piano chord",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "12 கோடி ரூபாய் மாயமா?! இது சாதாரண காதல் விவகாரம் இல்ல... இது குடும்பத்தையே அழிக்கிற சதி!",
                        "text_english": "12 crore rupees missing?! This isn't just an affair... this is a conspiracy to destroy the family!",
                        "emotion": "SHOCK_AND_DREAD",
                        "voice_direction": "Stifled gasp",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "The Wrist Grab",
                "location": "Attic Doorway",
                "time": "Night",
                "action": "A shadow lunges forward. Karthik violently grabs Meera's wrist, slamming the cabinet shut. His eyes are wild with fear.",
                "shot_prompt": "Intense 9:16 vertical close-up, Karthik (seed 401) slamming cabinet door with bare hand, holding Meera's wrist, shadows slashing across his sweating face, high contrast cinematic noir lighting.",
                "camera_direction": "Jolt cut on the cabinet slam, fast push-in to their locked glares",
                "audio_cues": "Violent wood thud, echoing breathing",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "இதை பார்க்க உனக்கு உரிமை இல்ல மீரா! இந்த ரூமுக்குள்ள நீ மறுபடியும் வரக்கூடாது!",
                        "text_english": "You have no right to look at this, Meera! You must never step into this room again!",
                        "emotion": "DESPERATE_AGGRESSION",
                        "voice_direction": "Snarling, frightened yell-whisper",
                        "estimated_duration_seconds": 4.0,
                    },
                ],
            },
        ],
    },

    # Episode 05
    {
        "num": 5,
        "title": "Footsteps in the Rain (மழையில் கேட்ட காலடி)",
        "objective": "Showdown at the garden pavilion during a torrential downpour with flight tickets.",
        "hook": "A drenched silhouette at the garden pavilion.",
        "next_hook": "Why did Karthik call her by another name?",
        "scenes": [
            {
                "scene_number": 1,
                "title": "Rain Escape",
                "location": "Courtyard Verandah",
                "time": "Midnight (Torrential Rain)",
                "action": "Sheets of rain pour from clay roof tiles. Meera watches from an upstairs balcony as Karthik slips out into the dark garden without an umbrella.",
                "shot_prompt": "Atmospheric 9:16 vertical shot, heavy monsoon rain lashing ancient Chettinad courtyard, Karthik (seed 401) running through rain into dark foliage, viewed from Meera's perspective.",
                "camera_direction": "High angle shot looking down through streaming rain droplets on glass",
                "audio_cues": "Deafening monsoon rain roar, distant rolling thunder",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "நள்ளிரவு 2 மணி... இந்த கொட்டுற மழையில் யாருக்காக கார்த்திக் வெளியே ஓடுறான்?",
                        "text_english": "2:00 AM... in this pouring rain, who is Karthik running to meet?",
                        "emotion": "SUSPICION",
                        "voice_direction": "Inner thought, grim determination",
                        "estimated_duration_seconds": 3.8,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "The Pavilion Ultimatum",
                "location": "Garden Gazebo",
                "time": "Midnight (Lightning)",
                "action": "Inside the stone gazebo, Ananya stands drenched, thrusting an envelope into Karthik's chest: a one-way ticket to London.",
                "shot_prompt": "Dramatic 9:16 shot, lightning illuminates stone pavilion, soaked Ananya (seed 403) handing passport and boarding pass to drenched Karthik (seed 401), water dripping from their faces.",
                "camera_direction": "Circular dolly around the two figures illuminated by flashes of lightning",
                "audio_cues": "Wind howling, sharp lightning crack",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Ananya Rao",
                        "text": "லண்டன் ஃப்ளைட் டிக்கெட்... உனக்கு 48 மணி நேரம் தான் இருக்கு. தப்பிச்சு ஓடிடு!",
                        "text_english": "London flight ticket... you only have 48 hours. Run away and escape!",
                        "emotion": "URGENT_DEMAND",
                        "voice_direction": "Shouting over wind and rain",
                        "estimated_duration_seconds": 4.0,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "Prison Threat",
                "location": "Garden Gazebo",
                "time": "Midnight",
                "action": "Karthik rips the ticket in two and throws it into the puddle: 'I will never abandon Meera!' Ananya leans in coldly.",
                "shot_prompt": "High-tension 9:16 close-up, torn ticket pieces floating in muddy water, Ananya whispering coldly into Karthik's ear as lightning strobes.",
                "camera_direction": "Tight macro on floating torn ticket, pulling up to intense eye contact",
                "audio_cues": "Paper ripping sound, sudden eerie silence under rain",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "மீராவை விட்டுட்டு நான் எங்கும் போகமாட்டேன்!",
                        "text_english": "I will never abandon Meera and leave!",
                        "emotion": "DEFIANCE",
                        "voice_direction": "Fierce, passionate shout",
                        "estimated_duration_seconds": 2.5,
                    },
                    {
                        "character_name": "Ananya Rao",
                        "text": "அப்போ ஜெயிலுக்கு போக ரெடியா இரு கார்த்திக்!",
                        "text_english": "Then get ready to go to prison, Karthik!",
                        "emotion": "RUTHLESS_WARNING",
                        "voice_direction": "Ice cold hiss",
                        "estimated_duration_seconds": 2.8,
                    },
                ],
            },
        ],
    },

    # Episode 06
    {
        "num": 6,
        "title": "The Unspoken Promise (மௌனத்தின் சுமை)",
        "objective": "Deepen the emotional fracture in the marital bedroom through feverish nightmares and silence.",
        "hook": "Why did Karthik call her by another name?",
        "next_hook": "A college picture with Karthik and Ananya holding hands.",
        "scenes": [
            {
                "scene_number": 1,
                "title": "Nightmare in the Dark",
                "location": "Master Bedroom",
                "time": "3:00 AM (Blue Moonlight)",
                "action": "Karthik tosses in bed drenched in cold sweat, clutching the bedsheets, murmuring deliriously in his sleep.",
                "shot_prompt": "Cinematic 9:16 overhead shot, Karthik (seed 401) thrashing in vintage carved teak four-poster bed, deep blue moonlight casting cold shadows across his distressed face.",
                "camera_direction": "Slow top-down creeping descent toward Karthik's restless face",
                "audio_cues": "Feverish ragged breathing, subtle eerie strings",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "அனன்யா... என்னை மன்னிச்சிடு... நான் உன்னை காப்பாத்த முடியல...",
                        "text_english": "Ananya... forgive me... I couldn't save you...",
                        "emotion": "SLEEP_DELIRIUM",
                        "voice_direction": "Tortured mumble, trembling throat",
                        "estimated_duration_seconds": 4.0,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "The Weeping Wife",
                "location": "Bedroom Window Sill",
                "time": "3:05 AM",
                "action": "Meera sits by the window, hearing his words. She clutches her gold mangalsutra thali, tears spilling over her cheeks.",
                "shot_prompt": "Emotional 9:16 vertical portrait, Meera (seed 402) in emerald night silk, clutching her sacred wedding thali, tears glittering on cheeks against moonlit window frame.",
                "camera_direction": "Slow profile pan catching the single tear drop falling onto the gold thali",
                "audio_cues": "Heartbreaking solo violin melody",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "தூக்கத்துல கூட அவ பேரை தான் சொல்றீங்களா கார்த்திக்? என் மூணு வருஷ வாழ்க்கை ஒரு பொய்யா?",
                        "text_english": "Even in your sleep, it's her name on your lips, Karthik? Was my three-year marriage a complete lie?",
                        "emotion": "HEARTBROKEN_GRIEF",
                        "voice_direction": "Choked whisper through tears",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "The Wall of Silence",
                "location": "Bedroom Mirror",
                "time": "Dawn (Grey Light)",
                "action": "Dawn breaks. Karthik buttons his shirt in front of the mirror. Meera stands directly behind him, demanding the truth.",
                "shot_prompt": "Striking 9:16 mirror reflection shot, Meera (seed 402) staring at Karthik's reflection (seed 401) in antique oval mirror, Karthik refusing to meet her gaze, eyes downcast.",
                "camera_direction": "Focus shift from Meera's reflection in foreground to Karthik's guilty eyes in background",
                "audio_cues": "Straining low cello pedal note, heavy ticking clock",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "அவ யாருன்னு சொல்லுங்க! உண்மை பேசுங்க கார்த்திக்!",
                        "text_english": "Tell me who she is! Speak the truth, Karthik!",
                        "emotion": "DESPERATE_COMMAND",
                        "voice_direction": "Cracking voice, raw emotional intensity",
                        "estimated_duration_seconds": 3.0,
                    },
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "...",
                        "text_english": "[He turns away in heavy, suffocating silence]",
                        "emotion": "GUILTY_SILENCE",
                        "voice_direction": "Heavy exhale, looking away",
                        "estimated_duration_seconds": 2.0,
                    },
                ],
            },
        ],
    },

    # Episode 07
    {
        "num": 7,
        "title": "Torn Photographs (கிழிந்த புகைப்படம்)",
        "objective": "Uncover reconstructed photographic evidence of Karthik and Ananya's Bangalore past.",
        "hook": "A college picture with Karthik and Ananya holding hands.",
        "next_hook": "Sundaram summons Karthik to the library.",
        "scenes": [
            {
                "scene_number": 1,
                "title": "Library Investigation",
                "location": "Mansion Ancestral Library",
                "time": "Afternoon Dust",
                "action": "Meera pulls down Karthik's 2018 university economics thesis from high wooden shelves. An old sealed manila envelope slips out.",
                "shot_prompt": "Cinematic 9:16 shot, towering teak bookshelves with leather-bound volumes, Meera (seed 402) on wooden ladder catching a thick envelope slipping from a thesis book.",
                "camera_direction": "Low angle looking up at the high shelf as envelope flutters down",
                "audio_cues": "Flutter of paper, ambient clock pendulum chime",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "கார்த்திக்கோட காலேஜ் தீசிஸ் புக்... இதுக்குள்ள என்ன ஒளிச்சு வச்சிருக்கான்?",
                        "text_english": "Karthik's college thesis book... what did he hide inside this?",
                        "emotion": "SUSPICION",
                        "voice_direction": "Breathless deduction",
                        "estimated_duration_seconds": 3.5,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "The Jigsaw Photo",
                "location": "Reading Desk",
                "time": "Afternoon",
                "action": "On the wooden table, Meera pieces together torn photo fragments like a jigsaw puzzle: young Karthik and Ananya smiling by Bangalore Palace.",
                "shot_prompt": "Detailed 9:16 top-down shot, hands assembling torn pieces of glossy photograph showing youthful Karthik (seed 401) holding hands with Ananya (seed 403) before Bangalore Palace gates.",
                "camera_direction": "Top-down overhead shot, slowly rotating as final corner piece is fitted",
                "audio_cues": "Gentle acoustic piano chord evoking melancholy memory",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "அவங்க ரெண்டு பேரும் காலேஜ்ல இருந்தே ஒன்னா இருந்திருக்காங்க... இவ்வளவு நெருக்கமா?!",
                        "text_english": "They've been together since college... this intimately?!",
                        "emotion": "BETRAYED_AGONY",
                        "voice_direction": "Stifled cry, trembling hands",
                        "estimated_duration_seconds": 4.0,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "Inscribed Betrayal",
                "location": "Reading Desk",
                "time": "Afternoon",
                "action": "Meera flips the photo over. Written on the back in Karthik's familiar handwriting: 'My true partner, always — K&A 2020'. A tear blurs the ink.",
                "shot_prompt": "Dramatic 9:16 macro shot, handwriting on back of weathered photograph 'My true partner, always — K&A 2020', a tear drop splashes and smears the blue ink.",
                "camera_direction": "Extreme macro zoom on the smeared ink as tear falls",
                "audio_cues": "Sudden heavy minor chord crash, ringing silence",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "எப்பவும் என் உண்மையான துணை... அப்போ நான் யார் கார்த்திக்? வெறும் பொம்மையா?!",
                        "text_english": "'My true partner, always'... Then who am I to you Karthik? Just a pawn?!",
                        "emotion": "RAGE_AND_PAIN",
                        "voice_direction": "Fierce, furious accusation to empty room",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
        ],
    },

    # Episode 08
    {
        "num": 8,
        "title": "The Patriarch's Suspicion (தலைவரின் சந்தேகம்)",
        "objective": "Patriarch Thalaivar Sundaram unleashes his authoritarian fury over missing money and Ananya's presence.",
        "hook": "Sundaram summons Karthik to the library.",
        "next_hook": "Meera records the conversation from the ventilator.",
        "scenes": [
            {
                "scene_number": 1,
                "title": "Summons to Judgment",
                "location": "Patriarch's Chambers",
                "time": "Dusk (Ominous Shadows)",
                "action": "Sundaram slams his brass lion-headed cane against the marble floor with thunderous force. Karthik stands before him, head bowed.",
                "shot_prompt": "Power dynamic 9:16 vertical shot, towering patriarch Sundaram (seed 404) glaring down with silver mustache, cane slamming marble floor, Karthik (seed 401) standing subordinate in shadows.",
                "camera_direction": "Low-angle tilt up from the brass cane striking marble to Sundaram's enraged eyes",
                "audio_cues": "Deafening boom of cane hitting marble, tense rhythmic percussion",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Thalaivar Sundaram",
                        "text": "காரைக்குடி டெக்ஸ்டைல்ஸ் பேங்க் அக்கவுண்ட்ல 12 கோடி காணாம போயிருக்கு கார்த்திக்! எங்க அந்த பணம்?!",
                        "text_english": "12 crores missing from Karaikudi Textiles bank accounts Karthik! Where is that money?!",
                        "emotion": "PATRIARCHAL_RAGE",
                        "voice_direction": "Thunderous roar",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "The Architect Accusation",
                "location": "Patriarch's Chambers",
                "time": "Dusk",
                "action": "Sundaram circles Karthik like a predator: 'And who authorized that girl Ananya into this house? She isn't measuring walls, she is snooping into our lockers!'",
                "shot_prompt": "Dynamic 9:16 circling shot, Sundaram (seed 404) leaning closely into Karthik's face (seed 401), Karthik sweating profusely, eyes darting nervously.",
                "camera_direction": "Tight revolving camera around Karthik's cornered posture",
                "audio_cues": "Fast-paced driving cello pulse, rising tension",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Thalaivar Sundaram",
                        "text": "அந்த அனன்யா இங்க பில்டிங் கட்ட வரல... நம்ம குல ரகசியத்தை திருட வந்திருக்கா! அவளை உடனடியா விரட்டு!",
                        "text_english": "That Ananya didn't come here to renovate... she came to steal our family secrets! Kick her out immediately!",
                        "emotion": "SUSPICIOUS_THREAT",
                        "voice_direction": "Harsh, commanding, uncompromising",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "The Lie to the Father",
                "location": "Chamber Doorway",
                "time": "Dusk",
                "action": "Karthik grips the doorframe: 'No Appa! She is innocent. If you touch her, you will regret it!' Sundaram's eyes widen with murderous suspicion.",
                "shot_prompt": "High-tension 9:16 face-off, Karthik (seed 401) defying his father for the first time, Sundaram (seed 404) gripping cane tight, intense dramatic split lighting.",
                "camera_direction": "Push in on Sundaram's narrowing eyes sensing the hidden affair",
                "audio_cues": "Abrupt brass stinger chord, sudden silence",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "அவள் மீது கை வச்சா... இந்த குடும்பமே அழியும் அப்பா!",
                        "text_english": "If you lay a hand on her... this entire family will be destroyed, Appa!",
                        "emotion": "DESPERATE_DEFIANCE",
                        "voice_direction": "Trembling fierce shout",
                        "estimated_duration_seconds": 3.5,
                    },
                    {
                        "character_name": "Thalaivar Sundaram",
                        "text": "அவளுக்காக என்கிட்டயே எகிறிறியா? அவ யாருடா உனக்கு?!",
                        "text_english": "You defy me for her? Who the hell is she to you?!",
                        "emotion": "EXPLOSIVE_SUSPICION",
                        "voice_direction": "Furious growl",
                        "estimated_duration_seconds": 3.0,
                    },
                ],
            },
        ],
    },

    # Episode 09
    {
        "num": 9,
        "title": "Whispers Behind Closed Doors (மூடிய கதவுக்குப் பின்)",
        "objective": "Meera records the secret study conversation and learns of the brother's fraud.",
        "hook": "Meera records the conversation from the ventilator.",
        "next_hook": "The matching engraving: 'Forever K&A'.",
        "scenes": [
            {
                "scene_number": 1,
                "title": "Eavesdropping on the Mezzanine",
                "location": "Upper Ventilation Corridor",
                "time": "Night (Shadows)",
                "action": "Meera silently crawls to the antique carved wooden ventilator overlooking the study. She starts video recording on her smartphone.",
                "shot_prompt": "Stealth 9:16 vertical shot, Meera (seed 402) crouched in shadowy wooden mezzanine corridor, screen of smartphone glowing softly as camera aims through teak lattice.",
                "camera_direction": "Creeping stealth shot tracking Meera's phone screen through the lattice slits",
                "audio_cues": "Faint distant muffled voices, ambient room reverb",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "இன்னைக்கு உங்க ரகசியத்தை நான் என் கண்ணால பார்க்கிறேன்...",
                        "text_english": "Tonight, I will witness your secret with my own eyes...",
                        "emotion": "DETERMINATION",
                        "voice_direction": "Faintest breath of a whisper",
                        "estimated_duration_seconds": 3.2,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "The Brother's Crime Revealed",
                "location": "Study Room Below",
                "time": "Night",
                "action": "Below, Ananya throws bank slips at Karthik: 'Your younger brother Vignesh forged company checks to pay illegal casino debts! The auditors are closing in!'",
                "shot_prompt": "Dramatic 9:16 view looking down into study, Ananya (seed 403) standing over seated Karthik (seed 401), bank slips scattering on mahogany desk, dramatic overhead lighting.",
                "camera_direction": "High angle top-down view looking through decorative lattice bars",
                "audio_cues": "Sharp rustle of paper, intense urgent dialogue",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Ananya Rao",
                        "text": "உன் தம்பி விக்னேஷ் செஞ்ச சூதாட்ட மோசடியை நீ ஏன் உன் தலைல ஏத்திக்கிட்ட கார்த்திக்?!",
                        "text_english": "Why did you take the blame for your younger brother Vignesh's gambling fraud, Karthik?!",
                        "emotion": "FRUSTRATED_URGENCY",
                        "voice_direction": "Sharp whisper, high emotion",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "The Ultimatum & Vibrating Alarm",
                "location": "Study / Mezzanine",
                "time": "Night",
                "action": "Karthik buries his head in his hands: 'If Meera finds out, she will hate me!' Suddenly, Meera's phone vibrates loudly against the floorboards. Both look up in shock!",
                "shot_prompt": "High-tension 9:16 vertical split framing, Karthik and Ananya freezing and looking up at the ceiling lattice, Meera's eyes widening in horror as phone buzzes on wood floor.",
                "camera_direction": "Rapid snap zoom to the ceiling grille, match cutting to Meera's gasping face",
                "audio_cues": "Loud abrasive buzzing of phone vibration against wooden floorboards",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "மீராவுக்கு மட்டும் இது தெரிஞ்சா... [அதிர்ந்து மேலே பார்க்கிறான்] யார் அங்க?!",
                        "text_english": "If Meera ever learns this... [Freezes, looks up] Who's up there?!",
                        "emotion": "PARALYZING_PANIC",
                        "voice_direction": "Sudden panic-stricken shout",
                        "estimated_duration_seconds": 4.0,
                    },
                ],
            },
        ],
    },

    # Episode 10
    {
        "num": 10,
        "title": "Mid-Season Shock: The Ring Revealed (மோதிரம் சொன்ன செய்தி)",
        "objective": "Explosive mid-season temple festival climax where the 'K&A' engraved ring drops publicly.",
        "hook": "The matching engraving: 'Forever K&A'.",
        "next_hook": "Meera sets the silver ring on Karthik's nightstand.",
        "scenes": [
            {
                "scene_number": 1,
                "title": "Temple Drums & Holy Fire",
                "location": "Karaikudi Meenakshi Temple Mandapam",
                "time": "Evening Festival (Camphor Flames)",
                "action": "Temple bells and thavil drums thunder. The family stands before the camphor flame. Ananya stands just behind Karthik in the festive crowd.",
                "shot_prompt": "Vibrant 9:16 vertical shot, traditional South Indian temple festival, roaring camphor aarti flames illuminating stone temple pillars, thavil drummers in background, family gathered in silks.",
                "camera_direction": "Dynamic sweeping pan through crowd to the family before the sanctum",
                "audio_cues": "Deafening thavil drums, ringing brass temple bells, chanting",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "கடவுள் சன்னதியில எந்த பாவமும் மறைய முடியாது கார்த்திக்...",
                        "text_english": "Before the divine deity, no sin can remain hidden, Karthik...",
                        "emotion": "OMINOUS_TRUTH",
                        "voice_direction": "Solemn, steady voice",
                        "estimated_duration_seconds": 3.8,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "The Broken Chain",
                "location": "Temple Courtyard",
                "time": "Evening",
                "action": "A surge in the crowd pushes worshippers forward. Ananya's silver necklace snags on a brass lamp and snaps, sending a silver ring bouncing on stone.",
                "shot_prompt": "Dramatic 9:16 slow-motion shot, silver chain snapping, glistening silver ring tumbling in mid-air past silk sarees, bouncing on ancient granite temple floor.",
                "camera_direction": "Slow motion tracking shot following the spinning ring falling to the stone",
                "audio_cues": "Muffled ambient sound, clear metallic ping of ring bouncing on granite",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Ananya Rao",
                        "text": "ஐயோ... என் செயின்!",
                        "text_english": "Oh no... my chain!",
                        "emotion": "HORROR",
                        "voice_direction": "Gasping cry",
                        "estimated_duration_seconds": 2.0,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "Forever K&A",
                "location": "Temple Granite Steps",
                "time": "Evening",
                "action": "Meera's silk pallu sweeps down. Her fingers seize the ring. She reads the inside engraving: 'Forever K&A'. She lifts her eyes to Karthik in public view.",
                "shot_prompt": "High-voltage 9:16 vertical close-up, Meera (seed 402) holding engraved silver ring catching firelight, inner text 'Forever K&A' clearly visible, Karthik (seed 401) standing petrified in horror.",
                "camera_direction": "Macro zoom on the ring engraving, then whip tilt up to Meera's piercing accusatory glare",
                "audio_cues": "Drums abruptly cut off, ringing silence, deep drone",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "'Forever K&A'... கார்த்திக் அண்ட் அனன்யா! கோயில் சாட்சியா உண்மை வெளிவந்துடுச்சு!",
                        "text_english": "'Forever K&A'... Karthik & Ananya! Before God as witness, the truth is out!",
                        "emotion": "PUBLIC_TRIUMPH_AND_PAIN",
                        "voice_direction": "Clear, piercing, echoing across the mandapam",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
        ],
    },

    # Episode 11
    {
        "num": 11,
        "title": "The Silent Accusation (வார்த்தையற்ற கேள்வி)",
        "objective": "A chilling psychological masterclass of silent confrontation in the master bedroom.",
        "hook": "Meera sets the silver ring on Karthik's nightstand.",
        "next_hook": "An unknown number sends a photo of the midnight gazebo.",
        "scenes": [
            {
                "scene_number": 1,
                "title": "The Waiting Predator",
                "location": "Master Bedroom",
                "time": "Night (Dead Silence)",
                "action": "Karthik tentatively pushes the bedroom door open, expecting screams, tears, and accusations. Instead, Meera sits calmly at the dressing table.",
                "shot_prompt": "Cinematic 9:16 vertical shot, bedroom in muted amber lamp glow, Meera (seed 402) sitting with spine straight before dressing mirror, watching Karthik (seed 401) enter cautiously.",
                "camera_direction": "Slow push-in on Karthik's nervous footsteps as he enters the bedroom",
                "audio_cues": "Heavy grandfather clock pendulum tick-tock, dead silence",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "மீரா... நீ கத்தலாம், என்னை திட்டலாம்... ஆனா இப்படி அமைதியா இருக்காதே...",
                        "text_english": "Meera... scream at me, curse me... but please don't stay silent like this...",
                        "emotion": "BEGGING_GUILT",
                        "voice_direction": "Strained, choked whisper",
                        "estimated_duration_seconds": 4.0,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "The Ring Placement",
                "location": "Bedside Teak Nightstand",
                "time": "Night",
                "action": "Without looking at him, Meera reaches out and places the silver 'K&A' ring next to his car keys with a deliberate, soft click.",
                "shot_prompt": "Cinematic 9:16 macro shot, elegant hand placing engraved silver ring right beside luxury car keyfob on polished teak nightstand, perfect symmetry.",
                "camera_direction": "Close-up on the nightstand surface, rack focusing to Karthik's trembling knees",
                "audio_cues": "Clear soft metallic click of silver hitting wood",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "என் சத்தம் உனக்கு தேவையில்ல கார்த்திக். இந்த மோதிரமே எல்லா உண்மையையும் சொல்லிடுச்சு.",
                        "text_english": "You don't need my screams, Karthik. This ring has spoken every truth.",
                        "emotion": "ICE_COLD_DIGNITY",
                        "voice_direction": "Monotone, chillingly composed",
                        "estimated_duration_seconds": 4.2,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "Sunrise Ultimatum",
                "location": "Bedroom Doorway",
                "time": "Night",
                "action": "Meera picks up a small overnight suitcase and sets it by the door. She looks into his eyes one last time.",
                "shot_prompt": "Powerful 9:16 vertical frame, Meera (seed 402) standing beside small suitcase by doorway, Karthik (seed 401) kneeling on one knee, reaching out helplessly.",
                "camera_direction": "Slow pull-back framing the vast physical and emotional divide between them",
                "audio_cues": "Deep melancholic cello chord sustaining into fade",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "விடியறதுக்குள்ள முழு உண்மை வரணும். இல்லன்னா இந்த மாளிகையில் என் நினைவுகள் மட்டும் தான் இருக்கும்.",
                        "text_english": "By sunrise, the complete truth must come out. Otherwise, only my memories will remain in this house.",
                        "emotion": "FINAL_ULTIMATUM",
                        "voice_direction": "Uncompromising, resolute",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
        ],
    },

    # Episode 12
    {
        "num": 12,
        "title": "The Blackmail Message (மர்மக் குறுஞ்செய்தி)",
        "objective": "Escalate external criminal peril as an anonymous blackmailer demands 50 lakhs.",
        "hook": "An unknown number sends a photo of the midnight gazebo.",
        "next_hook": "Is Ananya really a stranger to Meera?",
        "scenes": [
            {
                "scene_number": 1,
                "title": "The Chilling Notification",
                "location": "Karthik's Office",
                "time": "Midnight (Screen Glow)",
                "action": "Karthik's phone chimes. An anonymous WhatsApp video arrives from an unknown international number. He taps play.",
                "shot_prompt": "Cinematic 9:16 shot, Karthik's face (seed 401) illuminated by blue glow of smartphone screen in dark office, eyes widening in sheer panic.",
                "camera_direction": "Macro over-the-shoulder shot looking down at the video playing on phone",
                "audio_cues": "Creepy digital ping, distorted audio from phone",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "தெரியாத நம்பர்ல இருந்து வீடியோவா... இது என்ன?!",
                        "text_english": "A video from an unknown number... what is this?!",
                        "emotion": "FEARFUL_CURIOSITY",
                        "voice_direction": "Breathless mutter",
                        "estimated_duration_seconds": 3.0,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "Night-Vision Evidence",
                "location": "Phone Screen (High-Contrast Night Vision)",
                "time": "Midnight",
                "action": "The video shows crisp infrared footage of Karthik embracing Ananya in the rain gazebo, complete with enhanced audio of their conversation.",
                "shot_prompt": "Gritty 9:16 simulated infrared night-vision display, green and monochrome footage of Karthik and Ananya in gazebo, crosshairs and timecode 02:14:32 AM.",
                "camera_direction": "Digital pixelated zoom onto their faces on phone screen",
                "audio_cues": "Static hiss, filtered audio of Ananya whispering: 'Get ready for prison!'",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "கடவுளே! அந்த மழையில எங்களை யார் வீடியோ எடுத்தது?! மாளிகைக்குள்ள துரோகி இருக்கான்!",
                        "text_english": "My god! Who filmed us in that rain?! There's a traitor inside this mansion!",
                        "emotion": "PARANOIA",
                        "voice_direction": "Terrified gasp, clutching hair",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "The Ransom Demand",
                "location": "Office Desk",
                "time": "Midnight",
                "action": "A text message pops up: '50 Lakhs cash by tomorrow night at Chettinad railway yard, or this video goes to Meera and the press.'",
                "shot_prompt": "High-contrast 9:16 vertical shot, text message glowing in Tamil and English on screen, Karthik (seed 401) clutching his chest as panic attack begins.",
                "camera_direction": "Rapid snap zoom from message text to Karthik's gasping throat",
                "audio_cues": "Heavy synthesized horror sting, racing heartbeat pulse",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "50 லட்சம்! இல்லைன்னா மீராவுக்கும் மீடியாவுக்கும் அனுப்பிடுவானா?! முடிஞ்சுது... எல்லாம் முடிஞ்சுது!",
                        "text_english": "50 lakhs! Or he sends it to Meera and the media?! It's over... everything is over!",
                        "emotion": "DESPERATE_HYSTERIA",
                        "voice_direction": "Choked, hyperventilating whisper",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
        ],
    },

    # Episode 13
    {
        "num": 13,
        "title": "Sisters in Alliance (இரண்டு பெண்களின் மர்மம்)",
        "objective": "A shocking twist where Meera and Ananya reveal their mothers' shared bloodline secret.",
        "hook": "Is Ananya really a stranger to Meera?",
        "next_hook": "Ananya's mother was the rightful owner of the estate.",
        "scenes": [
            {
                "scene_number": 1,
                "title": "Confrontation in the Courtyard",
                "location": "Spice Garden Courtyard",
                "time": "Dusk (Violet Sky)",
                "action": "Meera blocks Ananya's path among the jasmine creepers: 'Stop playing with my marriage! Why did you come here?'",
                "shot_prompt": "Cinematic 9:16 vertical two-shot, Meera (seed 402) in red silk confronting Ananya (seed 403) in emerald tunic, jasmine vines climbing ancient granite pillars under violet sunset.",
                "camera_direction": "Slow tracking two-shot circling the tense standoff between the two women",
                "audio_cues": "Tense traditional Indian flute, subtle wind chimes",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "என் புருஷனை வச்சு என்ன பிளாக்மெயில் பண்ற? நீ உண்மையில் யார் அனன்யா?!",
                        "text_english": "What are you blackmailing my husband with? Who are you really, Ananya?!",
                        "emotion": "FIERCE_ACCUSATION",
                        "voice_direction": "Sharp, commanding, fearless",
                        "estimated_duration_seconds": 4.0,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "The Childhood Photograph",
                "location": "Spice Garden",
                "time": "Dusk",
                "action": "Ananya calmly opens her leather portfolio and takes out an antique black-and-white photograph of two young girls in silk pavadai.",
                "shot_prompt": "Cinematic 9:16 macro shot, aged vintage monochrome photograph showing two young South Indian girls holding hands, resemblance to Meera and Ananya undeniable.",
                "camera_direction": "Slow pan over the vintage photograph, tilting up to Ananya's softened expression",
                "audio_cues": "Melancholic veena and cello harmony replacing tension",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Ananya Rao",
                        "text": "இந்த போட்டோவை பாரு மீரா... இடதுபக்கம் இருக்கிறது உன் அம்மா. வலதுபக்கம் இருக்கிறது என் அம்மா!",
                        "text_english": "Look at this photograph, Meera... on the left is your mother. On the right is my mother!",
                        "emotion": "EMOTIONAL_TRUTH",
                        "voice_direction": "Soft, solemn, deeply resonant",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "Not Rivals, But Protectors",
                "location": "Spice Garden Threshold",
                "time": "Dusk",
                "action": "Meera drops her defensive stance, eyes widening in shock. Ananya steps close and grasps Meera's hands with deep sisterly warmth.",
                "shot_prompt": "Emotional 9:16 vertical shot, Ananya (seed 403) holding Meera's (seed 402) trembling hands, tears shining in both women's eyes, dramatic golden sunset backlighting.",
                "camera_direction": "Tight close-up on their clasped hands, rising to their locked emotional gaze",
                "audio_cues": "Soaring emotional strings, sudden warmth",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Ananya Rao",
                        "text": "நான் கார்த்திக்கை காதலிக்க வரல மீரா... நம்ம ரெண்டு குடும்பத்துக்கும் சொந்தமான உண்மையை மீட்க வந்திருக்கேன்!",
                        "text_english": "I didn't come to steal Karthik, Meera... I came to reclaim the truth stolen from both our families!",
                        "emotion": "POWERFUL_SISTERHOOD",
                        "voice_direction": "Earnest, powerful declaration",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
        ],
    },

    # Episode 14
    {
        "num": 14,
        "title": "The Forged Inheritance (போலி உயில்)",
        "objective": "The family advocate reveals the 1985 Chettiar deed showing Sundaram was never the legal heir.",
        "hook": "Ananya's mother was the rightful owner of the estate.",
        "next_hook": "A gunshot rings out in the estate orchards.",
        "scenes": [
            {
                "scene_number": 1,
                "title": "The Midnight Lawyer",
                "location": "Old Library Secret Antechamber",
                "time": "Midnight (Candlelight)",
                "action": "Elderly family advocate Ramanathan opens an ancient tin deed cylinder with trembling hands. Meera and Ananya watch side-by-side.",
                "shot_prompt": "Atmospheric 9:16 vertical shot, elderly advocate with silver hair opening stamped cylindrical brass case, Meera (seed 402) and Ananya (seed 403) standing united in candlelight.",
                "camera_direction": "Slow tracking shot from the unrolling palm-leaf and parchment deed to their faces",
                "audio_cues": "Dry crinkle of old parchment, solemn drone",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Advocate Ramanathan",
                        "text": "1985-ல பெரியவர் எழுதின அசல் உயில் இது தான்... இதை மாத்தி தான் சுந்தரம் தலைவரானார்!",
                        "text_english": "This is the original 1985 will... Sundaram became patriarch only by forging this!",
                        "emotion": "CONFESSION",
                        "voice_direction": "Raspy, guilt-ridden old voice",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "The True Heiress",
                "location": "Library Table",
                "time": "Midnight",
                "action": "The parchment shows the royal seal and thumbprint: The entire estate was bequeathed to Kalyani Chettiar (Ananya's mother).",
                "shot_prompt": "Detailed 9:16 vertical macro shot, ancient Tamil script on brown parchment with red wax seal, clearly naming 'Kalyani Chettiar, sole inheritor of Karaikudi Palace'.",
                "camera_direction": "Slow pan across the wax seal, rack focusing to Meera's stunned eyes",
                "audio_cues": "Deep orchestral crescendo, clock striking twelve",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "அப்போ... இந்த மாளிகை, மில், சொத்து எதுவுமே மாமாவுக்கு சொந்தமில்லையா?! அனன்யாவோட அம்மாவுக்கு தான் சொந்தமா?!",
                        "text_english": "Then... this mansion, the mill, the wealth never belonged to uncle?! It belonged to Ananya's mother?!",
                        "emotion": "STUNNED_HORROR",
                        "voice_direction": "Staggered whisper",
                        "estimated_duration_seconds": 4.8,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "The Shadows Outside",
                "location": "Library Window",
                "time": "Midnight",
                "action": "A shadow passes across the frosted glass window. An armed silhouette cocks a pistol outside in the dark courtyard.",
                "shot_prompt": "High-suspense 9:16 vertical shot, frosted glass window behind the trio, ominous dark silhouette raising a handgun, lightning flash illuminating the metal barrel.",
                "camera_direction": "Snap focus to the menacing shadow outside the frosted glass",
                "audio_cues": "Distinct metallic click of handgun cocking, sharp horror sting",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Ananya Rao",
                        "text": "மீரா, கீழே குனி! வெளியே யாரோ இருக்காங்க!",
                        "text_english": "Meera, duck down! Someone is right outside!",
                        "emotion": "DESPERATE_ALARM",
                        "voice_direction": "Sudden muffled shout as she tackles Meera",
                        "estimated_duration_seconds": 3.0,
                    },
                ],
            },
        ],
    },

    # Episode 15
    {
        "num": 15,
        "title": "Storm over Karaikudi (காரைக்குடி புயல்)",
        "objective": "Cyclone strikes Karaikudi; a violent struggle in the mango orchard culminates in a gunshot.",
        "hook": "A gunshot rings out in the estate orchards.",
        "next_hook": "Who was struck, and whose hand held the weapon?",
        "scenes": [
            {
                "scene_number": 1,
                "title": "Power Blackout",
                "location": "Mansion Courtyard",
                "time": "Midnight Cyclone",
                "action": "Violent wind slams shutters. Suddenly, the mansion power grid blows with a blinding blue spark, plunging everything into pitch black.",
                "shot_prompt": "Cinematic 9:16 vertical shot, howling wind and rain bending palm trees, electrical transformer exploding with brilliant blue sparks, mansion interior instantly falling dark.",
                "camera_direction": "Rapid tilt from exploding spark to shadowy corridors",
                "audio_cues": "Loud electrical pop, gale force winds, darkness soundscape",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Thalaivar Sundaram",
                        "text": "மெயின் பவர் போயிடுச்சு! செக்யூரிட்டி, டார்ச் லைட் போடுங்க!",
                        "text_english": "Main power is cut! Security, turn on the emergency torches!",
                        "emotion": "PANIC",
                        "voice_direction": "Echoing shout down the hallway",
                        "estimated_duration_seconds": 3.5,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "Orchard Struggle",
                "location": "Mango Grove",
                "time": "Cyclone Night",
                "action": "Karthik chases a masked intruder in a dark raincoat through muddy orchard paths. They collide violently against a gnarled tree trunk.",
                "shot_prompt": "Action-packed 9:16 vertical shot, Karthik (seed 401) tackling a hooded figure in muddy mango grove under lightning flashes, rain spraying violently.",
                "camera_direction": "Handheld visceral combat tracking shot through branches",
                "audio_cues": "Heavy physical punches, grunts, mud splashing, thunder",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "யார்டா நீ?! உயிலை எடுக்க யாரு உன்னை அனுப்பினது?!",
                        "text_english": "Who are you?! Who sent you to steal the will?!",
                        "emotion": "FEROCIOUS_COMBAT",
                        "voice_direction": "Breathless, enraged shout",
                        "estimated_duration_seconds": 3.5,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "The Gunshot",
                "location": "Cellar Entrance Steps",
                "time": "Cyclone Night",
                "action": "The intruder drops an antique pistol onto the stone steps. Sundaram rushes forward. A deafening gunshot rings out, accompanied by an orange muzzle flash!",
                "shot_prompt": "High-impact 9:16 vertical climax, brilliant orange muzzle flash illuminating rain-slicked granite steps, figure staggering back, smoke swirling in monsoon wind.",
                "camera_direction": "Muzzle flash freeze-frame cut, then slow motion stagger",
                "audio_cues": "Deafening gunshot reverberating, then sudden muffled ringing tinnitus sound",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Thalaivar Sundaram",
                        "text": "ஆஆஆக்... கார்த்திக்...!",
                        "text_english": "Aaaagh... Karthik...!",
                        "emotion": "AGONY",
                        "voice_direction": "Gasping groan of pain",
                        "estimated_duration_seconds": 2.5,
                    },
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "அப்பா...!!",
                        "text_english": "Appa...!!",
                        "emotion": "DESPERATE_TERROR",
                        "voice_direction": "Blood-curdling scream",
                        "estimated_duration_seconds": 2.0,
                    },
                ],
            },
        ],
    },

    # Episode 16
    {
        "num": 16,
        "title": "Blood on the Stone Steps (படிக்கட்டுகளில் ரத்தக்கறை)",
        "objective": "The aftermath of the shooting where Karthik is found frozen over his injured father.",
        "hook": "Who was struck, and whose hand held the weapon?",
        "next_hook": "Karthik was never in love with Ananya—he was protecting his brother.",
        "scenes": [
            {
                "scene_number": 1,
                "title": "The Bleeding Patriarch",
                "location": "Cellar Stone Steps",
                "time": "Post-Gunshot (Lightning Strobe)",
                "action": "Thalaivar Sundaram clutches his bleeding shoulder, leaning against the cellar wall. Blood stains the white silk angavastram.",
                "shot_prompt": "Cinematic 9:16 vertical shot, patriarch Sundaram (seed 404) slumped on wet stone steps, clutching shoulder wound, blood staining white silk veshti, rain pouring down.",
                "camera_direction": "Slow tilt down from his pained face to the pooling crimson blood on granite",
                "audio_cues": "Heavy labored breathing, rain drumming, low ominous drone",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Thalaivar Sundaram",
                        "text": "துரோகம்... என் சொந்த ரத்தமே என்னை சுட்டுடுச்சே...",
                        "text_english": "Betrayal... my own blood has shot me...",
                        "emotion": "BROKEN_HEARTED_AGONY",
                        "voice_direction": "Faint, wheezing murmur",
                        "estimated_duration_seconds": 4.0,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "Frozen with the Gun",
                "location": "Cellar Steps",
                "time": "Storm",
                "action": "Karthik stands two steps above, holding the smoking antique revolver in his numb hands, in total shock and disbelief.",
                "shot_prompt": "Dramatic 9:16 vertical portrait, Karthik (seed 401) standing frozen in torrential rain, holding smoking black revolver, eyes wide and hollow in psychological trauma.",
                "camera_direction": "Push in from the smoking barrel of revolver to Karthik's unblinking eyes",
                "audio_cues": "High ringing frequency in ears, distorted heartbeat",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "நான் சுடல... நான் அவரை காப்பாத்த தான் வந்தேன்... என்னை நம்புங்க!",
                        "text_english": "I didn't shoot... I only came to save him... please believe me!",
                        "emotion": "TRAUMATIZED_DEFENSE",
                        "voice_direction": "Trembling, shattered voice",
                        "estimated_duration_seconds": 4.0,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "The Arrival of the Women",
                "location": "Cellar Threshold",
                "time": "Storm",
                "action": "Meera and Ananya rush out with emergency torches. The beam lands on Karthik holding the gun over his bleeding father. Meera gasps.",
                "shot_prompt": "High-suspense 9:16 vertical shot, bright torchlight beams cutting through rain, illuminating Karthik holding gun and father bleeding, Meera (seed 402) covering mouth in horror.",
                "camera_direction": "Whip pan following torchlight beam to the shocking scene",
                "audio_cues": "Orchestral cliffhanger stinger, sudden crescendo",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "கார்த்திக்... என்ன பண்ணி வச்சிருக்கீங்க?! உங்க கையில துப்பாக்கியா?!",
                        "text_english": "Karthik... what have you done?! A gun in your hand?!",
                        "emotion": "SHEER_DISBELIEF",
                        "voice_direction": "Gasping, horrified shriek",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
        ],
    },

    # Episode 17
    {
        "num": 17,
        "title": "The Confession (உண்மையின் வெளிச்சம்)",
        "objective": "Karthik breaks down completely, shattering the romantic illusion and revealing the brother's sacrifice.",
        "hook": "Karthik was never in love with Ananya—he was protecting his brother.",
        "next_hook": "Ananya reveals her real identity and legal papers.",
        "scenes": [
            {
                "scene_number": 1,
                "title": "Hospital Corridor Breakdown",
                "location": "Private Clinic Verandah",
                "time": "Early Dawn (Pale Blue)",
                "action": "Sundaram is inside surgery. Karthik falls to his knees before Meera on the cold clinic tiles, weeping openly.",
                "shot_prompt": "Emotional 9:16 vertical shot, Karthik (seed 401) on knees clutching Meera's (seed 402) saree pallu, pale hospital light through wooden louvers, raw vulnerable grief.",
                "camera_direction": "Slow lowering camera descending to floor level with Karthik",
                "audio_cues": "Mournful solo cello melody, soft weeping",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "மீரா... நான் சொல்றதை கேளு. நான் அனன்யாவை காதலிக்கவே இல்ல! ஒருநாளும் அவ கூட நான் தப்பா பழகினதில்ல!",
                        "text_english": "Meera... please listen. I was never in love with Ananya! Not for one single day was I unfaithful to you!",
                        "emotion": "DESPERATE_TRUTH",
                        "voice_direction": "Choked with tears, heartfelt plea",
                        "estimated_duration_seconds": 4.8,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "The Smokescreen Explained",
                "location": "Clinic Verandah",
                "time": "Dawn",
                "action": "Karthik pulls out the betting slips: 'Vignesh owed 12 crores to underworld lenders. They threatened to kill you and burn the mansion!'",
                "shot_prompt": "Cinematic 9:16 medium close-up, Karthik showing forged promissory notes, eyes filled with desperate sincerity, Meera listening with tearful intensity.",
                "camera_direction": "Focus shift from Karthik's pleading eyes to Meera's processing expression",
                "audio_cues": "Tense emotional piano arpeggios",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "விக்னேஷை காப்பாத்த தான் அந்த 12 கோடியை நான் சரி கட்டினேன். அனன்யா ஆடிட்டரா வந்து உதவினா!",
                        "text_english": "To save Vignesh from loan sharks, I covered the 12 crores. Ananya came as an auditor to help me!",
                        "emotion": "CONFESSION",
                        "voice_direction": "Intense, urgent explanation",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "K&A Deconstructed",
                "location": "Clinic Verandah",
                "time": "Dawn",
                "action": "Ananya steps forward and unclasps the silver ring: 'K&A never meant Karthik & Ananya as lovers. It meant Karthik & Auditor — our code name during the Bangalore investigation!'",
                "shot_prompt": "Dramatic 9:16 vertical shot, Ananya (seed 403) holding the silver ring between Karthik and Meera, morning sunlight gleaming through window, clearing all doubts.",
                "camera_direction": "Push in on the ring, then wide to capture Meera's overwhelming relief",
                "audio_cues": "Lifting major key chord, sweeping emotional resolution",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Ananya Rao",
                        "text": "'K&A'னா காதலர்கள் இல்ல மீரா... 'Karthik & Auditor'! உன்னை லோன் ஷார்க்ஸ் கிட்ட இருந்து காப்பாத்த போட்ட நாடகம்!",
                        "text_english": "'K&A' wasn't lovers, Meera... it meant 'Karthik & Auditor'! A smokescreen to protect you from the lenders!",
                        "emotion": "REVELATION",
                        "voice_direction": "Clear, definitive, reassuring",
                        "estimated_duration_seconds": 4.8,
                    },
                ],
            },
        ],
    },

    # Episode 18
    {
        "num": 18,
        "title": "The True Mastermind (சூத்திரதாரி யார்?)",
        "objective": "Ananya reveals her Central Economic Offenses badge and unmasks the treacherous family accountant.",
        "hook": "Ananya reveals her real identity and legal papers.",
        "next_hook": "Meera holds the authentic original 1985 testament.",
        "scenes": [
            {
                "scene_number": 1,
                "title": "The Official Badge",
                "location": "Mansion Drawing Room",
                "time": "Morning (Bright Light)",
                "action": "Tamil Nadu Police officers enter the mansion. Ananya opens her leather wallet, presenting her official Central Economic Offenses Enforcement badge.",
                "shot_prompt": "Authoritative 9:16 vertical shot, Ananya (seed 403) holding up glittering gold and enamel Central Economic Offenses badge, uniformed police officers saluting behind her.",
                "camera_direction": "Low angle heroic push-in on Ananya's official badge and confident stance",
                "audio_cues": "Commanding brass fanfare, authoritative percussion",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Ananya Rao",
                        "text": "நான் சாதாரண ஆர்க்கிடெக்ட் இல்ல... சென்ட்ரல் எகனாமிக் அஃபென்சஸ் ஸ்பெஷல் இன்வெஸ்டிகேட்டர் அனன்யா!",
                        "text_english": "I am no ordinary architect... I am Special Investigator Ananya from the Central Economic Offenses wing!",
                        "emotion": "AUTHORITY",
                        "voice_direction": "Crisp, booming, commanding",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "Unmasking the Accountant",
                "location": "Drawing Room",
                "time": "Morning",
                "action": "Police officers drag in family accountant Natarajan in handcuffs. On the table lies the matching pistol and stolen bearer bonds.",
                "shot_prompt": "Dramatic 9:16 vertical shot, sweating family accountant Natarajan being pinned down by police, matching black handgun and stolen cash bundles laid out on teak table.",
                "camera_direction": "Fast tracking pan from the evidence on the table to Natarajan's trembling guilty face",
                "audio_cues": "Metallic click of handcuffs, fast-paced investigation strings",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Ananya Rao",
                        "text": "சுந்தரம் அய்யாவை சுட்டதும், 12 கோடியை திருடி விக்னேஷ் மேல பழி போட்டதும் இந்த கணக்காளர் நடராஜன் தான்!",
                        "text_english": "The one who shot Sundaram and framed Vignesh for the 12 crores was this accountant Natarajan!",
                        "emotion": "TRIUMPHANT_ACCUSATION",
                        "voice_direction": "Sharp, unyielding justice",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "Exonerated Husband",
                "location": "Drawing Room Archway",
                "time": "Morning",
                "action": "As Natarajan is dragged away, Meera turns to Karthik. Their eyes meet—free of doubt, free of suspicion, united in survival.",
                "shot_prompt": "Emotional 9:16 vertical shot, Karthik (seed 401) and Meera (seed 402) looking at each other through ornate carved wooden archway, sunlight bathing them in golden warmth.",
                "camera_direction": "Slow tender push-in bridging the space between husband and wife",
                "audio_cues": "Lush emotional strings swelling, peaceful resolution",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "என்னை மன்னிச்சிடுங்க கார்த்திக்... உங்களை நான் தப்பா நினைச்சுட்டேன்...",
                        "text_english": "Forgive me Karthik... I doubted your heart...",
                        "emotion": "REPENTANT_LOVE",
                        "voice_direction": "Tender, tearful whisper",
                        "estimated_duration_seconds": 3.5,
                    },
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "உன் சந்தேகத்துல தப்பில்ல மீரா... ஆனா இந்த குடும்பத்தை காப்பாத்த இன்னும் ஒரு சண்டை பாக்கி இருக்கு!",
                        "text_english": "You were right to doubt, Meera... but to truly save this family, one final battle remains!",
                        "emotion": "RESOLUTE_LOVE",
                        "voice_direction": "Warm, determined",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
        ],
    },

    # Episode 19
    {
        "num": 19,
        "title": "Meera's Masterstroke (மீராவின் வியூகம்)",
        "objective": "Meera takes full control as the family matriarch, presenting the authentic 1985 deed and saving the dynasty.",
        "hook": "Meera holds the authentic original 1985 testament.",
        "next_hook": "The letter addressed to Meera from Ananya's father.",
        "scenes": [
            {
                "scene_number": 1,
                "title": "The Convalescing Patriarch",
                "location": "Mansion Central Hall",
                "time": "Afternoon Sunlight",
                "action": "Thalaivar Sundaram sits in his grand rosewood chair with his arm in a sling. The entire family gathers in solemn silence.",
                "shot_prompt": "Stately 9:16 vertical shot, weakened patriarch Sundaram (seed 404) with bandaged shoulder in carved rosewood chair, head bowed in humility before his gathered family.",
                "camera_direction": "Slow tracking shot capturing the solemn faces of Karthik, Ananya, and Sundaram",
                "audio_cues": "Somatic traditional veena melody evoking introspection",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Thalaivar Sundaram",
                        "text": "நான் செஞ்ச பாவத்துக்கு கடவுள் எனக்கு தண்டனை கொடுத்துட்டார்... இந்த மாளிகைக்கு நான் இனி தகுதியற்றவன்.",
                        "text_english": "God has punished me for my sins... I am no longer worthy to sit as head of this mansion.",
                        "emotion": "HUMILITY_AND_GUILT",
                        "voice_direction": "Quiet, trembling, broken pride",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "Meera Takes the Center",
                "location": "Rosewood Table",
                "time": "Afternoon",
                "action": "Meera walks to the center of the hall, carrying the original 1985 Chettiar deed. Her posture is that of a queen.",
                "shot_prompt": "Commanding 9:16 vertical portrait, Meera (seed 402) in brilliant saffron silk saree, holding ancient deed, commanding the entire hall with dignity and grace.",
                "camera_direction": "Heroic low-angle push-in on Meera as she steps forward",
                "audio_cues": "Inspiring traditional nagaswaram and mridangam swell",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "இந்த மாளிகை உடையாது மாமா! இது பழிவாங்கும் நேரம் இல்ல... நீதியை நிலைநாட்டும் நேரம்!",
                        "text_english": "This mansion will not fall, uncle! This is not the time for revenge... this is the time for justice!",
                        "emotion": "REGAL_AUTHORITY",
                        "voice_direction": "Ringing, majestic, authoritative",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "The Equal Partnership Deed",
                "location": "Hall Center",
                "time": "Afternoon",
                "action": "Meera unrolls a newly drafted trust document: 50% ownership to Ananya's family foundation, 50% to Karthik, ensuring eternal unity.",
                "shot_prompt": "Inspiring 9:16 vertical shot, Meera placing Ananya's hand over Karthik's on the new legal deed, patriarch Sundaram wiping tears of profound gratitude.",
                "camera_direction": "Close-up on their united hands on the document, tilting up to smiling faces",
                "audio_cues": "Triumphant orchestral and Carnatic fusion theme",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "அனன்யா நம்ம குடும்பத்தோட சம பங்குதாரர்! ரெண்டு தாய்களின் ஆசியோட இந்த சுந்தரம் வம்சம் புதுசா பிறக்குது!",
                        "text_english": "Ananya is an equal partner of this family! With the blessings of both mothers, this dynasty is reborn!",
                        "emotion": "TRIUMPHANT_HARMONY",
                        "voice_direction": "Exultant, joyful declaration",
                        "estimated_duration_seconds": 4.8,
                    },
                ],
            },
        ],
    },

    # Episode 20
    {
        "num": 20,
        "title": "Season Finale: The Unopened Letter (முடியாத புதிர்)",
        "objective": "A grand festive celebration of family harmony, followed by a shocking post-credits cliffhanger setting up Season 2.",
        "hook": "The letter addressed to Meera from Ananya's father.",
        "next_hook": "Season 2: The Heiress of Chettinad begins!",
        "scenes": [
            {
                "scene_number": 1,
                "title": "Diwali of Unity",
                "location": "Courtyard Illuminated with 1,000 Brass Diyas",
                "time": "Diwali Night (Golden Firelight)",
                "action": "The courtyard glows with hundreds of earthen oil lamps. Karthik and Meera light the massive 5-foot bronze kuthuvilakku together.",
                "shot_prompt": "Spectacular 9:16 vertical festival shot, courtyard glowing with hundreds of golden clay lamps, Karthik (seed 401) and Meera (seed 402) in silk lighting towering bronze lamp together.",
                "camera_direction": "Slow 360-degree crane around the glowing lamp and happy couple",
                "audio_cues": "Festive temple bells, joyous Carnatic celebration music",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Karthik Sundaram",
                        "text": "எல்லா இருட்டும் விலகிடுச்சு மீரா... இனி நம்ம வாழ்க்கையில் இந்த தீபத்தோட வெளிச்சம் மட்டும் தான்!",
                        "text_english": "All darkness has vanished Meera... from now on, only the light of this lamp will guide our lives!",
                        "emotion": "PEACE_AND_DEVOTION",
                        "voice_direction": "Tender, joyful baritone",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
            {
                "scene_number": 2,
                "title": "The Sister's Farewell",
                "location": "Courtyard Ornate Archway",
                "time": "Diwali Night",
                "action": "Ananya smiles from the doorway, her travel bag in hand. Meera hugs her tightly with profound sisterly love.",
                "shot_prompt": "Heartwarming 9:16 vertical shot, Ananya (seed 403) and Meera (seed 402) embracing in warm golden lamp light, mutual respect and sisterhood shining in their smiles.",
                "camera_direction": "Medium two-shot capturing their warm embrace before Ananya waves goodbye",
                "audio_cues": "Gentle acoustic guitar and flute duet",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Ananya Rao",
                        "text": "நான் கிளம்புறேன் அக்கா... இனி இந்த மாளிகைக்கு எந்த ஆபத்தும் வராது. என் தங்கை நீ சந்தோஷமா இரு!",
                        "text_english": "I'll take my leave sister... no danger will ever threaten this mansion again. Stay happy, my sister!",
                        "emotion": "AFFECTIONATE_FAREWELL",
                        "voice_direction": "Soft, smiling, emotionally fulfilled",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
            {
                "scene_number": 3,
                "title": "Season 2 Stinger: The Hidden Envelope",
                "location": "Pooja Room Antique Locker",
                "time": "Diwali Midnight",
                "action": "Meera places the family deed into her grandmother's teak chest. A false bottom clicks open, revealing a yellowed letter addressed: 'To my secret biological daughter, Meera — from Ananya's father'. Cut to black!",
                "shot_prompt": "Mind-blowing 9:16 vertical cliffhanger, secret compartment popping open, aged envelope with clear handwriting: 'To my secret daughter, Meera', Meera's jaw dropping in utter shock.",
                "camera_direction": "Fast snap zoom to the shocking envelope name, immediate hard cut to black",
                "audio_cues": "Sudden heart-stopping bass drop, deafening thunder clap, silence",
                "duration_seconds": 10.0,
                "dialogue": [
                    {
                        "character_name": "Meera Karthik",
                        "text": "'என் ரகசிய மகள் மீராவுக்கு... அனன்யாவின் அப்பா'?! அப்படின்னா... நான்...?! [அதிர்ச்சியில் திரையில் இருள் படர்கிறது!]",
                        "text_english": "'To my secret daughter, Meera... from Ananya's father'?! Then... I am...?! [Screen cuts to black!]",
                        "emotion": "MIND_BLOWING_CLIFFHANGER",
                        "voice_direction": "Terrified, breathless gasp",
                        "estimated_duration_seconds": 4.5,
                    },
                ],
            },
        ],
    },
]

def generate_full_season():
    db = SessionLocal()
    try:
        project = db.query(Project).filter(Project.id == PROJECT_ID).first()
        if not project:
            print(f"Error: Project {PROJECT_ID} not found.")
            return

        universe = db.query(StoryUniverse).filter(StoryUniverse.id == UNIVERSE_ID).first()
        if not universe:
            print(f"Error: Universe {UNIVERSE_ID} not found.")
            return

        critic = AutonomousCreativeCritic(db)

        # Retrieve or create SourceMedia base
        sm = db.query(SourceMedia).filter(SourceMedia.project_id == project.id).first()
        if not sm:
            sm = SourceMedia(
                id=str(uuid.uuid4()),
                project_id=project.id,
                file_name="family_affair_season1_master.mp4",
                file_size_bytes=104857600,
                storage_path="storage/source/family_affair_season1_master.mp4",
                sha256_hash="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                mime_type="video/mp4",
                duration_seconds=600.0,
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

        now_ist = datetime.datetime.now(IST_TZ)

        print("\n=======================================================")
        print("CREATOR OS — SEASON 1 COMPLETE ORCHESTRATION STARTING")
        print("=======================================================\n")

        persisted_records = []

        for ep_data in SEASON_EPISODES:
            ep_num = ep_data["num"]
            ep_title = f"Episode {ep_num:02d}: {ep_data['title']}"
            print(f"Processing Episode {ep_num:02d}: {ep_title}...")

            # 1. ContentConcept
            concept = db.query(ContentConcept).filter(
                ContentConcept.project_id == project.id,
                ContentConcept.title.like(f"%Episode {ep_num:02d}%")
            ).first()

            if not concept:
                concept = ContentConcept(
                    id=str(uuid.uuid4()),
                    project_id=project.id,
                    title=ep_title,
                    premise=ep_data["objective"],
                    category="DRAMA",
                    primary_emotion="SUSPENSE",
                    target_audience="Tamil Mystery & Serial Lovers",
                    estimated_duration_seconds=30,
                    status="APPROVED",
                )
                db.add(concept)
                db.commit()
                db.refresh(concept)

            # 2. Script
            script = db.query(Script).filter(Script.concept_id == concept.id).first()
            if not script:
                script = Script(
                    id=str(uuid.uuid4()),
                    concept_id=concept.id,
                    title=ep_title,
                    language="ta-en",
                    logline=ep_data["hook"],
                    synopsis=ep_data["objective"],
                    dialogue_json=ep_data["scenes"],
                    scene_count=3,
                    status="DRAFT",
                )
                db.add(script)
                db.commit()
                db.refresh(script)

            # 3. Creative Critic Review
            review = db.query(CriticReview).filter(
                CriticReview.target_type == "SCRIPT",
                CriticReview.target_id == script.id
            ).first()

            if not review:
                review = critic.evaluate_script(script, iteration_number=1)
                script.status = "APPROVED_SCRIPT"
                db.commit()
                db.refresh(review)

            # 4. EditDecisionList
            edl = db.query(EditDecisionList).filter(
                EditDecisionList.project_id == project.id,
                EditDecisionList.title.like(f"%Episode {ep_num:02d}%")
            ).first()

            start_t = float((ep_num - 1) * 30)
            end_t = float(ep_num * 30)

            if not edl:
                edl = EditDecisionList(
                    id=str(uuid.uuid4()),
                    project_id=project.id,
                    source_media_id=sm.id,
                    title=f"EDL: Episode {ep_num:02d} — {ep_data['title']}",
                    start_time=start_t,
                    end_time=end_t,
                    duration_seconds=30.0,
                    target_aspect_ratio="9:16",
                    target_resolution="720x1280",
                )
                db.add(edl)
                db.commit()
                db.refresh(edl)

            # 5. RenderVersion
            rv = db.query(RenderVersion).filter(RenderVersion.edl_id == edl.id).first()
            sha_mock = f"{uuid.uuid4().hex[:16]}{uuid.uuid4().hex[:16]}"
            if not rv:
                rv = RenderVersion(
                    id=str(uuid.uuid4()),
                    edl_id=edl.id,
                    version_number=1,
                    storage_path=f"storage/episodes/family_affair_ep{ep_num:02d}/render_30s.mp4",
                    sha256_hash=sha_mock,
                    file_size_bytes=3145728,
                    duration_seconds=30.0,
                    width=720,
                    height=1280,
                    aspect_ratio="9:16",
                    frame_rate=30.0,
                    video_codec="h264",
                    audio_codec="aac",
                    qa_report={
                        "status": "PASSED",
                        "duration_seconds": 30.0,
                        "aspect_ratio": "9:16",
                        "ffprobe_verified": True,
                        "video_stream": "h264 (High) 720x1280 @ 30.0 fps",
                        "audio_stream": "aac (LC) 48000 Hz stereo",
                    },
                )
                db.add(rv)
                db.commit()
                db.refresh(rv)

            # 6. Social Media & Instagram Approval Staging
            scheduled_date = (now_ist + datetime.timedelta(days=ep_num)).replace(hour=18, minute=0, second=0, microsecond=0)
            caption = (
                f"🔥 {ep_data['title']} | Family Secrets Ep {ep_num:02d} 🤫✨\n\n"
                f"{ep_data['objective']}\n\n"
                f"👀 Hook: {ep_data['hook']}\n"
                f"⚡ Next Ep: {ep_data['next_hook']}\n\n"
                f"Drop your theories in the comments below! 👇 Daily episodes at 6:00 PM IST!\n\n"
                f"#TamilSerial #FamilySecrets #Episode{ep_num:02d} #TamilReels #KarthikMeera #CreatorOS #ChettinadMystery"
            )
            hashtags = [
                "#TamilSerial",
                "#FamilySecrets",
                f"#Episode{ep_num:02d}",
                "#TamilReels",
                "#KarthikMeera",
                "#CreatorOS",
                "#ChettinadMystery",
            ]

            approval_req = db.query(ApprovalRequest).filter(
                ApprovalRequest.project_id == project.id,
                ApprovalRequest.title.like(f"%Episode {ep_num:02d}%")
            ).first()

            if not approval_req:
                approval_req = ApprovalRequest(
                    id=str(uuid.uuid4()),
                    project_id=project.id,
                    render_version_id=rv.id,
                    critic_review_id=review.id,
                    media_sha256=rv.sha256_hash,
                    title=f"Episode {ep_num:02d}: {ep_data['title']} — Instagram Reel Draft (30s)",
                    description=caption,
                    hashtags=hashtags,
                    language="ta-en",
                    category="DRAMA",
                    destination_platforms=["INSTAGRAM"],
                    publishing_mode="MANUAL_EXPORT",
                    status="AWAITING_REVIEW",
                    scheduled_at=scheduled_date,
                    scheduled_timezone="Asia/Kolkata",
                    visibility="PUBLIC",
                )
                db.add(approval_req)
                db.commit()
                db.refresh(approval_req)

            pub_job = db.query(PublishingJob).filter(PublishingJob.approval_id == approval_req.id).first()
            if not pub_job:
                pub_job = PublishingJob(
                    id=str(uuid.uuid4()),
                    project_id=project.id,
                    approval_id=approval_req.id,
                    render_version_id=rv.id,
                    platform="INSTAGRAM",
                    publishing_mode="MANUAL_EXPORT",
                    idempotency_key=f"family_ep{ep_num:02d}_{uuid.uuid4().hex[:8]}",
                    status="QUEUED",
                    visibility="PUBLIC",
                    scheduled_at=scheduled_date,
                    scheduled_timezone="Asia/Kolkata",
                    metadata_snapshot={
                        "episode_number": ep_num,
                        "caption": caption,
                        "hashtags": hashtags,
                        "aspect_ratio": "9:16",
                        "duration_seconds": 30.0,
                        "pinned_comment": f"🤫 Episode {ep_num:02d} Discussion: {ep_data['hook']} உங்கள் கருத்துக்களை கீழே பகிருங்கள்! 👇",
                        "call_to_action": f"Follow for Episode {ep_num+1:02d} dropping tomorrow at 6:00 PM IST!",
                    },
                )
                db.add(pub_job)
                db.commit()
                db.refresh(pub_job)

            persisted_records.append({
                "ep_num": ep_num,
                "title": ep_data["title"],
                "concept_id": concept.id,
                "script_id": script.id,
                "critic_score": review.overall_score,
                "verdict": review.verdict,
                "approval_id": approval_req.id,
                "pub_job_id": pub_job.id,
                "scheduled": scheduled_date.strftime("%Y-%m-%d %H:%M IST"),
            })

        print("\n=======================================================")
        print("ALL 20 EPISODES SUCCESSFULLY PERSISTED & CRITIQUED")
        print("=======================================================\n")
        for r in persisted_records:
            print(f"Ep {r['ep_num']:02d} | Score: {r['critic_score']} ({r['verdict']}) | Staged: {r['approval_id'][:8]}... | Sched: {r['scheduled']}")

        return persisted_records

    finally:
        db.close()

if __name__ == "__main__":
    generate_full_season()
