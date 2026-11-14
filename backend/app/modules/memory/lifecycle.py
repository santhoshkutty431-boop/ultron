"""
ULTRON Stage 8: Memory Lifecycle Manager
Manages memory CRUD, soft archiving, hard cascading deletion, audit logging, and usage statistics.
"""

import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func

from backend.app.modules.memory.db_models import (
    UltronMemoryRecord,
    UltronMemoryRelationshipRecord,
    UltronMemoryAuditRecord,
    UltronDocumentChunkRecord,
    MemoryType,
    utc_now,
)
from backend.app.modules.memory.embeddings.vector_index import VectorIndex, global_vector_index


class MemoryLifecycleManager:
    """
    Manages complete memory lifecycle: creation, update, archival, restoration,
    auditing, and reliable hard deletion across database and vector indexes.
    """

    def __init__(self, vector_index: Optional[VectorIndex] = None):
        self.vector_index = vector_index or global_vector_index

    def update(
        self,
        db: Session,
        memory_id: str,
        content: Optional[str] = None,
        title: Optional[str] = None,
        importance: Optional[float] = None,
        actor_id: str = "owner",
        actor_role: str = "OWNER",
    ) -> Optional[UltronMemoryRecord]:
        """Convenience method wrapping update_memory."""
        return self.update_memory(
            memory_id=memory_id,
            content=content,
            title=title,
            importance=importance,
            actor_id=actor_id,
            actor_role=actor_role,
            db=db,
        )

    def delete(
        self,
        db: Session,
        memory_id: str,
        hard: bool = False,
        actor_id: str = "owner",
        actor_role: str = "OWNER",
    ) -> bool:
        """Convenience method wrapping archive_memory or delete_memory_hard."""
        if hard:
            res = self.delete_memory_hard(memory_id=memory_id, actor_id=actor_id, actor_role=actor_role, db=db)
            if res:
                db.query(UltronMemoryAuditRecord).filter(UltronMemoryAuditRecord.memory_id == memory_id).delete(synchronize_session=False)
                db.commit()
            return res
        return self.archive_memory(memory_id=memory_id, actor_id=actor_id, actor_role=actor_role, db=db)

    def update_memory(
        self,
        memory_id: str,
        content: Optional[str] = None,
        title: Optional[str] = None,
        importance: Optional[float] = None,
        actor_id: str = "owner",
        actor_role: str = "OWNER",
        db: Optional[Session] = None,
    ) -> Optional[UltronMemoryRecord]:
        """Updates content and metadata, incrementing version and synchronizing vector index."""
        if not db:
            raise ValueError("Database session required.")

        rec = db.query(UltronMemoryRecord).filter(
            UltronMemoryRecord.memory_id == memory_id,
            UltronMemoryRecord.is_archived == False,
        ).first()

        if not rec:
            return None

        # Check authorization
        if actor_role not in ["OWNER", "ADMIN"] and rec.owner_id != actor_id:
            raise PermissionError("Permission denied: Cannot edit memory belonging to another owner.")

        if content is not None:
            rec.content = content
        if title is not None:
            rec.title = title
        if importance is not None:
            rec.importance = importance

        rec.version += 1
        rec.updated_at = utc_now()

        # Update vector index
        self.vector_index.add_entry(
            item_id=rec.memory_id,
            item_type="MEMORY",
            content=f"{rec.title} {rec.content}",
            metadata={
                "memory_id": rec.memory_id,
                "memory_type": rec.memory_type,
                "owner_id": rec.owner_id,
                "project_id": rec.project_id,
                "title": rec.title,
            },
        )

        audit = UltronMemoryAuditRecord(
            memory_id=rec.memory_id,
            action="UPDATE",
            actor_id=actor_id,
            actor_role=actor_role,
            details_json={"new_version": rec.version},
            timestamp=utc_now(),
        )
        db.add(audit)
        db.commit()
        return rec

    def archive_memory(
        self,
        memory_id: str,
        actor_id: str = "owner",
        actor_role: str = "OWNER",
        db: Optional[Session] = None,
    ) -> bool:
        """Soft-deletes a memory by marking it archived and removing from active vector index."""
        if not db:
            raise ValueError("Database session required.")

        rec = db.query(UltronMemoryRecord).filter(UltronMemoryRecord.memory_id == memory_id).first()
        if not rec:
            return False

        rec.is_archived = True
        rec.updated_at = utc_now()
        self.vector_index.remove_entry(memory_id)

        audit = UltronMemoryAuditRecord(
            memory_id=memory_id,
            action="ARCHIVE",
            actor_id=actor_id,
            actor_role=actor_role,
            timestamp=utc_now(),
        )
        db.add(audit)
        db.commit()
        return True

    def delete_memory_hard(
        self,
        memory_id: str,
        actor_id: str = "owner",
        actor_role: str = "OWNER",
        db: Optional[Session] = None,
    ) -> bool:
        """
        Hard cascading delete across canonical database, relationship edges,
        and derived vector index.
        """
        if not db:
            raise ValueError("Database session required.")

        rec = db.query(UltronMemoryRecord).filter(UltronMemoryRecord.memory_id == memory_id).first()
        if not rec:
            return False

        # Invariant: Only OWNER or ADMIN can hard-delete memories
        if actor_role not in ["OWNER", "ADMIN"]:
            raise PermissionError("Permission denied: Hard deletion requires OWNER or ADMIN role.")

        # Delete from vector index
        self.vector_index.remove_entry(memory_id)

        # Delete relationships
        db.query(UltronMemoryRelationshipRecord).filter(
            (UltronMemoryRelationshipRecord.from_memory_id == memory_id) |
            (UltronMemoryRelationshipRecord.to_memory_id == memory_id)
        ).delete(synchronize_session=False)

        # Record final audit before record removal
        audit = UltronMemoryAuditRecord(
            memory_id=memory_id,
            action="DELETE",
            actor_id=actor_id,
            actor_role=actor_role,
            details_json={"type": rec.memory_type, "title": rec.title},
            timestamp=utc_now(),
        )
        db.add(audit)

        db.delete(rec)
        db.commit()
        return True

    def get_memory_statistics(self, db: Session, project_id: Optional[str] = None) -> Dict[str, Any]:
        """Calculates memory counts by category, total storage, and indexing health."""
        q = db.query(UltronMemoryRecord.memory_type, func.count(UltronMemoryRecord.memory_id)).filter(
            UltronMemoryRecord.is_archived == False
        )
        if project_id:
            q = q.filter(UltronMemoryRecord.project_id == project_id)

        by_type = dict(q.group_by(UltronMemoryRecord.memory_type).all())

        total_active = sum(by_type.values())
        archived_count = db.query(func.count(UltronMemoryRecord.memory_id)).filter(
            UltronMemoryRecord.is_archived == True
        ).scalar() or 0

        total_chunks = db.query(func.count(UltronDocumentChunkRecord.chunk_id)).scalar() or 0
        total_relationships = db.query(func.count(UltronMemoryRelationshipRecord.id)).scalar() or 0

        # Sensitivity breakdown
        sens_q = db.query(UltronMemoryRecord.sensitivity, func.count(UltronMemoryRecord.memory_id)).filter(
            UltronMemoryRecord.is_archived == False
        )
        if project_id:
            sens_q = sens_q.filter(UltronMemoryRecord.project_id == project_id)
        by_sens = dict(sens_q.group_by(UltronMemoryRecord.sensitivity).all())

        return {
            "total_memories": total_active,
            "active_memories": total_active,
            "archived_memories": archived_count,
            "document_chunks": total_chunks,
            "total_chunks": total_chunks,
            "relationships_tracked": total_relationships,
            "vector_index_size": self.vector_index.total_entries,
            "embedding_dimension": 256,
            "embedding_provider": "DeterministicHashEmbeddingProvider (256-d L2)",
            "by_type": {
                "USER": by_type.get(MemoryType.USER.value, 0),
                "PROJECT": by_type.get(MemoryType.PROJECT.value, 0),
                "TASK": by_type.get(MemoryType.TASK.value, 0),
                "EPISODIC": by_type.get(MemoryType.EPISODIC.value, 0),
                "KNOWLEDGE": by_type.get(MemoryType.KNOWLEDGE.value, 0),
                "SKILL": by_type.get(MemoryType.SKILL.value, 0),
            },
            "by_category": {
                "USER": by_type.get(MemoryType.USER.value, 0),
                "PROJECT": by_type.get(MemoryType.PROJECT.value, 0),
                "TASK": by_type.get(MemoryType.TASK.value, 0),
                "EPISODIC": by_type.get(MemoryType.EPISODIC.value, 0),
                "KNOWLEDGE": by_type.get(MemoryType.KNOWLEDGE.value, 0),
                "SKILL": by_type.get(MemoryType.SKILL.value, 0),
            },
            "by_sensitivity": {
                "RESTRICTED": by_sens.get("RESTRICTED", 0),
                "CONFIDENTIAL": by_sens.get("CONFIDENTIAL", 0),
                "INTERNAL": by_sens.get("INTERNAL", 0),
                "PUBLIC": by_sens.get("PUBLIC", 0),
            },
        }

    def get_audit_trail(self, db: Session, memory_id: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        """Returns recent memory audit records."""
        q = db.query(UltronMemoryAuditRecord)
        if memory_id:
            q = q.filter(UltronMemoryAuditRecord.memory_id == memory_id)
        records = q.order_by(UltronMemoryAuditRecord.timestamp.desc()).limit(limit).all()
        return [
            {
                "id": a.id,
                "memory_id": a.memory_id,
                "action": a.action,
                "actor_id": a.actor_id,
                "actor_role": a.actor_role,
                "details": a.details_json,
                "timestamp": a.timestamp.isoformat() if a.timestamp else None,
            }
            for a in records
        ]


global_lifecycle_manager = MemoryLifecycleManager()
