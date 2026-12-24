"""
Bounded, single-orchestrator tool-using AI workflow for evidence-based resume evaluation.
Reuses existing ResumeIQ modules with:
- Explicit typed workflow state
- Observable per-tool execution logs
- Conditional tool selection (orchestrator mode) vs fixed sequential pipeline
- Hard max_steps, per-tool timeout, and retry limits
- Graceful handling of model/tool failures
- Human confirmation flag for unsupported claims or insufficient evidence
"""
import concurrent.futures
import time
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.auditor.llm_reviewer import LLMReviewer, XYZChecklist
from app.rag.retrieval import EvidenceRetriever, RetrievalMode, RetrievedEvidence
from app.schemas.audit import ExecutionMetadata, SeverityLevel
from app.schemas.resume import ParsedResume
from app.workflow.tools import (
    APPROVED_TOOLS,
    AnalyzeJobInput,
    CalculateSkillCoverageInput,
    EvaluateBulletsInput,
    ExtractSectionsInput,
    GenerateClarificationsInput,
    ProduceFinalReportInput,
    ProduceFinalReportOutput,
    RetrieveEvidenceInput,
    ToolExecutionError,
    ValidateClaimsInput,
    build_tool_registry,
)


class WorkflowMode(str, Enum):
    FIXED_PIPELINE = "fixed_pipeline"
    ORCHESTRATOR = "orchestrator"


class ToolExecutionLog(BaseModel):
    step: int
    tool_name: str
    decision_reason: str
    status: str  # "SUCCESS" | "SKIPPED" | "FAILED" | "TIMEOUT"
    attempts: int = 0
    latency_ms: float = 0.0
    input_summary: str = ""
    output_summary: str = ""
    error: Optional[str] = None


class WorkflowState(BaseModel):
    user_id: str
    resume_text: str
    job_description: Optional[str] = None
    filename: str = "workflow_resume"
    retrieval_mode: RetrievalMode = RetrievalMode.HYBRID
    steps_taken: int = 0
    parsed_resume: Optional[ParsedResume] = None
    sections_found: List[str] = Field(default_factory=list)
    required_keywords: List[str] = Field(default_factory=list)
    evidence_by_bullet_idx: Dict[str, List[RetrievedEvidence]] = Field(default_factory=dict)
    insufficient_evidence_queries: List[str] = Field(default_factory=list)
    checklists: List[XYZChecklist] = Field(default_factory=list)
    llm_execution_metadata: Optional[ExecutionMetadata] = None
    flagged_bullet_ids: List[str] = Field(default_factory=list)
    citation_correctness: float = 1.0
    proven_ratio: float = 0.0
    missing_jd_keywords: List[str] = Field(default_factory=list)
    clarification_questions: List[Dict[str, str]] = Field(default_factory=list)
    human_confirmation_required: bool = False
    final_report: Optional[ProduceFinalReportOutput] = None


class WorkflowResult(BaseModel):
    mode: WorkflowMode
    completed: bool
    planner_mode: str
    max_steps: int
    steps_executed: int
    model_request_count: int
    total_latency_ms: float
    tools_called: List[str] = Field(default_factory=list)
    tools_skipped: List[str] = Field(default_factory=list)
    execution_history: List[ToolExecutionLog] = Field(default_factory=list)
    human_confirmation_required: bool = False
    failure_reason: Optional[str] = None
    report: Optional[ProduceFinalReportOutput] = None


