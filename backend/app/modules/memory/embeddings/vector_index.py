"""
ULTRON Stage 8: Vector Index & Hybrid Search Engine
Performs cosine similarity search over normalized embedding vectors and combines it with
lexical term frequency scoring for robust, highly accurate hybrid retrieval.
"""

import math
import re
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
from sqlalchemy.orm import Session

from backend.app.modules.memory.embeddings.base import BaseEmbeddingProvider
from backend.app.modules.memory.embeddings.hash_provider import DeterministicHashEmbeddingProvider
from backend.app.modules.memory.db_models import UltronMemoryRecord, UltronDocumentChunkRecord


class VectorIndexEntry:
    def __init__(
        self,
        item_id: str,
        item_type: str,  # "MEMORY" or "CHUNK"
        content: str,
        vector: List[float],
        metadata: Dict[str, Any],
    ):
        self.item_id = item_id
        self.item_type = item_type
        self.content = content
        self.vector = np.array(vector, dtype=np.float32)
        self.metadata = metadata


class VectorIndex:
    """
    In-memory accelerated vector index for sub-millisecond similarity search,
    persisted and rebuildable from canonical SQLite tables.
    """

    def __init__(self, provider: Optional[BaseEmbeddingProvider] = None):
        self.provider = provider or DeterministicHashEmbeddingProvider()
        self._entries: Dict[str, VectorIndexEntry] = {}

    @property
    def total_entries(self) -> int:
        return len(self._entries)

    def add_entry(
        self,
        item_id: str,
        item_type: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
        vector: Optional[List[float]] = None,
    ) -> None:
        """Adds or updates an entry in the vector index."""
        vec = vector if vector is not None else self.provider.embed_text(content)
        self._entries[item_id] = VectorIndexEntry(
            item_id=item_id,
            item_type=item_type,
            content=content,
            vector=vec,
            metadata=metadata or {},
        )

    def remove_entry(self, item_id: str) -> bool:
        """Removes an entry from the vector index."""
        if item_id in self._entries:
            del self._entries[item_id]
            return True
        return False

    def clear(self) -> None:
        """Clears all in-memory index entries."""
        self._entries.clear()

    def index_memory(
        self,
        memory_id: str,
        text: str,
        memory_type: str = "PROJECT",
        sensitivity: str = "INTERNAL",
        project_id: Optional[str] = None,
        **kwargs,
    ) -> None:
        """Convenience method to index a memory record."""
        metadata = {
            "memory_id": memory_id,
            "memory_type": memory_type,
            "sensitivity": sensitivity,
            "project_id": project_id,
        }
        metadata.update(kwargs)
        self.add_entry(
            item_id=memory_id,
            item_type="MEMORY",
            content=text,
            metadata=metadata,
        )

    def search(
        self,
        query: str,
        limit: int = 5,
        project_id: Optional[str] = None,
        memory_type: Optional[str] = None,
        sensitivity: Optional[str] = None,
        **kwargs,
    ) -> List[Tuple[str, float, Dict[str, Any]]]:
        """Convenience search method returning (item_id, score, metadata) tuples."""
        filters = {}
        if project_id is not None:
            filters["project_id"] = project_id
        if memory_type is not None:
            filters["memory_type"] = memory_type
        if sensitivity is not None:
            filters["sensitivity"] = sensitivity
        return self.search_hybrid(query=query, top_k=limit, filters=filters, min_score=0.0)

    def _lexical_similarity(self, query: str, content: str) -> float:
        """Calculates token Jaccard / term-frequency overlap between query and document content."""
        q_tokens = set(re.findall(r"\w+", query.lower()))
        if not q_tokens:
            return 0.0
        c_tokens = set(re.findall(r"\w+", content.lower()))
        if not c_tokens:
            return 0.0
        intersection = len(q_tokens.intersection(c_tokens))
        return intersection / len(q_tokens)

    def search_hybrid(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
        vector_weight: float = 0.7,
        min_score: float = 0.15,
    ) -> List[Tuple[str, float, Dict[str, Any]]]:
        """
        Executes hybrid search (vector cosine similarity + lexical matching).
        Returns list of (item_id, score, entry_metadata).
        """
        if not self._entries or not query:
            return []

        q_vec = np.array(self.provider.embed_text(query), dtype=np.float32)
        q_norm = np.linalg.norm(q_vec)
        if q_norm > 1e-9:
            q_vec = q_vec / q_norm

        results: List[Tuple[str, float, Dict[str, Any]]] = []
        flt = filters or {}

        for item_id, entry in self._entries.items():
            # Apply scope/metadata filters
            matched = True
            for k, expected in flt.items():
                actual = entry.metadata.get(k)
                if actual != expected and expected is not None:
                    matched = False
                    break
            if not matched:
                continue

            # 1. Vector cosine similarity (both are L2-normalized)
            e_norm = np.linalg.norm(entry.vector)
            cosine_sim = float(np.dot(q_vec, entry.vector)) if e_norm > 1e-9 else 0.0
            cosine_sim = max(0.0, min(1.0, cosine_sim))  # Clamp to [0, 1]

            # 2. Lexical similarity
            lex_sim = self._lexical_similarity(query, entry.content)

            # 3. Hybrid combined score
            hybrid_score = (vector_weight * cosine_sim) + ((1.0 - vector_weight) * lex_sim)

            if hybrid_score >= min_score:
                results.append((item_id, hybrid_score, entry.metadata))

        # Sort descending by hybrid score
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:top_k]

    def rebuild_from_canonical(self, db: Session) -> int:
        """
        Rebuilds the entire vector index from canonical SQLite tables:
        - UltronMemoryRecord (active, unarchived memories)
        - UltronDocumentChunkRecord (document chunks)
        """
        self.clear()
        count = 0

        # Index active memories
        memories = db.query(UltronMemoryRecord).filter(
            UltronMemoryRecord.is_archived == False
        ).all()
        for m in memories:
            self.add_entry(
                item_id=m.memory_id,
                item_type="MEMORY",
                content=f"{m.title or ''} {m.content}",
                metadata={
                    "memory_id": m.memory_id,
                    "memory_type": m.memory_type,
                    "owner_id": m.owner_id,
                    "project_id": m.project_id,
                    "mission_id": m.mission_id,
                    "title": m.title,
                    "sensitivity": m.sensitivity,
                    "confidence": m.confidence,
                },
            )
            count += 1

        # Index document chunks
        chunks = db.query(UltronDocumentChunkRecord).all()
        for c in chunks:
            self.add_entry(
                item_id=c.chunk_id,
                item_type="CHUNK",
                content=c.content,
                metadata={
                    "chunk_id": c.chunk_id,
                    "document_id": c.document_id,
                    "document_name": c.document_name,
                    "document_path": c.document_path,
                    "chunk_index": c.chunk_index,
                    "page_number": c.page_number,
                    "section_heading": c.section_heading,
                },
                vector=c.embedding_json,
            )
            count += 1

        return count


global_vector_index = VectorIndex()
