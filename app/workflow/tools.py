"""
Typed, approved tool definitions reusing ResumeIQ's existing ingestion, NLP,
RAG, LLM reviewer, and anti-hallucination guardrail modules.
"""
from typing import Any, Callable, Dict, List, Optional, Type

from pydantic import BaseModel, Field

from app.auditor.hallucination_guard import AntiHallucinationGuard
from app.auditor.llm_reviewer import LLMReviewer, XYZChecklist
from app.ingestion.pii_scrubber import PIIScrubber
from app.ingestion.segmenter import ResumeSegmenter
from app.nlp.skill_verifier import SkillVerifier
from app.rag.citations import validate_citations
from app.rag.retrieval import EvidenceRetriever, RetrievalMode, RetrievedEvidence
from app.schemas.audit import BulletCritique, ExecutionMetadata, SeverityLevel
from app.schemas.resume import BulletItem, ParsedResume


class ToolExecutionError(RuntimeError):
    """Raised when a tool fails validation or execution."""


# ---------------- Tool Input / Output Schemas ----------------

class ExtractSectionsInput(BaseModel):
    raw_text: str = Field(..., min_length=1)
    filename: str = "workflow_resume"


class ExtractSectionsOutput(BaseModel):
    scrubbed_text: str
    parsed_resume: ParsedResume
    pii_redacted_count: int
    sections_found: List[str]
    bullet_count: int


class AnalyzeJobInput(BaseModel):
    job_description: str = Field(..., min_length=1)


class AnalyzeJobOutput(BaseModel):
    scrubbed_jd: str
    required_keywords: List[str]
    pii_redacted_count: int


class RetrieveEvidenceInput(BaseModel):
    user_id: str = Field(..., min_length=1)
    queries: List[str]
    top_k: int = Field(default=2, ge=1, le=10)
    mode: RetrievalMode = RetrievalMode.HYBRID


class RetrieveEvidenceOutput(BaseModel):
    evidence_by_bullet_idx: Dict[str, List[RetrievedEvidence]]
    total_chunks_retrieved: int
    queries_with_insufficient_evidence: List[str]


class EvaluateBulletsInput(BaseModel):
    bullets: List[BulletItem]
    job_description: Optional[str] = None
    model_name: str = "gemini-2.5-flash"


class EvaluateBulletsOutput(BaseModel):
    checklists: List[XYZChecklist]
    execution_metadata: ExecutionMetadata


class ValidateClaimsInput(BaseModel):
    checklists: List[XYZChecklist]
    evidence_by_bullet_idx: Dict[str, List[RetrievedEvidence]] = Field(default_factory=dict)


class ValidateClaimsOutput(BaseModel):
    sanitized_checklists: List[XYZChecklist]
    flagged_bullet_ids: List[str]
    citation_correctness: float
    unsupported_claim_count: int


class CalculateSkillCoverageInput(BaseModel):
    parsed_resume: ParsedResume
    required_keywords: List[str] = Field(default_factory=list)


class CalculateSkillCoverageOutput(BaseModel):
    total_skills_claimed: int
    proven_skills_count: int
    unproven_skills_count: int
    proven_ratio: float
    missing_jd_keywords: List[str]


class GenerateClarificationsInput(BaseModel):
    checklists: List[XYZChecklist]
    flagged_bullet_ids: List[str] = Field(default_factory=list)
    insufficient_evidence_queries: List[str] = Field(default_factory=list)


class GenerateClarificationsOutput(BaseModel):
    questions: List[Dict[str, str]]
    human_confirmation_required: bool


class ProduceFinalReportInput(BaseModel):
    bullet_count: int
    sections_found: List[str]
    proven_ratio: float
    missing_jd_keywords: List[str]
    flagged_bullet_ids: List[str]
    clarification_questions: List[Dict[str, str]]
    citations: List[Dict[str, Any]]
    human_confirmation_required: bool
    llm_execution_metadata: Optional[ExecutionMetadata] = None


class ProduceFinalReportOutput(BaseModel):
    summary: str
    bullet_count: int
    sections_found: List[str]
    proven_ratio: float
    missing_jd_keywords: List[str]
    flagged_bullet_ids: List[str]
    clarification_questions: List[Dict[str, str]]
    citations: List[Dict[str, Any]]
    human_confirmation_required: bool
    llm_execution_metadata: Optional[ExecutionMetadata] = None


# ---------------- Tool Implementations ----------------

def _run_extract_resume_sections(inp: ExtractSectionsInput) -> ExtractSectionsOutput:
    scrubbed, pii_audit, _ = PIIScrubber.scrub(inp.raw_text)
    parsed = ResumeSegmenter.build_parsed_resume(redacted_text=scrubbed, filename=inp.filename)
    return ExtractSectionsOutput(
        scrubbed_text=scrubbed,
        parsed_resume=parsed,
        pii_redacted_count=sum(len(v) for v in pii_audit.values()),
        sections_found=[s.value for s in parsed.sections.keys()],
        bullet_count=len(parsed.bullets),
    )


