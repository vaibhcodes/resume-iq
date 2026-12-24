import time

from app.auditor.llm_reviewer import LLMReviewer
from app.rag.chunking import DocumentType, EvidenceChunker, SourceDocument
from app.rag.embeddings import EmbeddingProvider
from app.rag.retrieval import EvidenceRetriever, RetrievalMode
from app.rag.vector_store import LocalVectorStore
from app.workflow.orchestrator import BoundedResumeOrchestrator, WorkflowMode


def _setup_orchestrator_with_evidence(max_steps: int = 12, timeout_s: float = 5.0, max_retries: int = 1):
    embedder = EmbeddingProvider()
    store = LocalVectorStore(dimension=embedder.dimension)
    chunker = EvidenceChunker()
    doc = SourceDocument(
        doc_id="d1",
        user_id="u1",
        source_name="project.md",
        doc_type=DocumentType.PROJECT_DESCRIPTION,
        pages={1: "CACHING\nBuilt Redis caching layer reducing p99 API latency by 42%."},
        permission_confirmed=True,
    )
    chunks = chunker.chunk_document(doc)
    store.add_chunks("u1", chunks, embedder.embed_texts([c.text for c in chunks]))
    retriever = EvidenceRetriever(store, embedder)
    return BoundedResumeOrchestrator(
        reviewer=LLMReviewer(api_key=""),
        retriever=retriever,
        max_steps=max_steps,
        tool_timeout_s=timeout_s,
        max_retries=max_retries,
    )


def test_orchestrator_full_workflow_with_evidence_and_jd():
    orch = _setup_orchestrator_with_evidence()
    resume = (
        "EXPERIENCE\nBackend Engineer | Corp (2022 - Present)\n"
        "- Built Redis caching layer for APIs.\n\n"
        "SKILLS\nPython, Redis, PostgreSQL"
    )
    res = orch.run(
        user_id="u1",
        resume_text=resume,
        job_description="Hiring Python and Redis Backend Engineer.",
        mode=WorkflowMode.ORCHESTRATOR,
    )
    assert res.completed is True
    assert "retrieve_candidate_evidence" in res.tools_called
    assert "analyze_job_requirements" in res.tools_called
    assert "produce_final_report" in res.tools_called
    assert len(res.execution_history) >= 6
    assert res.report is not None
    assert len(res.report.citations) >= 1


def test_orchestrator_skips_unnecessary_tools_without_jd_or_evidence():
    orch = _setup_orchestrator_with_evidence()
    resume = (
        "EXPERIENCE\nEngineer | Corp (2022 - Present)\n"
        "- Optimized PostgreSQL queries reducing latency by 35%.\n\n"
        "SKILLS\nPostgreSQL"
    )
    res = orch.run(
        user_id="user_without_docs",
        resume_text=resume,
        job_description=None,
        mode=WorkflowMode.ORCHESTRATOR,
    )
    assert res.completed is True
    assert "analyze_job_requirements" in res.tools_skipped
    assert "retrieve_candidate_evidence" in res.tools_skipped
    assert "generate_clarification_questions" in res.tools_skipped


def test_orchestrator_enforces_max_steps_bound():
    orch = _setup_orchestrator_with_evidence(max_steps=2)
    resume = (
        "EXPERIENCE\nEngineer | Corp (2022 - Present)\n"
        "- Built backend APIs in Python.\n\n"
        "SKILLS\nPython"
    )
    res = orch.run(user_id="u1", resume_text=resume, job_description="Python SWE", mode=WorkflowMode.ORCHESTRATOR)
    assert res.completed is False
    assert res.steps_executed <= 2
    assert res.failure_reason is not None


def test_orchestrator_handles_tool_timeout_gracefully():
    orch = _setup_orchestrator_with_evidence(timeout_s=0.05, max_retries=0)
    orig_handler = orch.registry["extract_resume_sections"].handler

    def _slow_handler(inp):
        time.sleep(0.25)
        return orig_handler(inp)

    orch.registry["extract_resume_sections"].handler = _slow_handler
    res = orch.run(user_id="u1", resume_text="EXPERIENCE\n- Built API.", mode=WorkflowMode.ORCHESTRATOR)
    assert res.completed is False
    assert res.execution_history[0].status == "TIMEOUT"
    assert res.failure_reason is not None


def test_orchestrator_retries_transient_tool_failure():
    orch = _setup_orchestrator_with_evidence(max_retries=1)
    orig_handler = orch.registry["extract_resume_sections"].handler
    calls = {"n": 0}

    def _flaky_handler(inp):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("transient glitch")
        return orig_handler(inp)

    orch.registry["extract_resume_sections"].handler = _flaky_handler
    res = orch.run(user_id="u1", resume_text="EXPERIENCE\n- Built API.", mode=WorkflowMode.ORCHESTRATOR)
    assert res.completed is True
    assert res.execution_history[0].attempts == 2
    assert res.execution_history[0].status == "SUCCESS"
