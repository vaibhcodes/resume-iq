"""
Evidence-grounded recommendation builder with explicit abstention/clarification
when candidate-provided supporting evidence is insufficient.
"""
import re
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.auditor.hallucination_guard import AntiHallucinationGuard
from app.rag.citations import Citation, build_citations, format_citation_tag, validate_citations
from app.rag.retrieval import EvidenceRetriever, RetrievalMode, RetrievedEvidence
from app.schemas.audit import BulletCritique, SeverityLevel


class EvidenceGroundedRecommendation(BaseModel):
    query: str
    retrieval_mode: RetrievalMode
    abstained: bool = False
    abstention_reason: Optional[str] = None
    top_evidence_score: float = 0.0
    retrieved_evidence: List[RetrievedEvidence] = Field(default_factory=list)
    citations: List[Citation] = Field(default_factory=list)
    grounded_recommendation: str
    clarifying_question: str
    citation_validation: Dict[str, Any] = Field(default_factory=dict)
    prompt_context: str = ""


def _build_evidence_context(retrieved: List[RetrievedEvidence]) -> str:
    if not retrieved:
        return "NO SUPPORTING EVIDENCE RETRIEVED."
    lines = []
    for r in retrieved:
        c = r.chunk
        lines.append(
            f"[{c.evidence_id}] (source={c.source_name}, page={c.page_number}, "
            f"section={c.section}, score={r.score:.3f}): {c.text}"
        )
    return "\n".join(lines)


class EvidenceGroundingEngine:
    """
    Retrieves candidate evidence chunks, enforces abstention when evidence score
    is below threshold, builds PII-scrubbed grounded prompts, and validates
    citations + anti-hallucination safety.
    """

    def __init__(
        self,
        retriever: EvidenceRetriever,
        min_evidence_score: float = 0.25,
    ):
        self.retriever = retriever
        self.min_evidence_score = min_evidence_score

    def ground_recommendation(
        self,
        user_id: str,
        bullet_text: str,
        bullet_id: str = "rag_bullet",
        top_k: int = 3,
        mode: RetrievalMode = RetrievalMode.HYBRID,
        llm_suggested_rewrite: Optional[str] = None,
    ) -> EvidenceGroundedRecommendation:
        retrieved = self.retriever.retrieve(user_id=user_id, query=bullet_text, top_k=top_k, mode=mode)
        top_score = retrieved[0].score if retrieved else 0.0
        context_block = _build_evidence_context(retrieved)

        # Abstain when no evidence or score below confidence threshold
        if not retrieved or top_score < self.min_evidence_score:
            reason = (
                "No candidate-provided evidence documents indexed for this user."
                if not retrieved
                else f"Top evidence score ({top_score:.3f}) is below threshold ({self.min_evidence_score:.3f})."
            )
            abstention_rw = f"{bullet_text.strip()} [INSUFFICIENT EVIDENCE — provide metric or supporting document]."
            question = (
                "I do not have sufficient supporting evidence in your uploaded documents for this bullet. "
                "Can you provide a project report, certificate, or verified metric before quantifying it?"
            )
            return EvidenceGroundedRecommendation(
                query=bullet_text,
                retrieval_mode=mode,
                abstained=True,
                abstention_reason=reason,
                top_evidence_score=top_score,
                retrieved_evidence=retrieved,
                citations=[],
                grounded_recommendation=abstention_rw,
                clarifying_question=question,
                citation_validation={"cited_ids": [], "valid_ids": [], "invalid_ids": [], "citation_correctness": 1.0, "all_valid": True},
                prompt_context=context_block,
            )

        best_evidence = retrieved[0]
        cite_tag = format_citation_tag(best_evidence)

        if llm_suggested_rewrite and llm_suggested_rewrite.strip():
            candidate_rewrite = llm_suggested_rewrite.strip()
            if cite_tag not in candidate_rewrite:
                candidate_rewrite = f"{candidate_rewrite} {cite_tag}"
        else:
            # Grounded deterministic draft citing only verified top evidence snippet
            candidate_rewrite = (
                f"{bullet_text.strip()} — supported by evidence: "
                f"\"{best_evidence.chunk.text[:140].strip()}\" {cite_tag} "
                f"[confirm exact wording before adding to resume]."
            )

        # Combine original bullet + retrieved evidence text as the grounded source for AntiHallucinationGuard
        grounded_source = bullet_text + " " + " ".join(r.chunk.text for r in retrieved)
        critique = BulletCritique(
            bullet_id=bullet_id,
            original_text=grounded_source,
            severity=SeverityLevel.HIGH_IMPACT,
            issue_category="EVIDENCE_GROUNDED_POLISH",
            auditor_explanation=f"Recommendation grounded in {len(retrieved)} retrieved candidate evidence chunk(s).",
            suggested_rewrite_with_placeholders=candidate_rewrite,
            clarifying_question=(
                f"Does the cited evidence from '{best_evidence.chunk.source_name}' "
                f"(p.{best_evidence.chunk.page_number}) accurately reflect your personal contribution?"
            ),
        )
        sanitized = AntiHallucinationGuard.sanitize_critique(critique)
        final_text = sanitized.suggested_rewrite_with_placeholders
        cit_val = validate_citations(final_text, retrieved)

        return EvidenceGroundedRecommendation(
            query=bullet_text,
            retrieval_mode=mode,
            abstained=False,
            abstention_reason=None,
            top_evidence_score=top_score,
            retrieved_evidence=retrieved,
            citations=build_citations(retrieved),
            grounded_recommendation=final_text,
            clarifying_question=sanitized.clarifying_question,
            citation_validation=cit_val,
            prompt_context=context_block,
        )
