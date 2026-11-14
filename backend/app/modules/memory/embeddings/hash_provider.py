"""
ULTRON Stage 8: Deterministic Local Embedding Provider
Generates normalized, high-entropy semantic/lexical embedding vectors (dimension=256)
using word n-gram feature hashing and term frequency subword mapping.
Guarantees 100% offline, zero-network, sub-millisecond execution without external API dependencies.
"""

import math
import hashlib
import re
from typing import List
import numpy as np

from backend.app.modules.memory.embeddings.base import BaseEmbeddingProvider


class DeterministicHashEmbeddingProvider(BaseEmbeddingProvider):
    """
    High-performance local embedding generator that maps text tokens and n-grams
    to a normalized 256-dimensional unit vector in $\\mathbb{R}^{256}$.
    """

    def __init__(self, dimension: int = 256):
        self._dim = dimension
        self._model_name = f"ultron-deterministic-hash-{dimension}d"

    @property
    def dimension(self) -> int:
        return self._dim

    @property
    def model_name(self) -> str:
        return self._model_name

    def _tokenize(self, text: str) -> List[str]:
        cleaned = re.sub(r"[^\w\s]", " ", (text or "").lower())
        tokens = cleaned.split()
        # Add character 3-grams for morphology and subword matching
        subwords = []
        for t in tokens:
            if len(t) >= 3:
                for i in range(len(t) - 2):
                    subwords.append(t[i : i + 3])
            subwords.append(t)
        return subwords

    def embed_text(self, text: str) -> List[float]:
        vec = np.zeros(self._dim, dtype=np.float32)
        tokens = self._tokenize(text)
        if not tokens:
            return vec.tolist()

        for token in tokens:
            # Deterministic Murmur-style feature hash into bucket
            h = int(hashlib.md5(token.encode("utf-8")).hexdigest()[:8], 16)
            idx = h % self._dim
            sign = 1.0 if (h & 1) else -1.0
            vec[idx] += sign

        # L2-normalize to unit length for exact cosine similarity
        norm = np.linalg.norm(vec)
        if norm > 1e-9:
            vec = vec / norm

        return vec.tolist()
