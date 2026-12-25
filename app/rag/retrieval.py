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

from app.ingestion.normalizer import extract_canonical_skills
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
    EXACT_ALIAS = "exact_alias"
    KEYWORD = "keyword"
    DENSE = "dense"
    HYBRID = "hybrid"
    RRF = "rrf"


class RetrievedEvidence(BaseModel):
    chunk: EvidenceChunk
    score: float
    rank: int = Field(..., ge=1)
    retrieval_mode: RetrievalMode
    exact_alias_score: float = 0.0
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

    def _exact_alias_scores(self, query: str, chunks: List[EvidenceChunk]) -> Dict[str, float]:
        q_skills = set(extract_canonical_skills(query))
        if not q_skills:
            return {c.evidence_id: 0.0 for c in chunks}
        scores: Dict[str, float] = {}
        for c in chunks:
            c_skills = set(c.associated_skills) if c.associated_skills else set(extract_canonical_skills(c.text))
            overlap = len(q_skills & c_skills)
            scores[c.evidence_id] = round(overlap / len(q_skills), 4) if overlap > 0 else 0.0
        return scores

    @staticmethod
    def _reciprocal_rank_fusion(
        rankings: List[List[str]],
        k: int = 60,
    ) -> Dict[str, float]:
        fused: Dict[str, float] = {}
        for ranking in rankings:
            for rank_idx, cid in enumerate(ranking, start=1):
                fused[cid] = fused.get(cid, 0.0) + (1.0 / (k + rank_idx))
        return fused

    def retrieve(
        self,
        user_id: str,
        query: str,
        top_k: int = 3,
        mode: RetrievalMode = RetrievalMode.HYBRID,
        max_context_words: Optional[int] = None,
    ) -> List[RetrievedEvidence]:
        chunks = self.vector_store.get_user_chunks(user_id)
        if not chunks or not query.strip() or top_k <= 0:
            return []

        exact_raw = self._exact_alias_scores(query, chunks)
        kw_raw = _bm25_scores(query, chunks)
        # Scale BM25 scores against query-length expectation rather than forcing
        # the top accidental match to 1.0 (which defeats abstention on out-of-scope queries).
        q_len = max(1, len(_tokenize(query)))
        kw_scale = max(3.5, q_len * 1.4)
        kw_norm = {cid: min(1.0, val / kw_scale) for cid, val in kw_raw.items()}

        dense_raw: Dict[str, float] = {c.evidence_id: 0.0 for c in chunks}
        if mode in (RetrievalMode.DENSE, RetrievalMode.HYBRID, RetrievalMode.RRF):
            q_vec = self.embedder.embed_query(query)
            dense_hits = self.vector_store.search(user_id, q_vec, top_k=len(chunks))
            for chunk, score in dense_hits:
                dense_raw[chunk.evidence_id] = max(0.0, float(score))

        rrf_scores: Dict[str, float] = {}
        if mode == RetrievalMode.RRF:
            exact_rank = [c.evidence_id for c in sorted(chunks, key=lambda x: -exact_raw.get(x.evidence_id, 0.0)) if exact_raw.get(c.evidence_id, 0.0) > 0]
            kw_rank = [c.evidence_id for c in sorted(chunks, key=lambda x: -kw_norm.get(x.evidence_id, 0.0)) if kw_norm.get(c.evidence_id, 0.0) > 0]
            dense_rank = [c.evidence_id for c in sorted(chunks, key=lambda x: -dense_raw.get(x.evidence_id, 0.0))]
            rrf_scores = self._reciprocal_rank_fusion([exact_rank, kw_rank, dense_rank])

        scored: List[Tuple[EvidenceChunk, float, float, float, float]] = []
        for c in chunks:
            es = exact_raw.get(c.evidence_id, 0.0)
            ks = kw_norm.get(c.evidence_id, 0.0)
            ds = dense_raw.get(c.evidence_id, 0.0)
            if mode == RetrievalMode.EXACT_ALIAS:
                final = es
            elif mode == RetrievalMode.KEYWORD:
                final = ks
            elif mode == RetrievalMode.DENSE:
                final = ds
            elif mode == RetrievalMode.RRF:
                final = rrf_scores.get(c.evidence_id, 0.0)
            else:
                final = self.hybrid_alpha * ds + (1.0 - self.hybrid_alpha) * ks
            scored.append((c, final, es, ks, ds))

        scored.sort(key=lambda item: (-item[1], item[0].evidence_id))

        # Deduplicate identical text chunks & enforce optional context word budget
        selected: List[RetrievedEvidence] = []
        seen_texts = set()
        used_words = 0
        for chunk, final, es, ks, ds in scored:
            if len(selected) >= top_k:
                break
            norm_key = (chunk.normalized_text or chunk.text).strip().lower()
            if norm_key in seen_texts:
                continue
            wcount = len(chunk.text.split())
            if max_context_words is not None and used_words > 0 and (used_words + wcount) > max_context_words:
                continue
            seen_texts.add(norm_key)
            used_words += wcount
            selected.append(
                RetrievedEvidence(
                    chunk=chunk,
                    score=round(final, 4),
                    rank=len(selected) + 1,
                    retrieval_mode=mode,
                    exact_alias_score=round(es, 4),
                    keyword_score=round(ks, 4),
                    dense_score=round(ds, 4),
                )
            )
        return selected
