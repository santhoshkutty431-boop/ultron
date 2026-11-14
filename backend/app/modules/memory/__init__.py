"""
ULTRON Stage 8: Advanced Memory & Knowledge System
Provides persistent, categorized, searchable, and secured memory across:
- User Memory
- Project Memory
- Task Memory
- Episodic Memory
- Knowledge Memory (RAG)
- Skill Memory
"""

from backend.app.modules.memory.db_models import (
    UltronMemoryRecord,
    UltronMemoryRelationshipRecord,
    UltronDocumentChunkRecord,
    UltronMemoryAuditRecord,
    MemoryType,
    SensitivityLevel,
    VerificationStatus,
    RelationType,
    SourceType,
)
from backend.app.modules.memory.embeddings import (
    BaseEmbeddingProvider,
    DeterministicHashEmbeddingProvider,
    VectorIndex,
    global_vector_index,
)
from backend.app.modules.memory.write_manager import (
    MemoryWriteManager,
    MemoryWriteResult,
    global_write_manager,
)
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
from backend.app.modules.memory.lifecycle import (
    MemoryLifecycleManager,
    global_lifecycle_manager,
)
from backend.app.modules.memory.ingestion import (
    DocumentIngestionPipeline,
    IngestedDocument,
    global_ingestion_pipeline,
)
from backend.app.modules.memory.orchestrator import (
    MemoryOrchestrator,
    global_memory_orchestrator,
)

__all__ = [
    "UltronMemoryRecord",
    "UltronMemoryRelationshipRecord",
    "UltronDocumentChunkRecord",
    "UltronMemoryAuditRecord",
    "MemoryType",
    "SensitivityLevel",
    "VerificationStatus",
    "RelationType",
    "SourceType",
    "BaseEmbeddingProvider",
    "DeterministicHashEmbeddingProvider",
    "VectorIndex",
    "global_vector_index",
    "MemoryWriteManager",
    "MemoryWriteResult",
    "global_write_manager",
    "MemoryRetrievalEngine",
    "RetrievedMemoryItem",
    "RAGContextResult",
    "global_retrieval_engine",
    "MemoryConsolidationEngine",
    "MemoryConsolidationReport",
    "global_consolidation_engine",
    "MemoryLifecycleManager",
    "global_lifecycle_manager",
    "DocumentIngestionPipeline",
    "IngestedDocument",
    "global_ingestion_pipeline",
    "MemoryOrchestrator",
    "global_memory_orchestrator",
]
