"""
ULTRON Stage 8: Advanced Memory & Knowledge Database Models
Defines canonical database tables for:
- 6 Core Memory Categories (User, Project, Task, Episodic, Knowledge, Skill)
- Memory Relationships (Dependencies, Supersession, Contradictions)
- Document Chunks for RAG (with vector embeddings and citations)
- Memory Audit Trail
"""

import uuid
import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    Index,
)
from sqlalchemy.orm import relationship

from backend.app.db.session import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


class MemoryType(str, Enum):
    USER = "USER"
    PROJECT = "PROJECT"
    TASK = "TASK"
    EPISODIC = "EPISODIC"
    KNOWLEDGE = "KNOWLEDGE"
    SKILL = "SKILL"


class SensitivityLevel(str, Enum):
    PUBLIC = "PUBLIC"
    INTERNAL = "INTERNAL"
    CONFIDENTIAL = "CONFIDENTIAL"
    RESTRICTED = "RESTRICTED"


class VerificationStatus(str, Enum):
    UNVERIFIED = "UNVERIFIED"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    CONTRADICTED = "CONTRADICTED"


class RelationType(str, Enum):
    RELATES_TO = "RELATES_TO"
    DEPENDS_ON = "DEPENDS_ON"
    SUPERSEDES = "SUPERSEDES"
    CONTRADICTS = "CONTRADICTS"
    DERIVED_FROM = "DERIVED_FROM"
    SOURCED_FROM = "SOURCED_FROM"
    RESOLVES = "RESOLVES"


class SourceType(str, Enum):
    OWNER = "OWNER"
    AGENT = "AGENT"
    DOCUMENT = "DOCUMENT"
    TOOL_RESULT = "TOOL_RESULT"
    SYSTEM = "SYSTEM"


class UltronMemoryRecord(Base):
    """
    Canonical persistent memory record supporting all 6 memory categories.
    Preserves versioning, sensitivity classification, provenance, and retention policies.
    """
    __tablename__ = "ultron_memories"

    memory_id = Column(String(36), primary_key=True, default=generate_uuid)
    memory_type = Column(String(30), nullable=False, index=True)
    owner_id = Column(String(100), nullable=False, default="owner", index=True)
    project_id = Column(String(100), nullable=True, index=True)
    mission_id = Column(String(100), nullable=True, index=True)
    task_id = Column(String(100), nullable=True, index=True)
    source_id = Column(String(100), nullable=True)

    title = Column(String(255), nullable=True)
    content = Column(Text, nullable=False)
    structured_metadata = Column(JSON, default=dict)

    source_type = Column(String(50), nullable=False, default=SourceType.SYSTEM.value)
    source_reference = Column(String(500), nullable=True)
    confidence = Column(Float, default=1.0)
    sensitivity = Column(String(50), default=SensitivityLevel.INTERNAL.value)
    importance = Column(Float, default=0.5)

    is_owner_approved = Column(Boolean, default=False)
    verification_status = Column(String(50), default=VerificationStatus.UNVERIFIED.value)
    version = Column(Integer, default=1)
    superseded_by = Column(String(36), nullable=True)
    is_archived = Column(Boolean, default=False)

    access_policy = Column(JSON, default=dict)
    provenance = Column(JSON, default=dict)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
    valid_from = Column(DateTime(timezone=True), nullable=True)
    valid_until = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True, index=True)

    __table_args__ = (
        Index("idx_mem_type_owner", "memory_type", "owner_id"),
        Index("idx_mem_project", "project_id"),
        Index("idx_mem_mission", "mission_id"),
    )

    def __init__(self, **kwargs):
        if "id" in kwargs and "memory_id" not in kwargs:
            kwargs["memory_id"] = kwargs.pop("id")
        super().__init__(**kwargs)

    @property
    def id(self) -> str:
        return self.memory_id

    @property
    def owner_isolated(self) -> bool:
        return self.memory_type == MemoryType.USER.value or self.owner_id != ""

    @property
    def category(self) -> str:
        if self.structured_metadata and "category" in self.structured_metadata:
            return self.structured_metadata["category"]
        return self.memory_type.lower()

    @category.setter
    def category(self, val: str) -> None:
        if self.structured_metadata is None:
            self.structured_metadata = {}
        meta = dict(self.structured_metadata)
        meta["category"] = val
        self.structured_metadata = meta

    @property
    def access_count(self) -> int:
        if self.structured_metadata and "access_count" in self.structured_metadata:
            return self.structured_metadata["access_count"]
        return 0


class UltronMemoryRelationshipRecord(Base):
    """
    Represents semantic relationships, dependencies, and contradictions between memory records.
    """
    __tablename__ = "ultron_memory_relationships"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    from_memory_id = Column(String(36), ForeignKey("ultron_memories.memory_id", ondelete="CASCADE"), nullable=False, index=True)
    to_memory_id = Column(String(36), ForeignKey("ultron_memories.memory_id", ondelete="CASCADE"), nullable=False, index=True)
    relation_type = Column(String(50), nullable=False, default=RelationType.RELATES_TO.value)
    confidence = Column(Float, default=1.0)
    metadata_json = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        Index("idx_mem_rel_pair", "from_memory_id", "to_memory_id"),
    )


class UltronDocumentChunkRecord(Base):
    """
    Represents an intelligent chunk of an ingested document for RAG retrieval.
    Preserves exact document path, page numbers, headings, and vector embeddings.
    """
    __tablename__ = "ultron_document_chunks"

    chunk_id = Column(String(36), primary_key=True, default=generate_uuid)
    document_id = Column(String(36), nullable=False, index=True)
    document_name = Column(String(255), nullable=False)
    document_path = Column(String(500), nullable=False)
    chunk_index = Column(Integer, nullable=False)

    content = Column(Text, nullable=False)
    page_number = Column(Integer, nullable=True)
    section_heading = Column(String(255), nullable=True)
    token_count = Column(Integer, default=0)

    # Embedding vector stored as serialized JSON array of floats for database portability
    embedding_json = Column(JSON, nullable=True)
    metadata_json = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        Index("idx_doc_chunk_docid", "document_id"),
    )

    @property
    def id(self) -> str:
        return self.chunk_id

    @property
    def text_content(self) -> str:
        return self.content

    @property
    def sanitization_applied(self) -> bool:
        return bool(self.metadata_json and self.metadata_json.get("sanitization_applied"))

    @property
    def vector_embedding(self) -> list:
        return self.embedding_json or []


class UltronMemoryAuditRecord(Base):
    """
    Immutable audit trail recording all memory access, modifications, consolidation, and deletions.
    """
    __tablename__ = "ultron_memory_audits"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    memory_id = Column(String(36), nullable=False, index=True)
    action = Column(String(50), nullable=False)  # CREATE, READ, UPDATE, DELETE, CONSOLIDATE, EXPIRE, ARCHIVE
    actor_id = Column(String(100), nullable=False)
    actor_role = Column(String(50), nullable=False, default="OWNER")
    details_json = Column(JSON, default=dict)
    timestamp = Column(DateTime(timezone=True), default=utc_now, nullable=False)
