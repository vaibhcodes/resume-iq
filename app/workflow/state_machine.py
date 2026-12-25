"""
Explicit 12-stage bounded AI analysis state machine (NOT autonomous multi-agent AI).
Supports three comparable execution strategies:
  - SINGLE_PASS
  - WITH_VALIDATION
  - WITH_CORRECTIVE_RETRY
Excludes sensitive document text from all trace logs.
"""
import time
from enum import Enum
from typing import Callable, Dict, List, Optional

from pydantic import BaseModel, Field

from app.auditor.hallucination_guard import AntiHallucinationGuard
from app.auditor.llm_reviewer import LLMReviewer, XYZChecklist
from app.ingestion.pii_scrubber import ContactCompleteness, PIIScrubber
from app.ingestion.segmenter import ResumeSegmenter
from app.nlp.evidence_matcher import EvidenceBasedSkillMatcher
from app.rag.chunking import build_resume_evidence_chunks
from app.rag.embeddings import EmbeddingProvider
from app.rag.retrieval import EvidenceRetriever, RetrievalMode
from app.rag.vector_store import LocalVectorStore
from app.schemas.audit import ExecutionMetadata, ExecutionMode
from app.schemas.resume import ParsedResume
from app.scoring.calculator import AuditScoreReport, ScoringCalculator


class WorkflowStage(str, Enum):
    INGESTION = "1_resume_ingestion"
    PII_SANITIZATION = "2_pii_sanitization"
    SEGMENTATION = "3_section_segmentation"
    JOB_REQUIREMENT_EXTRACTION = "4_job_requirement_extraction"
    EVIDENCE_RETRIEVAL = "5_evidence_retrieval"
    DETERMINISTIC_ANALYSIS = "6_deterministic_analysis"
    LLM_REVIEW = "7_llm_review"
    STRUCTURED_VALIDATION = "8_structured_validation"
    CLAIM_VERIFICATION = "9_unsupported_claim_verification"
    CORRECTIVE_RETRY = "10_limited_corrective_retry"
    SCORE_AGGREGATION = "11_score_aggregation"
    FINAL_REPORT = "12_final_report_generation"


class PipelineStrategy(str, Enum):
    SINGLE_PASS = "single_pass"
    WITH_VALIDATION = "with_validation"
    WITH_CORRECTIVE_RETRY = "with_corrective_retry"


class StageTrace(BaseModel):
    """Observable stage trace containing zero sensitive document content."""
    stage: WorkflowStage
    status: str  # "SUCCESS" | "SKIPPED" | "RETRY" | "REVIEW_REQUIRED" | "FALLBACK" | "FAILED"
    duration_ms: float
    retry_count: int = 0
    processing_mode: str = "DETERMINISTIC"
    error_category: Optional[str] = None


class BoundedWorkflowReport(BaseModel):
    strategy: PipelineStrategy
    completed: bool
    review_required: bool = False
    model_calls_used: int = 0
    max_model_calls: int = 4
    corrective_retries_used: int = 0
    max_corrective_retries: int = 1
    context_truncated: bool = False
    unsupported_claims_remaining: int = 0
    score_report: Optional[AuditScoreReport] = None
    execution_metadata: Optional[ExecutionMetadata] = None
    checklists: List[XYZChecklist] = Field(default_factory=list)
    traces: List[StageTrace] = Field(default_factory=list)
    total_duration_ms: float = 0.0


