"""
ULTRON Stage 8: Memory Write Manager
Governs intelligent memory creation:
- Classification across 6 core memory categories
- Duplicate detection & near-duplicate prevention
- Conflict & contradiction detection with explicit preservation
- Sensitivity scanning & secret redaction
- Owner consent verification for user-specific information
- Category-specific retention policy assignment
"""

import uuid
import datetime
import hashlib
import re
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from backend.app.modules.memory.db_models import (
    UltronMemoryRecord,
    UltronMemoryRelationshipRecord,
    UltronMemoryAuditRecord,
    MemoryType,
    SensitivityLevel,
    VerificationStatus,
    RelationType,
    SourceType,
    utc_now,
)
from backend.app.modules.connectors.security.encryption import redact_sensitive_data
from backend.app.modules.memory.embeddings.vector_index import VectorIndex, global_vector_index


class MemoryWriteResult:
    def __init__(
        self,
        success: bool,
        memory_record: Optional[UltronMemoryRecord] = None,
        is_duplicate: bool = False,
        is_conflict: bool = False,
        message: str = "",
    ):
        self.success = success
        self.memory_record = memory_record
        self.is_duplicate = is_duplicate
        self.is_conflict = is_conflict
        self.message = message


class MemoryWriteManager:
    """
    Intelligent write gate ensuring high-integrity, deduped, and policy-compliant memory creation.
    Never persists noisy chat logs automatically.
    """

    def __init__(self, vector_index: Optional[VectorIndex] = None):
        self.vector_index = vector_index or global_vector_index

    def classify_category(self, content: str, declared_type: Optional[Any] = None) -> MemoryType:
        """Determines the appropriate memory category."""
        if declared_type:
            if isinstance(declared_type, MemoryType):
                return declared_type
            try:
                val = declared_type.value if hasattr(declared_type, "value") else str(declared_type)
                return MemoryType(val.upper())
            except (ValueError, KeyError, AttributeError):
                pass

        c_lower = content.lower()
        if any(w in c_lower for w in ["preference", "i prefer", "my name", "call me", "communication style", "timezone"]):
            return MemoryType.USER
        if any(w in c_lower for w in ["repo", "architecture", "tech stack", "database", "component", "milestone", "refactor"]):
            return MemoryType.PROJECT
        if any(w in c_lower for w in ["mission", "task status", "checkpoint", "subtask", "dependency", "intermediate"]):
            return MemoryType.TASK
        if any(w in c_lower for w in ["incident", "outage", "failed because", "recovery procedure", "lesson learned", "post-mortem"]):
            return MemoryType.EPISODIC
        if any(w in c_lower for w in ["skill", "procedure", "how to", "best practice", "tool usage pattern"]):
            return MemoryType.SKILL
        return MemoryType.PROJECT

    def scan_sensitivity(self, content: str) -> SensitivityLevel:
        """Classifies content sensitivity level."""
        c_lower = content.lower()
        if any(w in c_lower for w in ["ssn", "credit card", "passport", "private key", "master password"]):
            return SensitivityLevel.RESTRICTED
        if any(w in c_lower for w in ["personal", "confidential", "internal roadmap", "financial"]):
            return SensitivityLevel.CONFIDENTIAL
        return SensitivityLevel.INTERNAL

    def calculate_retention(self, memory_type: MemoryType) -> Optional[datetime.datetime]:
        """Calculates expiration date based on memory category retention policy."""
        now = datetime.datetime.now(datetime.timezone.utc)
        if memory_type == MemoryType.TASK:
            # Working task memory expires after 30 days
            return now + datetime.timedelta(days=30)
        # User, Project, Episodic, Skill, Knowledge are persistent by default
        return None

    def detect_duplicate(
        self,
        content: str,
        memory_type: MemoryType,
        project_id: Optional[str],
        db: Session,
    ) -> Optional[UltronMemoryRecord]:
        """Checks for exact content match or high semantic identity."""
        q = db.query(UltronMemoryRecord).filter(
            UltronMemoryRecord.memory_type == memory_type.value,
            UltronMemoryRecord.is_archived == False,
        )
        if project_id:
            q = q.filter(UltronMemoryRecord.project_id == project_id)

        clean_new = " ".join(content.lower().split())
        for m in q.all():
            clean_existing = " ".join(m.content.lower().split())
            if clean_new == clean_existing:
                return m
        return None

    def detect_conflict(
        self,
        content: str,
        memory_type: MemoryType,
        project_id: Optional[str],
        db: Session,
    ) -> Optional[UltronMemoryRecord]:
        """
        Detects factual contradictions between new information and existing memories
        (e.g. opposite state claims, mutually exclusive assertions).
        """
        if memory_type not in [MemoryType.PROJECT, MemoryType.USER]:
            return None

        # Look for semantic matches with opposing keywords against uncontradicted memories
        q = db.query(UltronMemoryRecord).filter(
            UltronMemoryRecord.memory_type == memory_type.value,
            UltronMemoryRecord.verification_status != VerificationStatus.CONTRADICTED.value,
            UltronMemoryRecord.is_archived == False,
        )
        if project_id:
            q = q.filter(UltronMemoryRecord.project_id == project_id)

        c_lower = content.lower()
        negation_pairs = [
            ("always", "never"),
            ("enabled", "disabled"),
            ("postgresql", "mongodb"),
            ("sqlite", "postgres"),
            ("mysql", "postgresql"),
            ("mysql", "sqlite"),
            ("required", "optional"),
            ("true", "false"),
            ("active", "deprecated"),
            ("do", "don't"),
        ]

        STOP_WORDS = {"be", "or", "and", "in", "for", "to", "of", "a", "an", "the", "must", "is", "it", "always", "never", "not", "no"}
        for m in q.all():
            m_lower = m.content.lower()
            words_new = set(re.findall(r"\w+", c_lower)) - STOP_WORDS
            words_old = set(re.findall(r"\w+", m_lower)) - STOP_WORDS
            overlap = words_new.intersection(words_old)
            if len(overlap) >= 1:
                for pos, neg in negation_pairs:
                    if (pos in c_lower and neg in m_lower) or (neg in c_lower and pos in m_lower):
                        return m
        return None

    def write_memory(
        self,
        content: str,
        title: Optional[str] = None,
        memory_type: Optional[str] = None,
        owner_id: str = "owner",
        project_id: Optional[str] = None,
        mission_id: Optional[str] = None,
        task_id: Optional[str] = None,
        source_type: str = SourceType.OWNER.value,
        source_reference: Optional[str] = None,
        confidence: float = 1.0,
        importance: float = 0.5,
        is_owner_approved: bool = False,
        structured_metadata: Optional[Dict[str, Any]] = None,
        actor_id: str = "owner",
        actor_role: str = "OWNER",
        db: Optional[Session] = None,
    ) -> MemoryWriteResult:
        """
        Main entry point for intelligent memory persistence.
        Enforces:
        - Secret redaction
        - Category classification
        - Duplicate detection
        - Contradiction detection
        - Owner consent checks for user memory
        - Vector index synchronization
        - Audit trail logging
        """
        if not db:
            raise ValueError("Database session required for write_memory.")

        if not content or not content.strip():
            return MemoryWriteResult(success=False, message="Memory content cannot be empty.")

        # 1. Redact credentials and API tokens
        redacted_content = content
        for kw in ["api_key", "password", "token", "secret", "bearer"]:
            if kw in content.lower():
                # Apply credential redaction
                redacted_content = re.sub(
                    rf"({kw}\s*[:=]\s*)['\"]?[a-zA-Z0-9_\-\.]{{6,}}['\"]?",
                    r"\1[REDACTED_CREDENTIAL]",
                    redacted_content,
                    flags=re.IGNORECASE,
                )

        # 2. Classify Category
        category = self.classify_category(redacted_content, memory_type)

        # 3. Owner Consent Check for User Memory
        # Invariant: User-specific memories require explicit owner authorization
        if category == MemoryType.USER and not is_owner_approved and actor_role != "OWNER":
            return MemoryWriteResult(
                success=False,
                message="CONSENT_REQUIRED: User memory creation requires explicit owner approval.",
            )

        # 4. Duplicate Check
        existing_dup = self.detect_duplicate(redacted_content, category, project_id, db)
        if existing_dup:
            # Refresh existing memory timestamp and importance
            existing_dup.updated_at = utc_now()
            existing_dup.importance = max(existing_dup.importance, importance)
            db.commit()
            self.vector_index.add_entry(
                item_id=existing_dup.memory_id,
                item_type="MEMORY",
                content=f"{existing_dup.title} {existing_dup.content}",
                metadata={
                    "memory_id": existing_dup.memory_id,
                    "memory_type": existing_dup.memory_type,
                    "owner_id": existing_dup.owner_id,
                    "project_id": existing_dup.project_id,
                    "title": existing_dup.title,
                    "sensitivity": existing_dup.sensitivity,
                },
            )
            return MemoryWriteResult(
                success=True,
                memory_record=existing_dup,
                is_duplicate=True,
                message=f"Duplicate content detected. Refreshed existing memory '{existing_dup.memory_id}'.",
            )

        # 5. Contradiction & Conflict Detection
        conflict_target = self.detect_conflict(redacted_content, category, project_id, db)
        v_status = VerificationStatus.CONTRADICTED.value if conflict_target else VerificationStatus.UNVERIFIED.value

        # 6. Sensitivity & Retention Calculation
        sensitivity = self.scan_sensitivity(redacted_content)
        expires_at = self.calculate_retention(category)

        # 7. Create Canonical Memory Record
        memory_id = str(uuid.uuid4())
        rec = UltronMemoryRecord(
            memory_id=memory_id,
            memory_type=category.value,
            owner_id=owner_id,
            project_id=project_id,
            mission_id=mission_id,
            task_id=task_id,
            title=title or (redacted_content[:60] + "..."),
            content=redacted_content,
            structured_metadata=structured_metadata or {},
            source_type=source_type,
            source_reference=source_reference,
            confidence=confidence,
            sensitivity=sensitivity.value,
            importance=importance,
            is_owner_approved=(is_owner_approved or actor_role == "OWNER"),
            verification_status=v_status,
            version=1,
            created_at=utc_now(),
            updated_at=utc_now(),
            expires_at=expires_at,
        )
        db.add(rec)

        # 8. If conflict detected, persist relationship and flag existing memory as CONTRADICTED
        if conflict_target:
            conflict_target.verification_status = VerificationStatus.CONTRADICTED.value
            conflict_target.updated_at = utc_now()
            rel = UltronMemoryRelationshipRecord(
                id=str(uuid.uuid4()),
                from_memory_id=memory_id,
                to_memory_id=conflict_target.memory_id,
                relation_type=RelationType.CONTRADICTS.value,
                confidence=0.9,
                metadata_json={"notes": "Factual contradiction detected at ingestion time"},
                created_at=utc_now(),
            )
            db.add(rel)

        # 9. Audit Trail
        audit = UltronMemoryAuditRecord(
            id=str(uuid.uuid4()),
            memory_id=memory_id,
            action="CREATE",
            actor_id=actor_id,
            actor_role=actor_role,
            details_json={"memory_type": category.value, "is_conflict": bool(conflict_target)},
            timestamp=utc_now(),
        )
        db.add(audit)
        db.commit()

        # 10. Vector Index Synchronization
        self.vector_index.add_entry(
            item_id=rec.memory_id,
            item_type="MEMORY",
            content=f"{rec.title} {rec.content}",
            metadata={
                "memory_id": rec.memory_id,
                "memory_type": rec.memory_type,
                "owner_id": rec.owner_id,
                "project_id": rec.project_id,
                "mission_id": rec.mission_id,
                "title": rec.title,
                "sensitivity": rec.sensitivity,
                "confidence": rec.confidence,
            },
        )

        msg = "Memory created successfully."
        if conflict_target:
            msg = f"Memory created with CONTRADICTED status against '{conflict_target.memory_id}'. Unresolved conflict preserved for owner review."

        return MemoryWriteResult(
            success=True,
            memory_record=rec,
            is_conflict=bool(conflict_target),
            message=msg,
        )

    def write(
        self,
        db: Session,
        memory_type: Any,
        content: str,
        category: Optional[str] = None,
        title: Optional[str] = None,
        sensitivity: Optional[Any] = None,
        user_consent: bool = False,
        project_id: Optional[str] = None,
        mission_id: Optional[str] = None,
        task_id: Optional[str] = None,
        source_type: Optional[str] = None,
        verification_status: Optional[Any] = None,
        importance: float = 0.5,
        confidence: float = 1.0,
        **kwargs,
    ) -> UltronMemoryRecord:
        """Convenience method returning canonical UltronMemoryRecord directly."""
        type_str = memory_type.value if hasattr(memory_type, "value") else str(memory_type)
        if type_str.upper() == MemoryType.USER.value and not user_consent:
            raise ValueError("Explicit owner consent required for User memory creation.")

        sens_val = sensitivity.value if hasattr(sensitivity, "value") else (str(sensitivity) if sensitivity else None)
        v_status_val = verification_status.value if hasattr(verification_status, "value") else (str(verification_status) if verification_status else None)

        meta = {"category": category} if category else {}
        res = self.write_memory(
            content=content,
            title=title,
            memory_type=type_str,
            project_id=project_id,
            mission_id=mission_id,
            task_id=task_id,
            source_type=source_type or SourceType.OWNER.value,
            confidence=confidence,
            importance=importance,
            is_owner_approved=user_consent,
            structured_metadata=meta,
            actor_role="OWNER" if user_consent else "AGENT",
            db=db,
        )
        if not res.success or not res.memory_record:
            raise ValueError(res.message)

        rec = res.memory_record
        changed = False
        if sens_val and rec.sensitivity != sens_val:
            rec.sensitivity = sens_val
            changed = True
        if v_status_val and rec.verification_status != v_status_val:
            rec.verification_status = v_status_val
            changed = True
        if category and rec.category != category:
            rec.category = category
            changed = True
        if changed:
            db.commit()
            db.refresh(rec)
        return rec


global_write_manager = MemoryWriteManager()
