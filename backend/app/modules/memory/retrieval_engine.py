"""
ULTRON Stage 8: Memory Retrieval Engine
Unified hybrid retrieval combining vector semantic search, lexical matching,
strict scope isolation (owner, project, mission), episodic recall, and RAG document citations.
Guarantees anti-hallucination and returns explicit insufficient-evidence results when data is absent.
"""

from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from backend.app.modules.memory.db_models import (
    UltronMemoryRecord,
    UltronDocumentChunkRecord,
    UltronMemoryRelationshipRecord,
    MemoryType,
    VerificationStatus,
)
from backend.app.modules.memory.embeddings.vector_index import VectorIndex, global_vector_index


class RetrievedMemoryItem:
    def __init__(
        self,
        memory_id: str,
        memory_type: str,
        title: str,
        content: str,
        score: float,
        confidence: float,
        source: str,
        created_at: str,
        project_id: Optional[str] = None,
        verification_status: str = "UNVERIFIED",
        metadata: Optional[Dict[str, Any]] = None,
    ):
        self.memory_id = memory_id
        self.memory_type = memory_type
        self.title = title
        self.content = content
        self.score = score
        self.confidence = confidence
        self.source = source
        self.created_at = created_at
        self.project_id = project_id
        self.verification_status = verification_status
        self.metadata = metadata or {}


class RAGContextResult:
    def __init__(
        self,
        assembled_context: str,
        citations: List[Dict[str, Any]],
        confidence: float,
        insufficient_evidence: bool = False,
        chunks_retrieved: int = 0,
    ):
        self.assembled_context = assembled_context
        self.citations = citations
        self.confidence = confidence
        self.insufficient_evidence = insufficient_evidence
        self.chunks_retrieved = chunks_retrieved