def _run_analyze_job_requirements(inp: AnalyzeJobInput) -> AnalyzeJobOutput:
    scrubbed_jd, pii_audit, _ = PIIScrubber.scrub(inp.job_description)
    jd_lower = scrubbed_jd.lower()
    known_terms = sorted(set(SkillVerifier.SKILL_ALIASES.keys()))
    required = [t for t in known_terms if t in jd_lower]
    return AnalyzeJobOutput(
        scrubbed_jd=scrubbed_jd,
        required_keywords=required,
        pii_redacted_count=sum(len(v) for v in pii_audit.values()),
    )


def _make_retrieve_evidence_fn(retriever: Optional[EvidenceRetriever], min_score: float = 0.25):
    def _run(inp: RetrieveEvidenceInput) -> RetrieveEvidenceOutput:
        if retriever is None:
            return RetrieveEvidenceOutput(
                evidence_by_bullet_idx={},
                total_chunks_retrieved=0,
                queries_with_insufficient_evidence=list(inp.queries),
            )
        evidence_map: Dict[str, List[RetrievedEvidence]] = {}
        insufficient: List[str] = []
        total = 0
        for idx, q in enumerate(inp.queries):
            hits = retriever.retrieve(user_id=inp.user_id, query=q, top_k=inp.top_k, mode=inp.mode)
            if not hits or hits[0].score < min_score:
                insufficient.append(q)
                evidence_map[str(idx)] = []
            else:
                evidence_map[str(idx)] = hits
                total += len(hits)
        return RetrieveEvidenceOutput(
            evidence_by_bullet_idx=evidence_map,
            total_chunks_retrieved=total,
            queries_with_insufficient_evidence=insufficient,
        )
    return _run


def _make_evaluate_bullets_fn(reviewer: LLMReviewer):
    def _run(inp: EvaluateBulletsInput) -> EvaluateBulletsOutput:
        checklists, meta = reviewer.evaluate_bullets_with_metadata(
            bullets=inp.bullets,
            job_description=inp.job_description,
            model_name=inp.model_name,
        )
        return EvaluateBulletsOutput(checklists=checklists, execution_metadata=meta)
    return _run


def _run_validate_supported_claims(inp: ValidateClaimsInput) -> ValidateClaimsOutput:
    flagged: List[str] = []
    cit_scores: List[float] = []
    unsupported_count = 0
    sanitized: List[XYZChecklist] = []

    for idx, chk in enumerate(inp.checklists):
        ev_hits = inp.evidence_by_bullet_idx.get(str(idx), [])
        if chk.critique:
            # Ground original_text with retrieved evidence so verified evidence metrics are not false-flagged
            orig = chk.critique.original_text
            grounded_orig = orig + (" " + " ".join(h.chunk.text for h in ev_hits) if ev_hits else "")
            temp = chk.critique.model_copy(update={"original_text": grounded_orig})
            checked = AntiHallucinationGuard.sanitize_critique(temp)
            checked.original_text = orig
            if "[VERIFY" in checked.suggested_rewrite_with_placeholders:
                flagged.append(chk.bullet_id)
                unsupported_count += 1
            if ev_hits:
                cit = validate_citations(checked.suggested_rewrite_with_placeholders, ev_hits)
                if not cit["cited_ids"]:
                    top = ev_hits[0].chunk
                    checked.suggested_rewrite_with_placeholders += f" [{top.evidence_id}]"
                    cit = validate_citations(checked.suggested_rewrite_with_placeholders, ev_hits)
                cit_scores.append(float(cit["citation_correctness"]))
            chk = chk.model_copy(update={"critique": checked})
        sanitized.append(chk)

    avg_cit = round(sum(cit_scores) / len(cit_scores), 4) if cit_scores else 1.0
    return ValidateClaimsOutput(
        sanitized_checklists=sanitized,
        flagged_bullet_ids=flagged,
        citation_correctness=avg_cit,
        unsupported_claim_count=unsupported_count,
    )


def _run_calculate_skill_coverage(inp: CalculateSkillCoverageInput) -> CalculateSkillCoverageOutput:
    report = SkillVerifier.verify_skills(inp.parsed_resume)
    resume_lower = inp.parsed_resume.redacted_text.lower()
    missing = [kw for kw in inp.required_keywords if kw not in resume_lower]
    return CalculateSkillCoverageOutput(
        total_skills_claimed=report.total_skills_claimed,
        proven_skills_count=report.proven_skills_count,
        unproven_skills_count=report.unproven_skills_count,
        proven_ratio=report.proven_ratio,
        missing_jd_keywords=missing,
    )


