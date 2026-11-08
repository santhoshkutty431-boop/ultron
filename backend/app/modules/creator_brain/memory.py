from typing import List, Optional
from sqlalchemy.orm import Session
from backend.app.db.models import CreatorMemory
from backend.app.modules.creator_brain.schemas import MemoryItem


class MemoryManager:
    """Manages persistent creator memory for brand style, recurring characters, and preferences."""

    def __init__(self, db: Session):
        self.db = db

    def add_or_update(self, item: MemoryItem) -> CreatorMemory:
        # Check for sensitive tokens and reject
        lower_content = item.content.lower()
        if any(w in lower_content for w in ["password", "token", "secret", "bearer", "api_key"]):
            raise ValueError("Credentials and tokens are strictly forbidden in Creator Memory.")

        existing = (
            self.db.query(CreatorMemory)
            .filter(CreatorMemory.category == item.category, CreatorMemory.key == item.key)
            .first()
        )

        if existing:
            existing.content = item.content
            existing.confidence = item.confidence
            existing.is_owner_approved = item.is_owner_approved
            self.db.commit()
            self.db.refresh(existing)
            return existing
        else:
            new_mem = CreatorMemory(
                category=item.category,
                key=item.key,
                content=item.content,
                confidence=item.confidence,
                is_owner_approved=item.is_owner_approved
            )
            self.db.add(new_mem)
            self.db.commit()
            self.db.refresh(new_mem)
            return new_mem

    def get_by_key(self, category: str, key: str) -> Optional[CreatorMemory]:
        return (
            self.db.query(CreatorMemory)
            .filter(CreatorMemory.category == category, CreatorMemory.key == key)
            .first()
        )

    def list_all(self, category: Optional[str] = None) -> List[CreatorMemory]:
        q = self.db.query(CreatorMemory)
        if category:
            q = q.filter(CreatorMemory.category == category)
        return q.all()

    def delete(self, memory_id: str) -> bool:
        mem = self.db.query(CreatorMemory).filter(CreatorMemory.id == memory_id).first()
        if mem:
            self.db.delete(mem)
            self.db.commit()
            return True
        return False
