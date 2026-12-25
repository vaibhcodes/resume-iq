"""Phase 05 unit and integration tests for evidence-grounded RAG."""
from app.ingestion.segmenter import ResumeSegmenter
from app.rag.chunking import build_resume_evidence_chunks
from app.rag.citations import VerificationStatus, validate_citations
from app.rag.embeddings import EmbeddingProvider
from app.rag.retrieval import EvidenceRetriever, RetrievalMode
from app.rag.vector_store import LocalVectorStore


def _setup_resume_rag():
    resume = """
EXPERIENCE
Senior Engineer | Acme (2022 - Present)
- Optimized Postgres queries using Redis caching, reducing latency by 42% to 180ms.
- Built automated pytest CI suite covering 64 FastAPI endpoints.

PROJECTS
ML Classifier
- Trained churn prediction model using sklearn and Python on 120,000 records.
"""
    parsed = ResumeSegmenter.build_parsed_resume(resume, filename="sample.txt")
    chunks = build_resume_evidence_chunks(parsed, user_id="u_rag")
    embedder = EmbeddingProvider()
    store = LocalVectorStore(dimension=embedder.dimension)
    store.add_chunks("u_rag", chunks, embedder.embed_texts([c.text for c in chunks]))
    retriever = EvidenceRetriever(store, embedder)
    return parsed, chunks, retriever


def test_build_resume_evidence_chunks_preserves_version_and_skills():
    parsed, chunks, _ = _setup_resume_rag()
    assert len(chunks) == 3
    for ch in chunks:
        assert ch.document_version == parsed.version_id
        assert ch.bullet_id is not None
        assert ch.original_text is not None
        assert ch.normalized_text is not None
    assert "postgresql" in chunks[0].associated_skills
    assert "scikit-learn" in chunks[2].associated_skills


def test_all_five_retrieval_modes_return_relevant_top_hit():
    _, _, retriever = _setup_resume_rag()
    query = "PostgreSQL and Redis query latency"
    for mode in (
        RetrievalMode.EXACT_ALIAS,
        RetrievalMode.KEYWORD,
        RetrievalMode.DENSE,
        RetrievalMode.HYBRID,
        RetrievalMode.RRF,
    ):
        hits = retriever.retrieve("u_rag", query, top_k=2, mode=mode)
        assert len(hits) >= 1
        assert "Postgres" in hits[0].chunk.text or "Redis" in hits[0].chunk.text


def test_context_budget_limits_retrieved_words():
    _, _, retriever = _setup_resume_rag()
    hits = retriever.retrieve(
        "u_rag",
        "Python Postgres pytest",
        top_k=5,
        mode=RetrievalMode.HYBRID,
        max_context_words=14,
    )
    assert len(hits) == 1


def test_citation_validation_enforces_current_resume_version():
    parsed, _, retriever = _setup_resume_rag()
    hits = retriever.retrieve("u_rag", "Redis caching", top_k=1, mode=RetrievalMode.HYBRID)
    valid_eid = hits[0].chunk.evidence_id

    ok = validate_citations(f"Grounded claim [{valid_eid}]", hits, expected_version=parsed.version_id)
    assert ok["all_valid"] is True
    assert ok["citation_correctness"] == 1.0

    wrong_ver = validate_citations(f"Stale claim [{valid_eid}]", hits, expected_version="v_old_version")
    assert wrong_ver["all_valid"] is False
    assert wrong_ver["citation_correctness"] == 0.0

    fake = validate_citations("Made up [EV_FAKE_999]", hits, expected_version=parsed.version_id)
    assert fake["all_valid"] is False
    assert "EV_FAKE_999" in fake["invalid_ids"]


def test_empty_retrieval_behavior_is_graceful():
    _, _, retriever = _setup_resume_rag()
    hits = retriever.retrieve("nonexistent_user", "Python", top_k=3, mode=RetrievalMode.RRF)
    assert hits == []
    assert VerificationStatus.MISSING_EVIDENCE.value == "MISSING_EVIDENCE"
