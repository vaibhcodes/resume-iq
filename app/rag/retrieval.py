"""
Three-mode evidence retrieval engine enforcing strict user_id isolation:
- KEYWORD: BM25-style IDF-weighted lexical matching.
- DENSE: Cosine similarity over local embeddings in LocalVectorStore.
- HYBRID: Score fusion combining normalized BM25 and dense cosine similarity.
"""
import math
import re
from collections import Counter
from enum import Enum
from typing import Dict, List, Tuple

from pydantic import BaseModel, Field

from app.rag.chunking import EvidenceChunk
from app.rag.embeddings import EmbeddingProvider
from app.rag.vector_store import LocalVectorStore

_STOPWORDS = {
    "a", "an", "the", "and", "or", "in", "on", "at", "to", "for", "of", "with",
    "by", "from", "as", "is", "was", "were", "be", "been", "that", "this", "it",
    "using", "via", "into", "over", "under", "across", "our", "my", "their",
}
_TOKEN_RE = re.compile(r'[A-Za-z0-9+#._%-]+')


class RetrievalMode(str, Enum):
    KEYWORD = "keyword"
    DENSE = "dense"
    HYBRID = "hybrid"


class RetrievedEvidence(BaseModel):
    chunk: EvidenceChunk
    score: float
    rank: int = Field(..., ge=1)
    retrieval_mode: RetrievalMode
    keyword_score: float = 0.0
    dense_score: float = 0.0


def _tokenize(text: str) -> List[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text or "") if t.lower() not in _STOPWORDS and len(t) > 1]


def _bm25_scores(query: str, chunks: List[EvidenceChunk], k1: float = 1.5, b: float = 0.75) -> Dict[str, float]:
    q_tokens = _tokenize(query)
    if not q_tokens or not chunks:
        return {c.evidence_id: 0.0 for c in chunks}

    docs_tokens = [_tokenize(c.text) for c in chunks]
    doc_lens = [len(dt) for dt in docs_tokens]
    avgdl = sum(doc_lens) / len(doc_lens) if doc_lens else 1.0
    n_docs = len(chunks)

    df: Counter = Counter()
    for dt in docs_tokens:
        for tok in set(dt):
            df[tok] += 1

    scores: Dict[str, float] = {}
    for chunk, dt, dl in zip(chunks, docs_tokens, doc_lens):
        tf = Counter(dt)
        score = 0.0
        for qt in q_tokens:
            freq = tf.get(qt, 0)
            if freq == 0:
                continue
            idf = math.log(1.0 + (n_docs - df[qt] + 0.5) / (df[qt] + 0.5))
            denom = freq + k1 * (1.0 - b + b * (dl / max(avgdl, 1.0)))
            score += idf * ((freq * (k1 + 1.0)) / denom)
        scores[chunk.evidence_id] = score
    return scores


class EvidenceRetriever:
    """Retrieves top-k evidence chunks strictly isolated to a single user_id."""

    def __init__(
        self,
        vector_store: LocalVectorStore,
        embedder: EmbeddingProvider,
        hybrid_alpha: float = 0.55,
    ):
        self.vector_store = vector_store
        self.embedder = embedder
        self.hybrid_alpha = max(0.0, min(1.0, hybrid_alpha))

    def retrieve(
        self,
        user_id: str,
        query: str,
        top_k: int = 3,
        mode: RetrievalMode = RetrievalMode.HYBRID,
    ) -> List[RetrievedEvidence]:
        chunks = self.vector_store.get_user_chunks(user_id)
        if not chunks or not query.strip() or top_k <= 0:
            return []

        kw_raw = _bm25_scores(query, chunks)
        # Scale BM25 scores against query-length expectation rather than forcing
        # the top accidental match to 1.0 (which defeats abstention on out-of-scope queries).
        q_len = max(1, len(_tokenize(query)))
        kw_scale = max(3.5, q_len * 1.4)
        kw_norm = {cid: min(1.0, val / kw_scale) for cid, val in kw_raw.items()}

        dense_raw: Dict[str, float] = {c.evidence_id: 0.0 for c in chunks}
        if mode in (RetrievalMode.DENSE, RetrievalMode.HYBRID):
            q_vec = self.embedder.embed_query(query)
            dense_hits = self.vector_store.search(user_id, q_vec, top_k=len(chunks))
            for chunk, score in dense_hits:
                dense_raw[chunk.evidence_id] = max(0.0, float(score))

        scored: List[Tuple[EvidenceChunk, float, float, float]] = []
        for c in chunks:
            ks = kw_norm.get(c.evidence_id, 0.0)
            ds = dense_raw.get(c.evidence_id, 0.0)
            if mode == RetrievalMode.KEYWORD:
                final = ks
            elif mode == RetrievalMode.DENSE:
                final = ds
            else:
                final = self.hybrid_alpha * ds + (1.0 - self.hybrid_alpha) * ks
            scored.append((c, final, ks, ds))

        scored.sort(key=lambda item: (-item[1], item[0].evidence_id))
        top = scored[:top_k]
        return [
            RetrievedEvidence(
                chunk=chunk,
                score=round(final, 4),
                rank=idx,
                retrieval_mode=mode,
                keyword_score=round(ks, 4),
                dense_score=round(ds, 4),
            )
            for idx, (chunk, final, ks, ds) in enumerate(top, start=1)
        ]