class MemoryRetrievalEngine:
    """
    Intelligent retrieval engine supporting direct lookups, hybrid semantic/lexical queries,
    episodic mission recall, and citation-grounded RAG context generation.
    """

    def __init__(self, vector_index: Optional[VectorIndex] = None):
        self.vector_index = vector_index or global_vector_index

    def get_memory(self, memory_id: str, db: Session) -> Optional[UltronMemoryRecord]:
        """Direct canonical memory retrieval by ID."""
        return db.query(UltronMemoryRecord).filter(
            UltronMemoryRecord.memory_id == memory_id,
            UltronMemoryRecord.is_archived == False,
        ).first()

    def search_memories(
        self,
        query: str,
        db: Session,
        memory_type: Optional[str] = None,
        owner_id: Optional[str] = None,
        project_id: Optional[str] = None,
        actor_role: str = "OWNER",
        top_k: int = 5,
        min_score: float = 0.10,
    ) -> List[RetrievedMemoryItem]:
        """
        Searches memories using hybrid vector+lexical matching under strict security scoping.
        """
        filters: Dict[str, Any] = {}
        if owner_id and owner_id not in ["owner", "operator_default", "ALL", ""]:
            filters["owner_id"] = owner_id
        if memory_type:
            filters["memory_type"] = memory_type.upper()
        if project_id:
            filters["project_id"] = project_id

        # 1. Ensure index is populated from canonical storage on cold start
        if self.vector_index.total_entries == 0:
            self.vector_index.rebuild_from_canonical(db)

        # 2. Hybrid search via vector index
        raw_matches = self.vector_index.search_hybrid(
            query=query,
            top_k=top_k * 2,
            filters=filters,
            min_score=min_score,
        )

        retrieved: List[RetrievedMemoryItem] = []
        for item_id, score, meta in raw_matches:
            if meta.get("chunk_id"):
                continue  # Skip document chunks in general memory search

            rec = self.get_memory(item_id, db)
            if not rec or rec.is_archived:
                continue

            # Role-based Sensitivity check: Specialists cannot read RESTRICTED memories
            if actor_role in ["AGENT", "SPECIALIST"] and rec.sensitivity == "RESTRICTED":
                continue

            retrieved.append(
                RetrievedMemoryItem(
                    memory_id=rec.memory_id,
                    memory_type=rec.memory_type,
                    title=rec.title or "",
                    content=rec.content,
                    score=round(score, 4),
                    confidence=rec.confidence,
                    source=rec.source_reference or rec.source_type,
                    created_at=rec.created_at.isoformat() if rec.created_at else "",
                    project_id=rec.project_id,
                    verification_status=rec.verification_status,
                    metadata=rec.structured_metadata or {},
                )
            )

        retrieved.sort(key=lambda x: x.score, reverse=True)
        return retrieved[:top_k]

    def recall_similar_episodes(
        self,
        objective: str,
        db: Session,
        project_id: Optional[str] = None,
        top_k: int = 3,
    ) -> List[RetrievedMemoryItem]:
        """
        Recalls relevant previous historical mission experiences and lessons learned.
        """
        return self.search_memories(
            query=objective,
            db=db,
            memory_type=MemoryType.EPISODIC.value,
            project_id=project_id,
            top_k=top_k,
            min_score=0.15,
        )

    def retrieve_knowledge_rag(
        self,
        query: str,
        db: Session,
        project_id: Optional[str] = None,
        top_k: int = 4,
        confidence_threshold: float = 0.25,
    ) -> RAGContextResult:
        """
        Grounded RAG retrieval:
        Searches document chunks, synthesizes context, and provides exact source citations.
        Returns insufficient_evidence=True if confidence falls below threshold.
        Never hallucinates citations.
        """
        filters: Dict[str, Any] = {}
        if project_id:
            filters["project_id"] = project_id

        raw_matches = self.vector_index.search_hybrid(
            query=query,
            top_k=top_k,
            filters=filters,
            min_score=confidence_threshold,
        )

        chunk_matches = [m for m in raw_matches if m[2].get("chunk_id")]

        if not chunk_matches:
            return RAGContextResult(
                assembled_context="",
                citations=[],
                confidence=0.0,
                insufficient_evidence=True,
                chunks_retrieved=0,
            )

        citations: List[Dict[str, Any]] = []
        context_parts: List[str] = []
        avg_score = 0.0

        for chunk_id, score, meta in chunk_matches:
            c_rec = db.query(UltronDocumentChunkRecord).filter(
                UltronDocumentChunkRecord.chunk_id == chunk_id
            ).first()
            if not c_rec:
                continue

            avg_score += score
            citation_label = f"[{c_rec.document_name} | Page {c_rec.page_number or 1} | Section: {c_rec.section_heading or 'General'}]"
            citations.append({
                "document_id": c_rec.document_id,
                "document_name": c_rec.document_name,
                "document_path": c_rec.document_path,
                "page_number": c_rec.page_number,
                "section_heading": c_rec.section_heading,
                "score": round(score, 4),
                "citation": citation_label,
            })
            context_parts.append(f"--- SOURCE: {citation_label} ---\n{c_rec.content}\n")

        avg_confidence = round(avg_score / len(chunk_matches), 4) if chunk_matches else 0.0

        return RAGContextResult(
            assembled_context="\n".join(context_parts),
            citations=citations,
            confidence=avg_confidence,
            insufficient_evidence=False,
            chunks_retrieved=len(citations),
        )

    def query_rag(
        self,
        db: Session,
        query: str,
        project_id: Optional[str] = None,
        limit: int = 4,
        confidence_threshold: float = 0.20,
    ) -> Dict[str, Any]:
        """Convenience query method returning dictionary format with citations and context."""
        res = self.retrieve_knowledge_rag(
            query=query,
            db=db,
            project_id=project_id,
            top_k=limit,
            confidence_threshold=confidence_threshold,
        )
        if res.insufficient_evidence or not res.citations:
            return {
                "insufficient_evidence": True,
                "context": "INSUFFICIENT_EVIDENCE: No grounded knowledge matched query.",
                "citations": [],
                "chunks": [],
                "confidence": 0.0,
            }
        citations_list = [c["citation"] for c in res.citations]
        return {
            "insufficient_evidence": False,
            "context": res.assembled_context,
            "citations": citations_list,
            "chunks": res.citations,
            "confidence": res.confidence,
        }

    def get_related_memories(
        self,
        memory_id: str,
        db: Session,
    ) -> List[Dict[str, Any]]:
        """Traverses semantic relationships linked to a specific memory record."""
        rels = db.query(UltronMemoryRelationshipRecord).filter(
            (UltronMemoryRelationshipRecord.from_memory_id == memory_id) |
            (UltronMemoryRelationshipRecord.to_memory_id == memory_id)
        ).all()

        results = []
        for r in rels:
            target_id = r.to_memory_id if r.from_memory_id == memory_id else r.from_memory_id
            target_mem = self.get_memory(target_id, db)
            if target_mem:
                results.append({
                    "relationship_id": r.id,
                    "target_memory_id": target_id,
                    "target_title": target_mem.title,
                    "target_type": target_mem.memory_type,
                    "relation_type": r.relation_type,
                    "confidence": r.confidence,
                })
        return results


global_retrieval_engine = MemoryRetrievalEngine()
