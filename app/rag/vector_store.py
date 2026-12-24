"""
Lightweight local vector index with strict user_id document isolation.
Uses FAISS (IndexFlatIP) when installed, otherwise falls back transparently
to an exact NumPy cosine-similarity matrix index.
"""
import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

from app.rag.chunking import EvidenceChunk

try:
    import faiss  # type: ignore
    FAISS_AVAILABLE = True
except ImportError:
    faiss = None
    FAISS_AVAILABLE = False


class LocalVectorStore:
    """Per-user isolated local vector store supporting add, search, list, and delete."""

    def __init__(self, dimension: int = 384):
        self.dimension = dimension
        self.index_backend = "faiss_flat_ip" if FAISS_AVAILABLE else "numpy_exact_cosine"
        # Strict partition by user_id
        self._chunks_by_user: Dict[str, List[EvidenceChunk]] = {}
        self._vectors_by_user: Dict[str, np.ndarray] = {}
        self._faiss_by_user: Dict[str, object] = {}

    @staticmethod
    def _normalize(vectors: np.ndarray) -> np.ndarray:
        vecs = np.asarray(vectors, dtype=np.float32)
        if vecs.ndim == 1:
            vecs = vecs.reshape(1, -1)
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1.0, norms)
        return vecs / norms

    def add_chunks(self, user_id: str, chunks: List[EvidenceChunk], embeddings: np.ndarray) -> int:
        """Stores chunks strictly under user_id; rejects mismatched chunk ownership."""
        if not chunks:
            return 0
        for c in chunks:
            if c.user_id != user_id:
                raise ValueError(
                    f"User isolation violation: chunk {c.evidence_id} belongs to '{c.user_id}', not '{user_id}'."
                )
        vecs = self._normalize(embeddings)
        if vecs.shape[0] != len(chunks):
            raise ValueError("Number of embeddings must match number of chunks.")
        self.dimension = int(vecs.shape[1])

        existing_chunks = self._chunks_by_user.get(user_id, [])
        existing_ids = {c.evidence_id for c in existing_chunks}
        new_chunks: List[EvidenceChunk] = []
        new_vec_rows: List[np.ndarray] = []
        for c, v in zip(chunks, vecs):
            if c.evidence_id not in existing_ids:
                new_chunks.append(c)
                new_vec_rows.append(v)

        if not new_chunks:
            return 0

        stacked_new = np.vstack(new_vec_rows).astype(np.float32)
        if user_id in self._vectors_by_user and self._vectors_by_user[user_id].shape[0] > 0:
            self._vectors_by_user[user_id] = np.vstack([self._vectors_by_user[user_id], stacked_new])
        else:
            self._vectors_by_user[user_id] = stacked_new

        self._chunks_by_user.setdefault(user_id, []).extend(new_chunks)

        if FAISS_AVAILABLE and faiss is not None:
            index = self._faiss_by_user.get(user_id)
            if index is None:
                index = faiss.IndexFlatIP(self.dimension)
                self._faiss_by_user[user_id] = index
            index.add(stacked_new)

        return len(new_chunks)

    def get_user_chunks(self, user_id: str) -> List[EvidenceChunk]:
        return list(self._chunks_by_user.get(user_id, []))

    def delete_user_document(self, user_id: str, doc_id: str) -> int:
        chunks = self._chunks_by_user.get(user_id, [])
        if not chunks:
            return 0
        keep_indices = [i for i, c in enumerate(chunks) if c.doc_id != doc_id]
        removed = len(chunks) - len(keep_indices)
        if removed == 0:
            return 0
        self._chunks_by_user[user_id] = [chunks[i] for i in keep_indices]
        if keep_indices:
            self._vectors_by_user[user_id] = self._vectors_by_user[user_id][keep_indices]
        else:
            self._vectors_by_user[user_id] = np.zeros((0, self.dimension), dtype=np.float32)

        if FAISS_AVAILABLE and faiss is not None:
            index = faiss.IndexFlatIP(self.dimension)
            if self._vectors_by_user[user_id].shape[0] > 0:
                index.add(self._vectors_by_user[user_id])
            self._faiss_by_user[user_id] = index
        return removed

    def search(self, user_id: str, query_vector: np.ndarray, top_k: int = 5) -> List[Tuple[EvidenceChunk, float]]:
        chunks = self._chunks_by_user.get(user_id, [])
        if not chunks or top_k <= 0:
            return []
        q = self._normalize(query_vector)[0]
        k = min(top_k, len(chunks))

        if FAISS_AVAILABLE and faiss is not None and user_id in self._faiss_by_user:
            index = self._faiss_by_user[user_id]
            scores, indices = index.search(q.reshape(1, -1), k)
            return [
                (chunks[int(idx)], float(score))
                for score, idx in zip(scores[0], indices[0])
                if int(idx) >= 0
            ]

        mat = self._vectors_by_user[user_id]
        sims = mat @ q
        order = np.argsort(-sims)[:k]
        return [(chunks[int(idx)], float(sims[int(idx)])) for idx in order]

    def save_user_index(self, user_id: str, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        chunks = self._chunks_by_user.get(user_id, [])
        vecs = self._vectors_by_user.get(user_id, np.zeros((0, self.dimension), dtype=np.float32))
        (directory / f"{user_id}_chunks.json").write_text(
            json.dumps([c.model_dump() for c in chunks], indent=2),
            encoding="utf-8",
        )
        np.save(directory / f"{user_id}_vectors.npy", vecs)

    def load_user_index(self, user_id: str, directory: Path) -> int:
        chunks_path = directory / f"{user_id}_chunks.json"
        vecs_path = directory / f"{user_id}_vectors.npy"
        if not chunks_path.exists() or not vecs_path.exists():
            return 0
        raw_chunks = json.loads(chunks_path.read_text(encoding="utf-8"))
        chunks = [EvidenceChunk(**rc) for rc in raw_chunks]
        vecs = np.load(vecs_path)
        return self.add_chunks(user_id, chunks, vecs)