def _run_generate_clarification_questions(inp: GenerateClarificationsInput) -> GenerateClarificationsOutput:
    questions: List[Dict[str, str]] = []
    flagged_set = set(inp.flagged_bullet_ids)
    for chk in inp.checklists:
        if chk.bullet_id in flagged_set or (chk.critique and chk.critique.severity == SeverityLevel.CRITICAL):
            q_text = (
                chk.critique.clarifying_question
                if chk.critique and chk.critique.clarifying_question
                else "What verified metric or technical artifact supports this bullet?"
            )
            reason = "UNSUPPORTED_OR_UNVERIFIED_CLAIM" if chk.bullet_id in flagged_set else "MISSING_QUANTIFICATION"
            questions.append({
                "bullet_id": chk.bullet_id,
                "reason": reason,
                "question": q_text,
            })
    for iq in inp.insufficient_evidence_queries:
        questions.append({
            "bullet_id": "evidence_gap",
            "reason": "INSUFFICIENT_EVIDENCE",
            "question": f"Please upload supporting evidence (report/cert/doc) for: '{iq[:120]}'",
        })
    return GenerateClarificationsOutput(
        questions=questions,
        human_confirmation_required=bool(flagged_set or inp.insufficient_evidence_queries),
    )


def _run_produce_final_report(inp: ProduceFinalReportInput) -> ProduceFinalReportOutput:
    summary = (
        f"Evaluated {inp.bullet_count} bullet(s) across {len(inp.sections_found)} section(s). "
        f"Skill proof ratio: {int(inp.proven_ratio * 100)}%. "
        f"Missing JD keywords: {len(inp.missing_jd_keywords)}. "
        f"Clarifications needed: {len(inp.clarification_questions)}."
    )
    if inp.human_confirmation_required:
        summary += " Human confirmation required for flagged or unsupported claims."
    return ProduceFinalReportOutput(
        summary=summary,
        bullet_count=inp.bullet_count,
        sections_found=inp.sections_found,
        proven_ratio=inp.proven_ratio,
        missing_jd_keywords=inp.missing_jd_keywords,
        flagged_bullet_ids=inp.flagged_bullet_ids,
        clarification_questions=inp.clarification_questions,
        citations=inp.citations,
        human_confirmation_required=inp.human_confirmation_required,
        llm_execution_metadata=inp.llm_execution_metadata,
    )


class ToolSpec(BaseModel):
    name: str
    description: str
    input_schema: Type[BaseModel]
    output_schema: Type[BaseModel]
    handler: Callable[[Any], BaseModel]

    model_config = {"arbitrary_types_allowed": True}


def build_tool_registry(
    reviewer: Optional[LLMReviewer] = None,
    retriever: Optional[EvidenceRetriever] = None,
) -> Dict[str, ToolSpec]:
    active_reviewer = reviewer or LLMReviewer()
    return {
        "extract_resume_sections": ToolSpec(
            name="extract_resume_sections",
            description="Scrub PII locally and segment raw resume text into typed sections and bullets.",
            input_schema=ExtractSectionsInput,
            output_schema=ExtractSectionsOutput,
            handler=_run_extract_resume_sections,
        ),
        "analyze_job_requirements": ToolSpec(
            name="analyze_job_requirements",
            description="Scrub PII from a job description and extract required technical keywords.",
            input_schema=AnalyzeJobInput,
            output_schema=AnalyzeJobOutput,
            handler=_run_analyze_job_requirements,
        ),
        "retrieve_candidate_evidence": ToolSpec(
            name="retrieve_candidate_evidence",
            description="Retrieve user-isolated supporting evidence chunks from the local RAG index.",
            input_schema=RetrieveEvidenceInput,
            output_schema=RetrieveEvidenceOutput,
            handler=_make_retrieve_evidence_fn(retriever),
        ),
        "evaluate_resume_bullets": ToolSpec(
            name="evaluate_resume_bullets",
            description="Evaluate resume bullets against the XYZ rubric using LLMReviewer with explicit metadata.",
            input_schema=EvaluateBulletsInput,
            output_schema=EvaluateBulletsOutput,
            handler=_make_evaluate_bullets_fn(active_reviewer),
        ),
        "validate_supported_claims": ToolSpec(
            name="validate_supported_claims",
            description="Validate rewrites via AntiHallucinationGuard and verify [EV_...] citations.",
            input_schema=ValidateClaimsInput,
            output_schema=ValidateClaimsOutput,
            handler=_run_validate_supported_claims,
        ),
        "calculate_skill_coverage": ToolSpec(
            name="calculate_skill_coverage",
            description="Verify claimed skills against experience/project bullets and check missing JD skills.",
            input_schema=CalculateSkillCoverageInput,
            output_schema=CalculateSkillCoverageOutput,
            handler=_run_calculate_skill_coverage,
        ),
        "generate_clarification_questions": ToolSpec(
            name="generate_clarification_questions",
            description="Generate human-confirmation questions for unsupported claims or missing metrics.",
            input_schema=GenerateClarificationsInput,
            output_schema=GenerateClarificationsOutput,
            handler=_run_generate_clarification_questions,
        ),
        "produce_final_report": ToolSpec(
            name="produce_final_report",
            description="Assemble the final structured evaluation report with citations and confirmation flags.",
            input_schema=ProduceFinalReportInput,
            output_schema=ProduceFinalReportOutput,
            handler=_run_produce_final_report,
        ),
    }


APPROVED_TOOLS: List[str] = [
    "extract_resume_sections",
    "analyze_job_requirements",
    "retrieve_candidate_evidence",
    "evaluate_resume_bullets",
    "validate_supported_claims",
    "calculate_skill_coverage",
    "generate_clarification_questions",
    "produce_final_report",
]
