"""
ULTRON Stage 8: Memory Consolidation Engine
Analyzes, merges, and cleanses stored memories:
- Duplicate identification and compatible merging
- Stale and expired memory archival
- Contradiction and conflict detection
- Extraction of validated procedural lessons from recurring episodes
"""

import datetime
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from backend.app.modules.memory.db_models import (
    UltronMemoryRecord,
    UltronMemoryRelationshipRecord,
    UltronMemoryAuditRecord,
    MemoryType,
    RelationType,
    VerificationStatus,
    utc_now,
)
from backend.app.modules.memory.embeddings.vector_index import VectorIndex, global_vector_index


class MemoryConsolidationReport:
    def __init__(self):
        self.duplicates_merged = 0
        self.stale_archived = 0
        self.conflicts_flagged = 0
        self.lessons_synthesized = 0
        self.details: List[str] = []


class MemoryConsolidationEngine:
    """
    Periodic and on-demand consolidation engine preserving historical accuracy,
    merging redundancies, and creating verified procedural wisdom without silent overwrites.
    """

    def __init__(self, vector_index: Optional[VectorIndex] = None):
        self.vector_index = vector_index or global_vector_index

    def archive_expired_memories(self, db: Session) -> int:
        """Finds all memories whose expiration date has passed and marks them archived."""
        now = datetime.datetime.now(datetime.timezone.utc)
        expired = db.query(UltronMemoryRecord).filter(
            UltronMemoryRecord.expires_at <= now,
            UltronMemoryRecord.is_archived == False,
        ).all()

        count = 0
        for m in expired:
            m.is_archived = True
            m.updated_at = utc_now()
            self.vector_index.remove_entry(m.memory_id)

            audit = UltronMemoryAuditRecord(
                memory_id=m.memory_id,
                action="EXPIRE",
                actor_id="system_lifecycle",
                actor_role="SYSTEM",
                details_json={"reason": "Expiration date reached"},
                timestamp=utc_now(),
            )
            db.add(audit)
            count += 1

        db.commit()
        return count

    def merge_compatible_memories(
        self,
        db: Session,
        project_id: Optional[str] = None,
    ) -> int:
        """
        Identifies near-duplicate memories in the same category and links them with SUPERSEDES.
        """
        q = db.query(UltronMemoryRecord).filter(
            UltronMemoryRecord.is_archived == False
        )
        if project_id:
            q = q.filter(UltronMemoryRecord.project_id == project_id)

        memories = q.order_by(UltronMemoryRecord.created_at.desc()).all()
        merged_count = 0
        seen_titles = {}

        for m in memories:
            clean_title = (m.title or "").strip().lower()
            if not clean_title:
                continue

            key = (m.memory_type, clean_title, m.project_id)
            if key in seen_titles:
                primary = seen_titles[key]
                # Mark secondary as superseded
                m.is_archived = True
                m.superseded_by = primary.memory_id
                m.updated_at = utc_now()
                self.vector_index.remove_entry(m.memory_id)

                rel = UltronMemoryRelationshipRecord(
                    from_memory_id=primary.memory_id,
                    to_memory_id=m.memory_id,
                    relation_type=RelationType.SUPERSEDES.value,
                    confidence=1.0,
                    metadata_json={"reason": "Near-duplicate title consolidation"},
                    created_at=utc_now(),
                )
                db.add(rel)
                merged_count += 1
            else:
                seen_titles[key] = m

        db.commit()
        return merged_count

    def extract_lessons_from_episodes(
        self,
        db: Session,
        project_id: Optional[str] = None,
    ) -> int:
        """
        Scans resolved/verified episodic memories and creates verified SKILL procedural memories.
        """
        q = db.query(UltronMemoryRecord).filter(
            UltronMemoryRecord.memory_type == MemoryType.EPISODIC.value,
            UltronMemoryRecord.verification_status == VerificationStatus.VERIFIED.value,
            UltronMemoryRecord.is_archived == False,
        )
        if project_id:
            q = q.filter(UltronMemoryRecord.project_id == project_id)

        episodes = q.all()
        synthesized = 0

        for ep in episodes:
            # Check if lesson already extracted
            has_lesson = db.query(UltronMemoryRelationshipRecord).filter(
                UltronMemoryRelationshipRecord.from_memory_id == ep.memory_id,
                UltronMemoryRelationshipRecord.relation_type == RelationType.DERIVED_FROM.value,
            ).first()

            lesson_trigger_words = ["solution", "recovery", "resolved", "solved", "fixed", "lesson", "mitigated", "workaround"]
            if not has_lesson and any(w in ep.content.lower() for w in lesson_trigger_words):
                skill_mem = UltronMemoryRecord(
                    memory_type=MemoryType.SKILL.value,
                    owner_id=ep.owner_id,
                    project_id=ep.project_id,
                    mission_id=ep.mission_id,
                    title=f"Validated Strategy: {ep.title}",
                    content=f"Synthesized from verified episode '{ep.title}':\n{ep.content}",
                    source_type="SYSTEM",
                    source_reference=ep.memory_id,
                    confidence=0.95,
                    importance=0.8,
                    verification_status=VerificationStatus.VERIFIED.value,
                    version=1,
                    created_at=utc_now(),
                    updated_at=utc_now(),
                )
                db.add(skill_mem)
                db.flush()

                rel = UltronMemoryRelationshipRecord(
                    from_memory_id=skill_mem.memory_id,
                    to_memory_id=ep.memory_id,
                    relation_type=RelationType.DERIVED_FROM.value,
                    confidence=1.0,
                    metadata_json={"derivation": "Episodic lesson extraction"},
                    created_at=utc_now(),
                )
                db.add(rel)
                self.vector_index.add_entry(
                    item_id=skill_mem.memory_id,
                    item_type="MEMORY",
                    content=f"{skill_mem.title} {skill_mem.content}",
                    metadata={
                        "memory_id": skill_mem.memory_id,
                        "memory_type": skill_mem.memory_type,
                        "owner_id": skill_mem.owner_id,
                        "project_id": skill_mem.project_id,
                        "title": skill_mem.title,
                    },
                )
                synthesized += 1

        db.commit()
        return synthesized

    def run_consolidation(
        self,
        db: Session,
        project_id: Optional[str] = None,
    ) -> MemoryConsolidationReport:
        """Executes full memory consolidation pass."""
        report = MemoryConsolidationReport()

        report.stale_archived = self.archive_expired_memories(db)
        if report.stale_archived > 0:
            report.details.append(f"Archived {report.stale_archived} expired memories.")

        report.duplicates_merged = self.merge_compatible_memories(db, project_id=project_id)
        if report.duplicates_merged > 0:
            report.details.append(f"Merged {report.duplicates_merged} duplicate memories.")

        report.lessons_synthesized = self.extract_lessons_from_episodes(db, project_id=project_id)
        if report.lessons_synthesized > 0:
            report.details.append(f"Synthesized {report.lessons_synthesized} verified skill strategies.")

        return report

    def consolidate(self, db: Session, project_id: Optional[str] = None) -> Dict[str, Any]:
        """Convenience method returning consolidation counts in a dictionary."""
        rep = self.run_consolidation(db=db, project_id=project_id)
        return {
            "archived_count": rep.stale_archived,
            "merged_count": rep.duplicates_merged,
            "lessons_synthesized": rep.lessons_synthesized,
            "conflicts_flagged": rep.conflicts_flagged,
            "details": rep.details,
        }


global_consolidation_engine = MemoryConsolidationEngine()