class BoundedAnalysisStateMachine:
    """Straightforward, deterministic-first 12-stage workflow state machine."""

    def __init__(
        self,
        reviewer: Optional[LLMReviewer] = None,
        max_model_calls: int = 4,
        max_corrective_retries: int = 1,
        max_context_chars: int = 6000,
    ):
        self.reviewer = reviewer or LLMReviewer()
        self.max_model_calls = max(0, max_model_calls)
        self.max_corrective_retries = max(0, max_corrective_retries)
        self.max_context_chars = max(200, max_context_chars)

    def run(
        self,
        raw_text: str,
        job_description: Optional[str] = None,
        strategy: PipelineStrategy = PipelineStrategy.WITH_CORRECTIVE_RETRY,
        corrector_fn: Optional[Callable[[XYZChecklist], XYZChecklist]] = None,
    ) -> BoundedWorkflowReport:
        t_total = time.perf_counter()
        traces: List[StageTrace] = []
        model_calls = 0
        corrective_retries = 0
        review_required = False
        context_truncated = False

        def _trace(
            stage: WorkflowStage,
            status: str,
            t0: float,
            retry_count: int = 0,
            mode: str = "DETERMINISTIC",
            err: Optional[str] = None,
        ) -> None:
            traces.append(
                StageTrace(
                    stage=stage,
                    status=status,
                    duration_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                    retry_count=retry_count,
                    processing_mode=mode,
                    error_category=err,
                )
            )

        # 1. Ingestion + context size limit
        t0 = time.perf_counter()
        text_in = raw_text or ""
        if len(text_in) > self.max_context_chars:
            text_in = text_in[:self.max_context_chars]
            context_truncated = True
        if not text_in.strip():
            _trace(WorkflowStage.INGESTION, "FAILED", t0, err="EMPTY_INPUT")
            return BoundedWorkflowReport(
                strategy=strategy,
                completed=False,
                review_required=True,
                context_truncated=context_truncated,
                traces=traces,
                total_duration_ms=round((time.perf_counter() - t_total) * 1000.0, 3),
            )
        _trace(WorkflowStage.INGESTION, "SUCCESS", t0)

        # 2. PII Sanitization
        t0 = time.perf_counter()
        scrubbed, _, completeness = PIIScrubber.scrub(text_in)
        _trace(WorkflowStage.PII_SANITIZATION, "SUCCESS", t0)

        # 3. Section Segmentation
        t0 = time.perf_counter()
        parsed: ParsedResume = ResumeSegmenter.build_parsed_resume(scrubbed, filename="workflow_input")
        _trace(WorkflowStage.SEGMENTATION, "SUCCESS", t0)

        # 4. Job Requirement Extraction
        t0 = time.perf_counter()
        if job_description and job_description.strip():
            jd_scrubbed, _, _ = PIIScrubber.scrub(job_description[:self.max_context_chars])
            _ = EvidenceBasedSkillMatcher.match(parsed, jd_scrubbed)
            _trace(WorkflowStage.JOB_REQUIREMENT_EXTRACTION, "SUCCESS", t0)
        else:
            jd_scrubbed = None
            _trace(WorkflowStage.JOB_REQUIREMENT_EXTRACTION, "SKIPPED", t0)

        # 5. Evidence Retrieval
        t0 = time.perf_counter()
        evidence_map: Dict[str, str] = {}
        chunks = build_resume_evidence_chunks(parsed, user_id="sm_user")
        if chunks:
            embedder = EmbeddingProvider(prefer_transformer=False)
            store = LocalVectorStore(dimension=embedder.dimension)
            store.add_chunks("sm_user", chunks, embedder.embed_texts([c.text for c in chunks]))
            retriever = EvidenceRetriever(store, embedder)
            for b in parsed.bullets:
                hits = retriever.retrieve("sm_user", b.raw_text, top_k=2, mode=RetrievalMode.HYBRID)
                evidence_map[b.id] = " ".join(h.chunk.text for h in hits)
            _trace(WorkflowStage.EVIDENCE_RETRIEVAL, "SUCCESS", t0)
        else:
            _trace(WorkflowStage.EVIDENCE_RETRIEVAL, "SKIPPED", t0)

        # 6. Deterministic Analysis
        t0 = time.perf_counter()
        profile = "JD_MATCH" if jd_scrubbed else "GENERAL"
        _trace(WorkflowStage.DETERMINISTIC_ANALYSIS, "SUCCESS", t0)

        # 7. LLM Review (respecting max_model_calls)
        t0 = time.perf_counter()
        checklists: List[XYZChecklist] = []
        exec_meta: Optional[ExecutionMetadata] = None
        if model_calls < self.max_model_calls and parsed.bullets:
            checklists, exec_meta = self.reviewer.evaluate_bullets_with_metadata(
                bullets=parsed.bullets,
                job_description=jd_scrubbed,
            )
            if exec_meta.provider.startswith("google_gemini"):
                model_calls += exec_meta.batches_processed
            llm_mode = exec_meta.actual_execution_mode.value
            llm_status = "FALLBACK" if exec_meta.fallback_used else "SUCCESS"
            _trace(WorkflowStage.LLM_REVIEW, llm_status, t0, mode=llm_mode, err=exec_meta.error_category)
        else:
            _trace(WorkflowStage.LLM_REVIEW, "SKIPPED", t0, err="MODEL_CALL_BUDGET" if parsed.bullets else None)

        # 8. Structured Response Validation
        t0 = time.perf_counter()
        if strategy == PipelineStrategy.SINGLE_PASS:
            _trace(WorkflowStage.STRUCTURED_VALIDATION, "SKIPPED", t0)
        else:
            validated_ok = all(isinstance(c, XYZChecklist) for c in checklists)
            _trace(WorkflowStage.STRUCTURED_VALIDATION, "SUCCESS" if validated_ok else "FAILED", t0)

        # 9. Unsupported Claim Verification
        t0 = time.perf_counter()
        flagged_indices: List[int] = []
        if strategy == PipelineStrategy.SINGLE_PASS:
            _trace(WorkflowStage.CLAIM_VERIFICATION, "SKIPPED", t0)
        else:
            for idx, chk in enumerate(checklists):
                if chk.critique:
                    ev_txt = evidence_map.get(chk.bullet_id, chk.original_text)
                    orig_txt = chk.critique.original_text
                    temp = chk.critique.model_copy(update={"original_text": f"{orig_txt} {ev_txt}".strip()})
                    sanitized = AntiHallucinationGuard.sanitize_critique(temp)
                    sanitized.original_text = orig_txt
                    checklists[idx] = chk.model_copy(update={"critique": sanitized})
                    if "[VERIFY" in sanitized.suggested_rewrite_with_placeholders:
                        flagged_indices.append(idx)
            _trace(
                WorkflowStage.CLAIM_VERIFICATION,
                "REVIEW_REQUIRED" if flagged_indices else "SUCCESS",
                t0,
            )

        # 10. Limited Corrective Retry
        t0 = time.perf_counter()
        if strategy != PipelineStrategy.WITH_CORRECTIVE_RETRY or not flagged_indices:
            _trace(WorkflowStage.CORRECTIVE_RETRY, "SKIPPED", t0)
        else:
            remaining: List[int] = []
            for idx in flagged_indices:
                chk = checklists[idx]
                fixed = False
                for _attempt in range(self.max_corrective_retries):
                    if corrector_fn is None or model_calls >= self.max_model_calls:
                        break
                    corrective_retries += 1
                    model_calls += 1
                    candidate = corrector_fn(chk)
                    if candidate.critique:
                        sanitized = AntiHallucinationGuard.sanitize_critique(candidate.critique)
                        candidate = candidate.model_copy(update={"critique": sanitized})
                        chk = candidate
                        if "[VERIFY" not in sanitized.suggested_rewrite_with_placeholders:
                            checklists[idx] = chk
                            fixed = True
                            break
                if not fixed:
                    checklists[idx] = chk
                    remaining.append(idx)
            flagged_indices = remaining
            if flagged_indices:
                review_required = True
            _trace(
                WorkflowStage.CORRECTIVE_RETRY,
                "REVIEW_REQUIRED" if flagged_indices else "SUCCESS",
                t0,
                retry_count=corrective_retries,
                mode="BOUNDED_RETRY",
            )

        if strategy == PipelineStrategy.WITH_VALIDATION and flagged_indices:
            review_required = True

        # 11. Score Aggregation (canonical 6-pillar calculator)
        t0 = time.perf_counter()
        score_report = ScoringCalculator.calculate_6_pillars(
            parsed_resume=parsed,
            contact_info=completeness,
            xyz_checklists=checklists,
            profile=profile,
        )
        _trace(WorkflowStage.SCORE_AGGREGATION, "SUCCESS", t0)

        # 12. Final Report Generation
        t0 = time.perf_counter()
        _trace(WorkflowStage.FINAL_REPORT, "REVIEW_REQUIRED" if review_required else "SUCCESS", t0)

        return BoundedWorkflowReport(
            strategy=strategy,
            completed=True,
            review_required=review_required,
            model_calls_used=model_calls,
            max_model_calls=self.max_model_calls,
            corrective_retries_used=corrective_retries,
            max_corrective_retries=self.max_corrective_retries,
            context_truncated=context_truncated,
            unsupported_claims_remaining=len(flagged_indices),
            score_report=score_report,
            execution_metadata=exec_meta,
            checklists=checklists,
            traces=traces,
            total_duration_ms=round((time.perf_counter() - t_total) * 1000.0, 3),
        )
