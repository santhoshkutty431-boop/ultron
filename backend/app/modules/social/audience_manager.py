"""
CREATOR OS — Audience Manager (Priority 3 Autopilot)
Manages cross-platform audience interactions (comments, DMs, mentions).
Provides intelligent categorization, language detection (Tamil, English, Tanglish),
sentiment analysis, strict sensitive escalation safety gates,
and humanized contextual reply generation.
"""

import datetime
import re
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.db.models import AudienceInteraction, utc_now

TAMIL_UNICODE_PATTERN = re.compile(r"[\u0B80-\u0BFF]")

SENSITIVE_TRIGGERS = [
    r"\b(sue|lawsuit|lawyer|legal|court|police|fir|complaint|defamation)\b",
    r"\b(fraud|scam|cheated|cheat|money\s+gone|refund|payment\s+failed|chargeback)\b",
    r"\b(stole\s+my|stole\s+from|you\s+stole)\b",
    r"\b(kill|die|murder|threat|abuse|harass|doxx|harm)\b",
    r"\b(sponsor|sponsorship|collab|collaboration|partnership|business\s+proposal|brand\s+deal|invest)\b",
    r"\b(call\s+me|whatsapp|ph:\s*\d+|\+91[\d\s-]{10,})\b",
    r"\b(doctor|medical|suicide|emergency)\b",
]

SPAM_TRIGGERS = [
    r"\b(follow\s+back|f4f|check\s+my\s+bio|crypto|bitcoin|forex|telegram\s*@|free\s+followers)\b",
    r"(bit\.ly|t\.me|wa\.me|goo\.gl)",
]

QUESTION_TRIGGERS = [
    r"\?",
    r"\b(why|when|where|how|who|what|epdi|eppo|enga|yaaru|enna|solranga)\b",
    r"\b(next\s+episode|release\s+date|part\s*2|part\s*\d+)\b",
]

COMPLIMENT_TRIGGERS = [
    r"\b(super|awesome|fantastic|mass|vera\s+level|thara\s+local|love\s+this|great\s+job|mindblowing|semma|azhagu)\b",
    r"\b(brilliant|masterpiece|best\s+reel|so\s+good|fav|favourite)\b",
    r"[🔥❤️👏✨🎉😍🙌]",
]

CRITICISM_TRIGGERS = [
    r"\b(bad|boring|worst|slow|waste|not\s+good|disappointing|cringe|mokkai|kevalam)\b",
    r"[👎🤮😡]",
]


