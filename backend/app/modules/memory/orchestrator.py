"""
ULTRON Stage 8: Central Memory Orchestrator
Sole central coordinator of ULTRON's persistent memory and knowledge ecosystem:
- 6 Memory Categories (User, Project, Task, Episodic, Knowledge, Skill)
- High-integrity write gating, deduplication & conflict handling
- Hybrid vector/lexical retrieval with grounded RAG source citations
- Periodic consolidation, lesson synthesis & lifecycle management
- Strict scope isolation and Section 20 policy enforcement
"""

from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from backend.app.modules.memory.db_models import (
    UltronMemoryRecord,
    MemoryType,
    SensitivityLevel,
    VerificationStatus,
)
from backend.app.modules.memory.embeddings.vector_index import VectorIndex, global_vector_index
from backend.app.modules.memory.write_manager import MemoryWriteManager, MemoryWriteResult, global_write_manager
from backend.app.modules.memory.retrieval_engine import (
    MemoryRetrievalEngine,
    RetrievedMemoryItem,
    RAGContextResult,
    global_retrieval_engine,
)
from backend.app.modules.memory.consolidation import (
    MemoryConsolidationEngine,
    MemoryConsolidationReport,
    global_consolidation_engine,
)
from backend.app.modules.memory.lifecycle import MemoryLifecycleManager, global_lifecycle_manager
from backend.app.modules.memory.ingestion.pipeline import (
    DocumentIngestionPipeline,
    global_ingestion_pipeline,
)


class MemoryOrchestrator:
    """
    Central memory authority for ULTRON.
    Exposes unified, secure memory capabilities to ULTRON Core, LangGraph specialists, and APIs.
    """

    def __init__(
        self,
        write_manager: Optional[MemoryWriteManager] = None,
        retrieval_engine: Optional[MemoryRetrievalEngine] = None,
        consolidation_engine: Optional[MemoryConsolidationEngine] = None,
        lifecycle_manager: Optional[MemoryLifecycleManager] = None,
        ingestion_pipeline: Optional[DocumentIngestionPipeline] = None,
        vector_index: Optional[VectorIndex] = None,
    ):
        self.vector_index = vector_index or global_vector_index
        self.write_manager = write_manager or global_write_manager
        self.retrieval_engine = retrieval_engine or global_retrieval_engine
        self.consolidation_engine = consolidation_engine or global_consolidation_engine
        self.lifecycle_manager = lifecycle_manager or global_lifecycle_manager
        self.ingestion_pipeline = ingestion_pipeline or global_ingestion_pipeline

    def remember(
        self,
        content: str,
        title: Optional[str] = None,
        memory_type: Optional[str] = None,
        owner_id: str = "owner",
        project_id: Optional[str] = None,
        mission_id: Optional[str] = None,
        task_id: Optional[str] = None,
        source_type: str = "OWNER",
        source_reference: Optional[str] = None,
        confidence: float = 1.0,
        importance: float = 0.5,
        is_owner_approved: bool = False,
        structured_metadata: Optional[Dict[str, Any]] = None,
        actor_id: str = "owner",
        actor_role: str = "OWNER",
        db: Optional[Session] = None,
    ) -> MemoryWriteResult:
        """Intelligently creates or refreshes a persistent memory record."""
        return self.write_manager.write_memory(
            content=content,
            title=title,
            memory_type=memory_type,
            owner_id=owner_id,
            project_id=project_id,
            mission_id=mission_id,
            task_id=task_id,
            source_type=source_type,
            source_reference=source_reference,
            confidence=confidence,
            importance=importance,
            is_owner_approved=is_owner_approved,
            structured_metadata=structured_metadata,
            actor_id=actor_id,
            actor_role=actor_role,
            db=db,
        )

    def recall(
        self,
        query: str,
        db: Session,
        memory_type: Optional[str] = None,
        owner_id: str = "owner",
        project_id: Optional[str] = None,
        actor_role: str = "OWNER",
        top_k: int = 5,
        min_score: float = 0.20,
    ) -> List[RetrievedMemoryItem]:
        """Hybrid search across memories with scope filtering."""
        return self.retrieval_engine.search_memories(
            query=query,
            db=db,
            memory_type=memory_type,
            owner_id=owner_id,
            project_id=project_id,
            actor_role=actor_role,
            top_k=top_k,
            min_score=min_score,
        )

    def recall_similar_episodes(
        self,
        objective: str,
        db: Session,
        project_id: Optional[str] = None,
        top_k: int = 3,
    ) -> List[RetrievedMemoryItem]:
        """Recalls historical missions and lessons matching a proposed objective."""
        return self.retrieval_engine.recall_similar_episodes(
            objective=objective,
            db=db,
            project_id=project_id,
            top_k=top_k,
        )

    def retrieve_knowledge_rag(
        self,
        query: str,
        db: Session,
        project_id: Optional[str] = None,
        top_k: int = 4,
        confidence_threshold: float = 0.25,
    ) -> RAGContextResult:
        """Retrieves grounded document context with explicit source citations."""
        return self.retrieval_engine.retrieve_knowledge_rag(
            query=query,
            db=db,
            project_id=project_id,
            top_k=top_k,
            confidence_threshold=confidence_threshold,
        )

    def ingest_document(
        self,
        file_path: str,
        db: Session,
        project_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Runs complete document ingestion pipeline on an uploaded file."""
        return self.ingestion_pipeline.ingest_file(
            file_path=file_path,
            db=db,
            project_id=project_id,
        )

    def delete_document(self, document_id: str, db: Session) -> int:
        """Removes an ingested document and its indexed chunks."""
        return self.ingestion_pipeline.delete_document(document_id, db=db)

    def consolidate(self, db: Session, project_id: Optional[str] = None) -> MemoryConsolidationReport:
        """Executes periodic memory consolidation, archival, and lesson synthesis."""
        return self.consolidation_engine.run_consolidation(db=db, project_id=project_id)

    def get_stats(self, db: Session, project_id: Optional[str] = None) -> Dict[str, Any]:
        """Returns comprehensive memory statistics."""
        return self.lifecycle_manager.get_memory_statistics(db=db, project_id=project_id)

    def delete_memory(
        self,
        memory_id: str,
        actor_id: str = "owner",
        actor_role: str = "OWNER",
        db: Optional[Session] = None,
    ) -> bool:
        """Hard cascades deletion of a memory record."""
        return self.lifecycle_manager.delete_memory_hard(
            memory_id=memory_id,
            actor_id=actor_id,
            actor_role=actor_role,
            db=db,
        )

    def get_related(self, memory_id: str, db: Session) -> List[Dict[str, Any]]:
        """Traverses semantic relationships for a memory."""
        return self.retrieval_engine.get_related_memories(memory_id, db=db)

    def rebuild_indexes(self, db: Session) -> int:
        """Rebuilds the entire vector index from canonical tables."""
        return self.vector_index.rebuild_from_canonical(db=db)


global_memory_orchestrator = MemoryOrchestrator()
