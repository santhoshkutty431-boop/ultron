from dataclasses import dataclass, field
import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import uuid
from sqlalchemy import Boolean, Column, DateTime, JSON, String, Text
from backend.app.db.session import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


class SkillParseError(ValueError):
    """Raised when SKILL.md frontmatter or structure fails validation."""
    pass


class SkillContextBudgetError(ValueError):
    """Raised when selected skills exceed token or count limits without silent truncation."""
    pass


class SkillSecurityError(PermissionError):
    """Raised on path traversal, symlink escape, or security violation."""
    pass


@dataclass(frozen=True)
class SkillMetadata:
    name: str
    description: str
    path: Path
    category: str = "uncategorized"
    version: str = "1.0.0"
    status: str = "draft"
    tags: Tuple[str, ...] = ()
    pack: str = "ultron-basic"
    is_enabled: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "path": str(self.path),
            "category": self.category,
            "version": self.version,
            "status": self.status,
            "tags": list(self.tags),
            "pack": self.pack,
            "is_enabled": self.is_enabled,
        }


@dataclass(frozen=True)
class SkillDocument:
    metadata: SkillMetadata
    instructions: str
    content_hash: str
    size_bytes: int = 0
    mtime_ns: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "metadata": self.metadata.to_dict(),
            "instructions": self.instructions,
            "content_hash": self.content_hash,
            "size_bytes": self.size_bytes,
            "mtime_ns": self.mtime_ns,
        }


@dataclass(frozen=True)
class SkillCandidate:
    metadata: SkillMetadata
    score: float
    matched_terms: Tuple[str, ...] = ()
    match_rationale: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.metadata.name,
            "category": self.metadata.category,
            "description": self.metadata.description,
            "version": self.metadata.version,
            "status": self.metadata.status,
            "is_enabled": self.metadata.is_enabled,
            "score": self.score,
            "matched_terms": list(self.matched_terms),
            "match_rationale": self.match_rationale,
        }


@dataclass(frozen=True)
class ValidationIssue:
    path: str
    severity: str
    message: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "severity": self.severity,
            "message": self.message,
        }


@dataclass
class SkillContext:
    loaded_skills: List[SkillDocument] = field(default_factory=list)
    estimated_tokens: int = 0
    omitted_skills: List[str] = field(default_factory=list)
    budget_tokens: int = 8000
    max_skills: int = 5

    def to_dict(self) -> Dict[str, Any]:
        return {
            "loaded_skills": [s.metadata.name for s in self.loaded_skills],
            "skills_detail": [s.to_dict() for s in self.loaded_skills],
            "estimated_tokens": self.estimated_tokens,
            "omitted_skills": self.omitted_skills,
            "budget_tokens": self.budget_tokens,
            "max_skills": self.max_skills,
        }


class SkillRecord(Base):
    """Durable state, status override, and enabled state for discovered skills."""
    __tablename__ = "skill_records"

    name = Column(String(100), primary_key=True)
    category = Column(String(100), nullable=False, index=True)
    description = Column(Text, nullable=False)
    version = Column(String(50), default="1.0.0", nullable=False)
    status = Column(String(50), default="draft", nullable=False)
    is_enabled = Column(Boolean, default=True, nullable=False)
    pack = Column(String(100), default="ultron-basic", nullable=False)
    file_path = Column(String(500), nullable=True)
    content_hash = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class SkillAuditRecord(Base):
    """Audit event log for skill lifecycle actions."""
    __tablename__ = "skill_audit_records"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    skill_name = Column(String(100), nullable=False, index=True)
    action = Column(String(50), nullable=False, index=True)
    actor = Column(String(100), default="SYSTEM", nullable=False)
    details_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
