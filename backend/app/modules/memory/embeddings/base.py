"""
ULTRON Stage 8: Embedding Provider Abstraction
Defines the base interface for model-independent embedding generation across local and cloud providers.
"""

from abc import ABC, abstractmethod
from typing import List


class BaseEmbeddingProvider(ABC):
    """Abstract interface for generating vector embeddings from text."""

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Returns the dimensionality of the generated vectors."""
        pass

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Returns the identifier/name of the embedding model."""
        pass

    @abstractmethod
    def embed_text(self, text: str) -> List[float]:
        """Generates a normalized embedding vector for a single string."""
        pass

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Generates embedding vectors for a batch of strings."""
        return [self.embed_text(t) for t in texts]
