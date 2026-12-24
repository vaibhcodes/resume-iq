"""
Local embedding generator.
Uses sentence-transformers ('all-MiniLM-L6-v2') when installed and available offline,
with an explicit deterministic hashed n-gram dense vector fallback so tests and
offline environments remain functional without misrepresenting the backend.
"""
import hashlib
import math
import re
from typing import List, Optional

import numpy as np

try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SentenceTransformer = None
    SENTENCE_TRANSFORMERS_AVAILABLE = False

_TOKEN_RE = re.compile(r'[A-Za-z0-9+#._%-]+')


class EmbeddingProvider:
    """Produces L2-normalized dense embeddings locally."""

    def __init__(
        self,
        model_name: str = "all-MiniLM-L6-v2",
        fallback_dim: int = 384,
        prefer_transformer: bool = True,
    ):
        self.model_name = model_name
        self.fallback_dim = fallback_dim
        self._model = None
        self.backend_name = "deterministic_hashed_ngram"

        if prefer_transformer and SENTENCE_TRANSFORMERS_AVAILABLE and SentenceTransformer is not None:
            try:
                self._model = SentenceTransformer(model_name)
                self.backend_name = f"sentence_transformers:{model_name}"
            except Exception:
                self._model = None
                self.backend_name = "deterministic_hashed_ngram"

    @property
    def dimension(self) -> int:
        if self._model is not None:
            try:
                return int(self._model.get_sentence_embedding_dimension())
            except Exception:
                pass
        return self.fallback_dim

    def _hashed_embed(self, text: str) -> np.ndarray:
        """Deterministic signed feature-hashing vector over word unigrams & bigrams."""
        vec = np.zeros(self.fallback_dim, dtype=np.float32)
        tokens = [t.lower() for t in _TOKEN_RE.findall(text or "")]
        features = list(tokens) + [f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1)]
        for feat in features:
            h = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(h[:4], "little") % self.fallback_dim
            sign = 1.0 if (h[4] & 1) == 0 else -1.0
            # Slight boost for technical symbols/numbers
            weight = 1.3 if any(ch.isdigit() or ch in "+#%$" for ch in feat) else 1.0
            vec[idx] += sign * weight
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return vec

    def embed_texts(self, texts: List[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)
        if self._model is not None:
            try:
                arr = np.asarray(self._model.encode(texts, normalize_embeddings=True), dtype=np.float32)
                return arr
            except Exception:
                pass
        return np.vstack([self._hashed_embed(t) for t in texts]).astype(np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        return self.embed_texts([query])[0]
