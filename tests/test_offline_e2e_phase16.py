"""Phase 16 offline end-to-end smoke test across the entire ResumeIQ pipeline."""
from pathlib import Path

from app.auditor.llm_reviewer import LLMReviewer
from app.ingestion.pii_scrubber import PIIScrubber
from app.ingestion.segmenter import ResumeSegmenter
from app.nlp.evidence_matcher import EvidenceBasedSkillMatcher
from app.rag.chunking import build_resume_evidence_chunks
from app.rag.embeddings import EmbeddingProvider
from app.rag.retrieval import EvidenceRetriever, RetrievalMode
from app.rag.vector_store import LocalVectorStore
from app.schemas.audit import ExecutionMode
from app.scoring.calculator import ScoringCalculator
from app.workflow.state_machine import BoundedAnalysisStateMachine, PipelineStrategy


def test_full_offline_end_to_end_demo_pipeline():
    ex_dir = Path(__file__).resolve().parent.parent / "examples"
    raw_resume = (ex_dir / "sample_ml_resume.txt").read_text(encoding="utf-8")
    raw_jd = (ex_dir / "sample_job_description.txt").read_text(encoding="utf-8")

    # 1. Local PII Scrubbing
    scrubbed, pii_audit, completeness = PIIScrubber.scrub(raw_resume)
    assert "maya.chen.demo@example.com" not in scrubbed
    assert "100-2000" not in scrubbed
    assert len(pii_audit["emails"]) == 1
    assert len(pii_audit["phones"]) == 1

    # 2. Segmentation
    parsed = ResumeSegmenter.build_parsed_resume(scrubbed, filename="sample_ml_resume.txt")
    assert len(parsed.bullets) >= 3

    # 3. Evidence-Based Skill Matching
    match_report = EvidenceBasedSkillMatcher.match(parsed, raw_jd)
    assert match_report.jd_alignment_score >= 0.0
    assert "python" in match_report.matched_requirements

    # 4. In-Memory RAG Retrieval
    chunks = build_resume_evidence_chunks(parsed, user_id="e2e_user")
    embedder = EmbeddingProvider(prefer_transformer=False)
    store = LocalVectorStore(dimension=embedder.dimension)
    store.add_chunks("e2e_user", chunks, embedder.embed_texts([c.text for c in chunks]))
    retriever = EvidenceRetriever(store, embedder)
    hits = retriever.retrieve("e2e_user", "PyTorch retinal disease", top_k=2, mode=RetrievalMode.HYBRID)
    assert len(hits) >= 1

    # 5. Offline LLM Reviewer with Explicit Metadata
    checklists, meta = LLMReviewer(api_key="").evaluate_bullets_with_metadata(parsed.bullets, job_description=raw_jd)
    assert len(checklists) == len(parsed.bullets)
    assert meta.actual_execution_mode == ExecutionMode.OFFLINE_NO_CLIENT
    assert meta.fallback_used is True

    # 6. Canonical 6-Pillar Scoring
    score_report = ScoringCalculator.calculate_6_pillars(
        parsed_resume=parsed,
        contact_info=completeness,
        xyz_checklists=checklists,
        profile="JD_MATCH",
    )
    assert score_report.deterministic_ratio == 0.80
    assert 0.0 <= score_report.overall_score <= 100.0

    # 7. 12-Stage Bounded State Machine
    wf = BoundedAnalysisStateMachine(reviewer=LLMReviewer(api_key="")).run(
        raw_resume, job_description=raw_jd, strategy=PipelineStrategy.WITH_CORRECTIVE_RETRY
    )
    assert wf.completed is True
    assert len(wf.traces) == 12