class BoundedResumeOrchestrator:
    """
    Single bounded tool-using orchestrator supporting both:
    - WorkflowMode.FIXED_PIPELINE (always executes all 8 approved tools sequentially)
    - WorkflowMode.ORCHESTRATOR (conditionally selects only necessary tools)
    """

    def __init__(
        self,
        reviewer: Optional[LLMReviewer] = None,
        retriever: Optional[EvidenceRetriever] = None,
        max_steps: int = 12,
        tool_timeout_s: float = 5.0,
        max_retries: int = 1,
    ):
        self.reviewer = reviewer or LLMReviewer()
        self.retriever = retriever
        self.registry = build_tool_registry(self.reviewer, self.retriever)
        self.max_steps = max(1, max_steps)
        self.tool_timeout_s = max(0.05, tool_timeout_s)
        self.max_retries = max(0, max_retries)

    def _invoke_tool(
        self,
        step: int,
        tool_name: str,
        raw_input: BaseModel,
        decision_reason: str,
        history: List[ToolExecutionLog],
    ) -> Optional[BaseModel]:
        if tool_name not in APPROVED_TOOLS or tool_name not in self.registry:
            raise ToolExecutionError(f"Unapproved tool requested: '{tool_name}'")

        spec = self.registry[tool_name]
        validated_input = spec.input_schema.model_validate(raw_input.model_dump())

        last_err: Optional[str] = None
        attempts = 0
        status = "FAILED"
        t_start = time.perf_counter()

        for attempt in range(1, self.max_retries + 2):
            attempts = attempt
            try:
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    future = pool.submit(spec.handler, validated_input)
                    result = future.result(timeout=self.tool_timeout_s)
                validated_out = spec.output_schema.model_validate(result.model_dump())
                latency_ms = round((time.perf_counter() - t_start) * 1000.0, 3)
                history.append(
                    ToolExecutionLog(
                        step=step,
                        tool_name=tool_name,
                        decision_reason=decision_reason,
                        status="SUCCESS",
                        attempts=attempts,
                        latency_ms=latency_ms,
                        input_summary=f"keys={list(validated_input.model_fields.keys())}",
                        output_summary=f"keys={list(validated_out.model_fields.keys())}",
                    )
                )
                return validated_out
            except concurrent.futures.TimeoutError:
                status = "TIMEOUT"
                last_err = f"Tool '{tool_name}' exceeded timeout of {self.tool_timeout_s}s."
            except Exception as exc:
                status = "FAILED"
                last_err = f"{type(exc).__name__}: {exc}"

        latency_ms = round((time.perf_counter() - t_start) * 1000.0, 3)
        history.append(
            ToolExecutionLog(
                step=step,
                tool_name=tool_name,
                decision_reason=decision_reason,
                status=status,
                attempts=attempts,
                latency_ms=latency_ms,
                input_summary=f"keys={list(validated_input.model_fields.keys())}",
                error=last_err,
            )
        )
        return None

    def _record_skip(
        self,
        step: int,
        tool_name: str,
        reason: str,
        history: List[ToolExecutionLog],
        skipped: List[str],
    ) -> None:
        skipped.append(tool_name)
        history.append(
            ToolExecutionLog(
                step=step,
                tool_name=tool_name,
                decision_reason=reason,
                status="SKIPPED",
                attempts=0,
                latency_ms=0.0,
            )
        )

    def _has_user_evidence(self, user_id: str) -> bool:
        if self.retriever is None:
            return False
        return len(self.retriever.vector_store.get_user_chunks(user_id)) > 0

    def _build_citations_summary(self, evidence_map: Dict[str, List[RetrievedEvidence]]) -> List[Dict[str, Any]]:
        seen = set()
        out: List[Dict[str, Any]] = []
        for items in evidence_map.values():
            for item in items:
                eid = item.chunk.evidence_id
                if eid in seen:
                    continue
                seen.add(eid)
                out.append({
                    "evidence_id": eid,
                    "source_name": item.chunk.source_name,
                    "page_number": item.chunk.page_number,
                    "section": item.chunk.section,
                    "score": item.score,
                })
        return out

    def run(
        self,
        user_id: str,
        resume_text: str,
        job_description: Optional[str] = None,
        filename: str = "workflow_resume",
        retrieval_mode: RetrievalMode = RetrievalMode.HYBRID,
        mode: WorkflowMode = WorkflowMode.ORCHESTRATOR,
    ) -> WorkflowResult:
        t0 = time.perf_counter()
        state = WorkflowState(
            user_id=user_id,
            resume_text=resume_text,
            job_description=job_description,
            filename=filename,
            retrieval_mode=retrieval_mode,
        )
        history: List[ToolExecutionLog] = []
        tools_called: List[str] = []
        tools_skipped: List[str] = []
        failure_reason: Optional[str] = None
        model_requests = 0

        def _check_budget() -> bool:
            return len(tools_called) < self.max_steps

        # 1. Always extract resume sections first
        if not _check_budget():
            failure_reason = f"Reached max_steps={self.max_steps} before extraction."
        else:
            tools_called.append("extract_resume_sections")
            ext_out = self._invoke_tool(
                step=len(history) + 1,
                tool_name="extract_resume_sections",
                raw_input=ExtractSectionsInput(raw_text=resume_text, filename=filename),
                decision_reason="Required entry step to scrub PII locally and segment bullets.",
                history=history,
            )
            if ext_out is None:
                failure_reason = history[-1].error
                return WorkflowResult(
                    mode=mode,
                    completed=False,
                    planner_mode="fixed_sequential" if mode == WorkflowMode.FIXED_PIPELINE else "deterministic_conditional",
                    max_steps=self.max_steps,
                    steps_executed=len(tools_called),
                    model_request_count=0,
                    total_latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                    tools_called=tools_called,
                    tools_skipped=tools_skipped,
                    execution_history=history,
                    failure_reason=failure_reason,
                )
            state.parsed_resume = ext_out.parsed_resume
            state.sections_found = ext_out.sections_found

        # 2. Analyze job requirements (conditional in orchestrator mode)
        has_jd = bool(job_description and job_description.strip())
        if mode == WorkflowMode.ORCHESTRATOR and not has_jd:
            self._record_skip(
                step=len(history) + 1,
                tool_name="analyze_job_requirements",
                reason="Skipped because no job description was provided.",
                history=history,
                skipped=tools_skipped,
            )
        elif has_jd and _check_budget():
            tools_called.append("analyze_job_requirements")
            jd_out = self._invoke_tool(
                step=len(history) + 1,
                tool_name="analyze_job_requirements",
                raw_input=AnalyzeJobInput(job_description=job_description or ""),
                decision_reason="Job description provided; extracting required keywords.",
                history=history,
            )
            if jd_out is not None:
                state.required_keywords = jd_out.required_keywords
        elif mode == WorkflowMode.FIXED_PIPELINE and not has_jd:
            # Fixed pipeline still invokes the tool conceptually (counts as unnecessary call)
            self._record_skip(
                step=len(history) + 1,
                tool_name="analyze_job_requirements",
                reason="Fixed pipeline attempted JD analysis with empty JD.",
                history=history,
                skipped=tools_skipped,
            )

        # 3. Retrieve candidate evidence (conditional in orchestrator mode)
        has_evidence = self._has_user_evidence(user_id)
        if mode == WorkflowMode.ORCHESTRATOR and not has_evidence:
            self._record_skip(
                step=len(history) + 1,
                tool_name="retrieve_candidate_evidence",
                reason="Skipped because user has no indexed supporting documents.",
                history=history,
                skipped=tools_skipped,
            )
        elif _check_budget() and state.parsed_resume is not None:
            tools_called.append("retrieve_candidate_evidence")
            ev_out = self._invoke_tool(
                step=len(history) + 1,
                tool_name="retrieve_candidate_evidence",
                raw_input=RetrieveEvidenceInput(
                    user_id=user_id,
                    queries=[b.raw_text for b in state.parsed_resume.bullets],
                    top_k=2,
                    mode=retrieval_mode,
                ),
                decision_reason=(
                    "User has indexed evidence documents; retrieving top-k chunks."
                    if has_evidence else "Fixed pipeline calls retrieval unconditionally."
                ),
                history=history,
            )
            if ev_out is not None:
                state.evidence_by_bullet_idx = ev_out.evidence_by_bullet_idx
                state.insufficient_evidence_queries = ev_out.queries_with_insufficient_evidence

        # 4. Evaluate resume bullets
        if _check_budget() and state.parsed_resume is not None and state.parsed_resume.bullets:
            tools_called.append("evaluate_resume_bullets")
            eval_out = self._invoke_tool(
                step=len(history) + 1,
                tool_name="evaluate_resume_bullets",
                raw_input=EvaluateBulletsInput(
                    bullets=state.parsed_resume.bullets,
                    job_description=job_description,
                ),
                decision_reason="Evaluating extracted bullets against XYZ rubric.",
                history=history,
            )
            if eval_out is not None:
                state.checklists = eval_out.checklists
                state.llm_execution_metadata = eval_out.execution_metadata
                if eval_out.execution_metadata.provider.startswith("google_gemini"):
                    model_requests += eval_out.execution_metadata.batches_processed

        # 5. Validate supported claims & citations
        has_critiques = any(c.critique is not None for c in state.checklists)
        if mode == WorkflowMode.ORCHESTRATOR and not has_critiques:
            self._record_skip(
                step=len(history) + 1,
                tool_name="validate_supported_claims",
                reason="Skipped because no bullet rewrites/critiques were generated.",
                history=history,
                skipped=tools_skipped,
            )
        elif _check_budget():
            tools_called.append("validate_supported_claims")
            val_out = self._invoke_tool(
                step=len(history) + 1,
                tool_name="validate_supported_claims",
                raw_input=ValidateClaimsInput(
                    checklists=state.checklists,
                    evidence_by_bullet_idx=state.evidence_by_bullet_idx,
                ),
                decision_reason="Validating rewrites with AntiHallucinationGuard and citation check.",
                history=history,
            )
            if val_out is not None:
                state.checklists = val_out.sanitized_checklists
                state.flagged_bullet_ids = val_out.flagged_bullet_ids
                state.citation_correctness = val_out.citation_correctness

        # 6. Calculate skill coverage
        has_skills = bool(state.parsed_resume and (state.parsed_resume.extracted_skills or state.required_keywords))
        if mode == WorkflowMode.ORCHESTRATOR and not has_skills:
            self._record_skip(
                step=len(history) + 1,
                tool_name="calculate_skill_coverage",
                reason="Skipped because no skills section or JD keywords were present.",
                history=history,
                skipped=tools_skipped,
            )
        elif _check_budget() and state.parsed_resume is not None:
            tools_called.append("calculate_skill_coverage")
            sk_out = self._invoke_tool(
                step=len(history) + 1,
                tool_name="calculate_skill_coverage",
                raw_input=CalculateSkillCoverageInput(
                    parsed_resume=state.parsed_resume,
                    required_keywords=state.required_keywords,
                ),
                decision_reason="Checking proven vs unproven claimed skills and missing JD terms.",
                history=history,
            )
            if sk_out is not None:
                state.proven_ratio = sk_out.proven_ratio
                state.missing_jd_keywords = sk_out.missing_jd_keywords

        # 7. Generate clarification questions (conditional in orchestrator mode)
        needs_clarification = bool(
            state.flagged_bullet_ids
            or state.insufficient_evidence_queries
            or any(c.critique and c.critique.severity == SeverityLevel.CRITICAL for c in state.checklists)
        )
        if mode == WorkflowMode.ORCHESTRATOR and not needs_clarification:
            self._record_skip(
                step=len(history) + 1,
                tool_name="generate_clarification_questions",
                reason="Skipped because all bullets are quantified and no claims were flagged.",
                history=history,
                skipped=tools_skipped,
            )
        elif _check_budget():
            tools_called.append("generate_clarification_questions")
            cq_out = self._invoke_tool(
                step=len(history) + 1,
                tool_name="generate_clarification_questions",
                raw_input=GenerateClarificationsInput(
                    checklists=state.checklists,
                    flagged_bullet_ids=state.flagged_bullet_ids,
                    insufficient_evidence_queries=state.insufficient_evidence_queries,
                ),
                decision_reason="Generating targeted clarification prompts for human confirmation.",
                history=history,
            )
            if cq_out is not None:
                state.clarification_questions = cq_out.questions
                state.human_confirmation_required = cq_out.human_confirmation_required

        # 8. Produce final report
        if not _check_budget():
            failure_reason = f"Reached max_steps={self.max_steps} before final report."
        else:
            tools_called.append("produce_final_report")
            rep_out = self._invoke_tool(
                step=len(history) + 1,
                tool_name="produce_final_report",
                raw_input=ProduceFinalReportInput(
                    bullet_count=len(state.parsed_resume.bullets) if state.parsed_resume else 0,
                    sections_found=state.sections_found,
                    proven_ratio=state.proven_ratio,
                    missing_jd_keywords=state.missing_jd_keywords,
                    flagged_bullet_ids=state.flagged_bullet_ids,
                    clarification_questions=state.clarification_questions,
                    citations=self._build_citations_summary(state.evidence_by_bullet_idx),
                    human_confirmation_required=state.human_confirmation_required,
                    llm_execution_metadata=state.llm_execution_metadata,
                ),
                decision_reason="Assembling final structured audit report.",
                history=history,
            )
            if rep_out is not None:
                state.final_report = rep_out
            else:
                failure_reason = history[-1].error

        return WorkflowResult(
            mode=mode,
            completed=state.final_report is not None and failure_reason is None,
            planner_mode="fixed_sequential" if mode == WorkflowMode.FIXED_PIPELINE else "deterministic_conditional",
            max_steps=self.max_steps,
            steps_executed=len(tools_called),
            model_request_count=model_requests,
            total_latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            tools_called=tools_called,
            tools_skipped=tools_skipped,
            execution_history=history,
            human_confirmation_required=state.human_confirmation_required,
            failure_reason=failure_reason,
            report=state.final_report,
        )
