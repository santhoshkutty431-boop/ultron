"""
ULTRON Stage 8: Embeddings & Vector Index Module
"""

from backend.app.modules.memory.embeddings.base import BaseEmbeddingProvider
from backend.app.modules.memory.embeddings.hash_provider import DeterministicHashEmbeddingProvider
from backend.app.modules.memory.embeddings.vector_index import (
    VectorIndex,
    VectorIndexEntry,
    global_vector_index,
)

__all__ = [
    "BaseEmbeddingProvider",
    "DeterministicHashEmbeddingProvider",
    "VectorIndex",
    "VectorIndexEntry",
    "global_vector_index",
]