class AudienceManager:
    """Intelligent audience interaction processor, sentiment classifier, and reply generator."""

    def __init__(self, db: Optional[Session] = None):
        self.db = db

    @staticmethod
    def detect_language(text: str) -> str:
        """Detects whether text is pure Tamil (ta), English (en), or mixed Tanglish (ta-en)."""
        has_tamil = bool(TAMIL_UNICODE_PATTERN.search(text))
        has_latin = bool(re.search(r"[a-zA-Z]", text))
        lower = text.lower()
        tanglish_markers = [
            "romba", "nalla", "irukku", "vera", "level", "semma", "epdi", "eppo", "enga",
            "kadhai", "solra", "thatha", "kaviya", "mani", "vaanga", "machi", "thala",
            "mokkai", "kevalam", "parunga", "super-ah", "mass-ah", "therikkuthu"
        ]
        has_tanglish_word = any(w in lower for w in tanglish_markers)

        if has_tamil and has_latin:
            return "ta-en"
        elif has_tamil:
            return "ta"
        elif has_tanglish_word:
            return "ta-en"
        elif has_latin:
            return "en"
        return "ta-en"

    @staticmethod
    def classify_interaction(text: str) -> Dict[str, Any]:
        """
        Classifies incoming text:
        - Category: SENSITIVE, BUSINESS, SPAM, QUESTION, COMPLIMENT, CRITICISM, FEEDBACK
        - Sentiment: POSITIVE, NEUTRAL, NEGATIVE
        - Escalation necessity and reason
        """
        lower = text.lower()

        # Check sensitive triggers first (highest priority)
        for trigger in SENSITIVE_TRIGGERS:
            if re.search(trigger, lower):
                # Distinguish business/collab inquiries
                if re.search(r"\b(sponsor|collab|collaboration|partnership|business|brand)\b", lower):
                    return {
                        "category": "BUSINESS",
                        "sentiment": "NEUTRAL",
                        "requires_escalation": True,
                        "escalation_reason": "Commercial brand proposal or partnership inquiry requires owner personal review.",
                    }
                return {
                    "category": "SENSITIVE",
                    "sentiment": "NEGATIVE" if any(w in lower for w in ["sue", "legal", "stole", "police", "fraud"]) else "NEUTRAL",
                    "requires_escalation": True,
                    "escalation_reason": "Potential legal, payment, safety, or sensitive grievance flagged for direct creator attention.",
                }

        # Check spam
        for trigger in SPAM_TRIGGERS:
            if re.search(trigger, lower):
                return {
                    "category": "SPAM",
                    "sentiment": "NEUTRAL",
                    "requires_escalation": False,
                    "escalation_reason": None,
                }

        # Check questions
        for trigger in QUESTION_TRIGGERS:
            if re.search(trigger, lower):
                sentiment = "POSITIVE" if any(w in lower for w in ["love", "super", "eager", "waiting"]) else "NEUTRAL"
                return {
                    "category": "QUESTION",
                    "sentiment": sentiment,
                    "requires_escalation": False,
                    "escalation_reason": None,
                }

        # Check criticism / negative feedback
        for trigger in CRITICISM_TRIGGERS:
            if re.search(trigger, lower):
                return {
                    "category": "CRITICISM",
                    "sentiment": "NEGATIVE",
                    "requires_escalation": False,
                    "escalation_reason": None,
                }

        # Check compliments
        for trigger in COMPLIMENT_TRIGGERS:
            if re.search(trigger, lower):
                return {
                    "category": "COMPLIMENT",
                    "sentiment": "POSITIVE",
                    "requires_escalation": False,
                    "escalation_reason": None,
                }

        # Default feedback / general
        return {
            "category": "FEEDBACK",
            "sentiment": "NEUTRAL",
            "requires_escalation": False,
            "escalation_reason": None,
        }

    @classmethod
    def generate_humanized_reply(
        cls,
        category: str,
        language: str,
        sentiment: str,
        content_text: str,
        author_username: str = "Friend",
    ) -> str:
        """
        Synthesizes a warm, non-robotic, contextual response matching the creator's voice
        and the audience member's language (Tamil, Tanglish, English).
        Avoids robotic clichés like 'As an AI model...'.
        """
        # If sensitive or business, craft an attentive acknowledgment directing to official DM/review
        if category == "SENSITIVE":
            if language == "ta":
                return "வணக்கம், உங்கள் கருத்தை கவனித்தோம். தயவுசெய்து உங்கள் விவரங்களை நேரடி செய்தியில் (DM) பகிருங்கள்; உடனடியாக சரிபார்க்கிறோம்."
            elif language == "ta-en":
                return "Hi! Unga issue-ah note pannitom. Please share more details in DM, direct-ah resolve panrom!"
            else:
                return "Thank you for bringing this to our attention. Please DM us your details so our team can resolve this directly for you."

        if category == "BUSINESS":
            if language == "ta-en":
                return f"Thanks for reaching out @{author_username}! Please drop your proposal over DM or via our official email in bio."
            elif language == "ta":
                return f"தொடர்பு கொண்டதற்கு நன்றி @{author_username}! உங்கள் வணிக முன்மொழிவை பயோவில் உள்ள மின்னஞ்சலில் பகிருங்கள்."
            else:
                return f"Thanks for your interest @{author_username}! Please share your collaboration deck via the email in our bio."

        if category == "SPAM":
            return ""

        if category == "COMPLIMENT":
            if language == "ta":
                return f"மிக்க நன்றி @{author_username}! உங்கள் ஆதரவு எங்களுக்கு மிகப்பெரிய உற்சாகம்! ❤️✨"
            elif language == "ta-en":
                return f"Romba thanks @{author_username}! Unga support thaan engalukku big boost. Next episode innum thrilling-ah irukkum! 🔥🙌"
            else:
                return f"Thank you so much @{author_username}! Really means the world to the team. Stay tuned for what's coming next! ✨🎬"

        if category == "QUESTION":
            lower = content_text.lower()
            if "next episode" in lower or "eppo" in lower or "when" in lower or "part" in lower:
                if language == "ta":
                    return "அடுத்த எபிசோட் மிக விரைவில் தயாராகிறது! சஸ்பென்ஸ் இன்னும் அதிகமாக இருக்கும், காத்திருங்கள்! 🕵️‍♂️✨"
                elif language == "ta-en":
                    return "Next episode work semma fast-ah poitu irukku! Kaviya & Mani oda clue reveal romba surprise-ah irukkum, stay tuned! 🥭🔍"
                else:
                    return "The next episode is dropping very soon! Keep your eyes peeled for the clue reveal! 🔍✨"
            else:
                if language == "ta-en":
                    return f"Great question @{author_username}! Story-la innum neraya secrets irukku, keep following each episode! 💡"
                elif language == "ta":
                    return f"நல்ல கேள்வி @{author_username}! கதையில் பல புதிர்கள் மறைந்துள்ளன, தொடர்ந்து பாருங்கள்! 💡"
                else:
                    return f"Great observation @{author_username}! All secrets will unravel as the investigation continues! 💡"

        if category == "CRITICISM":
            if language == "ta":
                return f"உங்கள் நேர்மையான கருத்துக்கு நன்றி @{author_username}. அடுத்த எபிசோடில் இதை நிச்சயம் சரிசெய்கிறோம்!"
            elif language == "ta-en":
                return f"Thanks for the honest feedback @{author_username}. Noted! Will definitely make the pacing and scenes much better in the next one! 🙏"
            else:
                return f"Thank you for the candid feedback @{author_username}! We take notes on every comment and will refine the next episode. 🙏"

        # General feedback
        if language == "ta":
            return f"உங்கள் கருத்துக்கு நன்றி @{author_username}! தொடர்ந்து ஆதரவு தாருங்கள்!"
        elif language == "ta-en":
            return f"Thank you @{author_username}! Continuous support thaan motivation!"
        return f"Thank you @{author_username}! We appreciate your perspective and support!"

    def ingest_interaction(
        self,
        content_text: str,
        author_username: str,
        user_id: Optional[str] = None,
        platform: str = "INSTAGRAM",
        interaction_type: str = "COMMENT",
        remote_item_id: Optional[str] = None,
        publishing_job_id: Optional[str] = None,
        social_account_id: Optional[str] = None,
    ) -> AudienceInteraction:
        """
        Persists an incoming comment or message, applies classification and language detection,
        evaluates safety escalation triggers, and generates a candidate reply.
        """
        if not self.db:
            raise ValueError("AudienceManager requires an active database session for ingestion.")

        if not user_id:
            from backend.app.db.models import User
            first_user = self.db.query(User).first()
            user_id = first_user.id if first_user else None

        language = self.detect_language(content_text)
        analysis = self.classify_interaction(content_text)
        category = analysis["category"]
        sentiment = analysis["sentiment"]
        requires_escalation = analysis["requires_escalation"]
        escalation_reason = analysis["escalation_reason"]

        suggested_reply = self.generate_humanized_reply(
            category=category,
            language=language,
            sentiment=sentiment,
            content_text=content_text,
            author_username=author_username,
        )

        initial_status = "ESCALATED" if requires_escalation else "PENDING_REVIEW"

        interaction = AudienceInteraction(
            user_id=user_id,
            social_account_id=social_account_id,
            publishing_job_id=publishing_job_id,
            platform=platform.upper(),
            interaction_type=interaction_type.upper(),
            remote_item_id=remote_item_id,
            author_username=author_username,
            content_text=content_text,
            language=language,
            category=category,
            sentiment=sentiment,
            requires_escalation=requires_escalation,
            escalation_reason=escalation_reason,
            suggested_reply=suggested_reply,
            status=initial_status,
        )
        self.db.add(interaction)
        self.db.commit()
        self.db.refresh(interaction)
        return interaction

    def list_interactions(
        self,
        user_id: Optional[str] = None,
        status: Optional[str] = None,
        category: Optional[str] = None,
        requires_escalation: Optional[bool] = None,
        limit: int = 50,
    ) -> List[AudienceInteraction]:
        """Lists audience interactions with flexible filtering."""
        if not self.db:
            return []

        query = self.db.query(AudienceInteraction)
        if user_id:
            query = query.filter(AudienceInteraction.user_id == user_id)
        if status:
            query = query.filter(AudienceInteraction.status == status.upper())
        if category:
            query = query.filter(AudienceInteraction.category == category.upper())
        if requires_escalation is not None:
            query = query.filter(AudienceInteraction.requires_escalation == requires_escalation)

        return query.order_by(AudienceInteraction.created_at.desc()).limit(limit).all()

    def reply_to_interaction(
        self,
        interaction_id: str,
        reply_text: str,
        actor_role: str = "OWNER",
    ) -> AudienceInteraction:
        """
        Dispatches an approved reply to the audience interaction.
        Enforces Section 20 protection: escalated items require explicit owner approval.
        """
        if not self.db:
            raise ValueError("AudienceManager requires an active database session to reply.")

        interaction = self.db.query(AudienceInteraction).filter(AudienceInteraction.id == interaction_id).first()
        if not interaction:
            raise ValueError(f"AudienceInteraction '{interaction_id}' not found.")

        if interaction.requires_escalation and actor_role != "OWNER":
            raise PermissionError("Escalated interactions can only be approved and replied to by the project OWNER.")

        interaction.sent_reply = reply_text
        interaction.sent_reply_at = utc_now()
        interaction.status = "RESOLVED"
        self.db.commit()
        self.db.refresh(interaction)
        return interaction
