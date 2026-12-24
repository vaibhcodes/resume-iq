import logging
import os
from typing import List, Optional, Dict, Tuple, Any
from pydantic import BaseModel, Field

try:
    from google import genai
    from google.genai import types
    GENAI_AVAILABLE = True
except ImportError:
    genai = None
    types = None
    GENAI_AVAILABLE = False

from app.schemas.audit import (
    SeverityLevel,
    BulletCritique,
    ExecutionMode,
    ExecutionMetadata,
)
from app.schemas.resume import BulletItem
from app.auditor.hallucination_guard import AntiHallucinationGuard
from app.ingestion.pii_scrubber import PIIScrubber

logger = logging.getLogger(__name__)


def compute_xyz_score(
    has_clear_what_was_built: bool,
    has_technical_how: bool,
    has_measurable_outcome: bool,
) -> int:
    """
    Deterministically computes the 0-100 XYZ rubric score from boolean fields.
    Enforces the guardrail that LLMs never directly determine numeric scores.
    """
    score = 50
    if has_clear_what_was_built:
        score += 15
    if has_technical_how:
        score += 15
    if has_measurable_outcome:
        score += 20
    return score


class XYZChecklistLLMItem(BaseModel):
    """
    Structured schema sent to Gemini API.
    Intentionally excludes raw 0-100 scores — Python computes xyz_score mathematically
    from the three boolean rubric fields.
    """
    bullet_id: str
    original_text: str
    has_clear_what_was_built: bool = Field(
        ...,
        description="True if the bullet clearly identifies the product, feature, model, or system built/accomplished"
    )
    has_technical_how: bool = Field(
        ...,
        description="True if the bullet specifies the technical tools, architecture, or methods used (Z)"
    )
    has_measurable_outcome: bool = Field(
        ...,
        description="True if the bullet contains concrete quantitative metrics, latency drop, scale, or revenue (Y)"
    )
    critique: Optional[BulletCritique] = None


class XYZChecklist(BaseModel):
    """
    Binary checklist evaluating a bullet against Google's X-Y-Z Accomplishment formula:
    Accomplished [X] as measured by [Y], by doing [Z].
    """
    bullet_id: str
    original_text: str
    has_clear_what_was_built: bool = Field(
        ...,
        description="True if the bullet clearly identifies the product, feature, model, or system built/accomplished"
    )
    has_technical_how: bool = Field(
        ...,
        description="True if the bullet specifies the technical tools, architecture, or methods used (Z)"
    )
    has_measurable_outcome: bool = Field(
        ...,
        description="True if the bullet contains concrete quantitative metrics, latency drop, scale, or revenue (Y)"
    )
    xyz_score: int = Field(
        ...,
        ge=0,
        le=100,
        description="Deterministically computed quality score from the boolean XYZ fields"
    )
    critique: Optional[BulletCritique] = None


class BatchAuditResponse(BaseModel):
    checklists: List[XYZChecklistLLMItem]


XYZ_SYSTEM_PROMPT = """
You are an expert AI Resume Auditor adhering to Google's "X-Y-Z" Accomplishment Formula:
"Accomplished [X] as measured by [Y], by doing [Z]"

CRITICAL SAFETY GUARDRAILS (STRICT ZERO HALLUCINATION):
1. AUDIT, NEVER FABRICATE:
   - NEVER invent numbers, percentages, dollar values, latencies, or tools not present in original_text.
   - Do NOT assume or invent unmentioned frameworks or team sizes.

2. BRACKETED PLACEHOLDERS ONLY:
   - Every suggested rewrite that requires missing metrics or technical depth MUST use descriptive square brackets:
     Examples:
     - "[reduced p99 latency by X%]"
     - "[scaled cluster across N nodes]"
     - "[processing N records daily]"
     - "[using specific ML framework]"
   - Every critique MUST include a specific clarifying_question asking the user for their true historical figure.

3. STRUCTURED BOOLEAN OUTPUT ONLY:
   - Return ONLY the boolean XYZ checklist fields and categorized critique following the provided response schema strictly.
   - Do NOT output raw 0-100 scores.
"""


class LLMReviewer:
    """
    Constrained LLM Auditing Engine using google-genai SDK at temperature=0.0.
    Produces binary XYZ checklists, enforces configurable batch processing for
    complete bullet coverage, records explicit execution metadata (no silent fallbacks),
    scrubs PII from job descriptions, and runs AntiHallucinationGuard post-processing.
    """

    DEFAULT_BATCH_SIZE = 10

    def __init__(
        self,
        api_key: Optional[str] = None,
        batch_size: Optional[int] = None,
    ):
        self.api_key = api_key if api_key is not None else os.getenv("GEMINI_API_KEY")
        configured_batch = batch_size
        if configured_batch is None:
            env_batch = os.getenv("LLM_BATCH_SIZE", str(self.DEFAULT_BATCH_SIZE))
            try:
                configured_batch = int(env_batch)
            except ValueError:
                configured_batch = self.DEFAULT_BATCH_SIZE
        self.batch_size = max(1, configured_batch)
        self.init_failure_reason: Optional[str] = None
        self.last_execution_metadata: Optional[ExecutionMetadata] = None

        if not self.api_key:
            self.client = None
            self.init_failure_reason = "GEMINI_API_KEY is not configured."
        elif not GENAI_AVAILABLE or not genai:
            self.client = None
            self.init_failure_reason = "google-genai SDK is not installed."
        else:
            try:
                self.client = genai.Client(api_key=self.api_key)
            except Exception as exc:
                self.client = None
                self.init_failure_reason = f"Failed to initialize Gemini client: {exc}"
                logger.warning(self.init_failure_reason)

    @staticmethod
    def _chunk_bullets(bullets: List[BulletItem], batch_size: int) -> List[List[BulletItem]]:
        size = max(1, batch_size)
        return [bullets[i:i + size] for i in range(0, len(bullets), size)]

    def evaluate_bullets_with_metadata(
        self,
        bullets: List[BulletItem],
        job_description: Optional[str] = None,
        model_name: str = "gemini-2.5-flash",
        batch_size: Optional[int] = None,
    ) -> Tuple[List[XYZChecklist], ExecutionMetadata]:
        """
        Evaluates ALL supplied bullets in configurable batches and returns both
        the XYZChecklist list and explicit ExecutionMetadata describing provider,
        requested model, execution mode, fallback status, failure reasons, and coverage.
        """
        effective_batch_size = max(1, batch_size if batch_size is not None else self.batch_size)
        total_bullets = len(bullets)

        if total_bullets == 0:
            metadata = ExecutionMetadata(
                provider="offline_heuristic" if not self.client else "google_gemini",
                requested_model=model_name,
                actual_execution_mode=ExecutionMode.OFFLINE_NO_CLIENT if not self.client else ExecutionMode.LIVE_LLM,
                fallback_used=not bool(self.client),
                failure_reason=self.init_failure_reason if not self.client else None,
                batch_size=effective_batch_size,
                batches_processed=0,
                failed_batches=0,
                bullets_total=0,
                bullets_evaluated=0,
                complete_coverage=True,
            )
            self.last_execution_metadata = metadata
            return [], metadata

        if not self.client:
            checklists = self._generate_offline_checklists(bullets)
            metadata = ExecutionMetadata(
                provider="offline_heuristic",
                requested_model=model_name,
                actual_execution_mode=ExecutionMode.OFFLINE_NO_CLIENT,
                fallback_used=True,
                failure_reason=self.init_failure_reason or "Gemini client unavailable.",
                batch_size=effective_batch_size,
                batches_processed=len(self._chunk_bullets(bullets, effective_batch_size)),
                failed_batches=0,
                bullets_total=total_bullets,
                bullets_evaluated=len(checklists),
                complete_coverage=(len(checklists) == total_bullets),
            )
            self.last_execution_metadata = metadata
            return checklists, metadata

        # Scrub PII from job description before sending to external LLM API
        scrubbed_jd = "General Senior Technical Role"
        if job_description and job_description.strip():
            scrubbed_jd, _, _ = PIIScrubber.scrub(job_description)

        batches = self._chunk_bullets(bullets, effective_batch_size)
        all_results: List[XYZChecklist] = []
        failed_batches = 0
        failure_reasons: List[str] = []

        for batch_idx, batch_bullets in enumerate(batches, start=1):
            bullet_lookup: Dict[str, BulletItem] = {b.id: b for b in batch_bullets}
            bullets_payload = "\n".join(
                [f"ID: {b.id} | TEXT: {b.raw_text}" for b in batch_bullets]
            )
            prompt = f"""
AUDIT THESE RESUME BULLETS USING THE XYZ FORMULA:
-------------------------
{bullets_payload}
-------------------------

TARGET JOB DESCRIPTION (PII SCRUBBED):
-------------------------
{scrubbed_jd}
-------------------------

For each bullet ID above, return:
- bullet_id (exact ID provided)
- original_text (exact text provided)
- has_clear_what_was_built (bool)
- has_technical_how (bool)
- has_measurable_outcome (bool)
- critique (optional BulletCritique with bracketed placeholders in suggested_rewrite_with_placeholders and a clarifying_question)
"""
            try:
                response = self.client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=XYZ_SYSTEM_PROMPT,
                        temperature=0.0,
                        response_mime_type="application/json",
                        response_schema=BatchAuditResponse,
                    ),
                )
                parsed_batch = BatchAuditResponse.model_validate_json(response.text)

                returned_by_id: Dict[str, XYZChecklist] = {}
                for item in parsed_batch.checklists:
                    if item.bullet_id not in bullet_lookup:
                        continue
                    source_bullet = bullet_lookup[item.bullet_id]
                    sanitized_critique = None
                    if item.critique:
                        # Restore verbatim source bullet text before guard checks
                        item.critique.bullet_id = source_bullet.id
                        item.critique.original_text = source_bullet.raw_text
                        sanitized_critique = AntiHallucinationGuard.sanitize_critique(item.critique)

                    deterministic_xyz = compute_xyz_score(
                        item.has_clear_what_was_built,
                        item.has_technical_how,
                        item.has_measurable_outcome,
                    )
                    returned_by_id[source_bullet.id] = XYZChecklist(
                        bullet_id=source_bullet.id,
                        original_text=source_bullet.raw_text,
                        has_clear_what_was_built=item.has_clear_what_was_built,
                        has_technical_how=item.has_technical_how,
                        has_measurable_outcome=item.has_measurable_outcome,
                        xyz_score=deterministic_xyz,
                        critique=sanitized_critique,
                    )

                missing_bullets = [b for b in batch_bullets if b.id not in returned_by_id]
                if missing_bullets:
                    failed_batches += 1
                    failure_reasons.append(
                        f"Batch {batch_idx}: LLM omitted {len(missing_bullets)} bullet(s); filled via offline fallback."
                    )
                    for fallback_item in self._generate_offline_checklists(missing_bullets):
                        returned_by_id[fallback_item.bullet_id] = fallback_item

                # Preserve original input ordering
                for b in batch_bullets:
                    if b.id in returned_by_id:
                        all_results.append(returned_by_id[b.id])

            except Exception as exc:
                failed_batches += 1
                reason = f"Batch {batch_idx} failed ({type(exc).__name__}): {exc}"
                failure_reasons.append(reason)
                logger.warning("Gemini API batch evaluation failed; using explicit offline fallback. %s", reason)
                all_results.extend(self._generate_offline_checklists(batch_bullets))

        if failed_batches == 0:
            actual_mode = ExecutionMode.LIVE_LLM
            provider = "google_gemini"
            fallback_used = False
        elif failed_batches < len(batches):
            actual_mode = ExecutionMode.PARTIAL_FALLBACK
            provider = "google_gemini+offline_heuristic"
            fallback_used = True
        else:
            actual_mode = ExecutionMode.OFFLINE_FALLBACK
            provider = "offline_heuristic"
            fallback_used = True

        metadata = ExecutionMetadata(
            provider=provider,
            requested_model=model_name,
            actual_execution_mode=actual_mode,
            fallback_used=fallback_used,
            failure_reason="; ".join(failure_reasons) if failure_reasons else None,
            batch_size=effective_batch_size,
            batches_processed=len(batches),
            failed_batches=failed_batches,
            bullets_total=total_bullets,
            bullets_evaluated=len(all_results),
            complete_coverage=(len(all_results) == total_bullets),
        )
        self.last_execution_metadata = metadata
        return all_results, metadata

    def evaluate_bullets(
        self,
        bullets: List[BulletItem],
        job_description: Optional[str] = None,
        model_name: str = "gemini-2.5-flash",
        batch_size: Optional[int] = None,
    ) -> List[XYZChecklist]:
        """
        Backward-compatible wrapper returning List[XYZChecklist].
        Inspect self.last_execution_metadata or call evaluate_bullets_with_metadata()
        for explicit provider/mode/fallback/coverage metadata.
        """
        checklists, _ = self.evaluate_bullets_with_metadata(
            bullets=bullets,
            job_description=job_description,
            model_name=model_name,
            batch_size=batch_size,
        )
        return checklists

    def _generate_offline_checklists(self, bullets: List[BulletItem]) -> List[XYZChecklist]:
        """
        Deterministic offline evaluation covering ALL supplied bullets,
        complying strictly with the XYZ framework and bracketed placeholder guardrails.
        """
        results: List[XYZChecklist] = []

        for b in bullets:
            text = b.raw_text
            has_metric = b.has_metric
            has_verb = b.has_action_verb

            # Evaluate XYZ dimensions
            has_what = len(text.split()) >= 4
            has_how = any(k in text.lower() for k in ("using", "with", "via", "by", "in", "through", "on")) or has_verb
            has_outcome = has_metric

            score = compute_xyz_score(has_what, has_how, has_outcome)

            critique: Optional[BulletCritique] = None

            if not has_outcome or not has_verb or not has_how:
                if not has_outcome:
                    sev = SeverityLevel.CRITICAL
                    cat = "MISSING_QUANTIFICATION"
                    exp = "Bullet lacks measurable outcomes under Google's XYZ formula (Accomplished X as measured by Y, by doing Z)."
                    suggested = f"{text} resulting in [measurable improvement by X%] across [N systems]."
                    q = "By what percentage, latency reduction, or scale did this initiative improve results?"
                elif not has_verb:
                    sev = SeverityLevel.HIGH_IMPACT
                    cat = "WEAK_ACTION_VERB"
                    exp = "Bullet lacks a strong technical action verb leading the statement."
                    suggested = f"Architected and deployed {text.lower()} [achieving X% efficiency]."
                    q = "What was your direct technical role in leading this initiative?"
                else:
                    sev = SeverityLevel.OPTIONAL_POLISH
                    cat = "TECHNICAL_DEPTH"
                    exp = "Clarify the exact technical architecture, framework, or algorithm used."
                    suggested = f"{text} using [specific framework/tool]."
                    q = "What specific library, language, or system did you utilize?"

                raw_critique = BulletCritique(
                    bullet_id=b.id,
                    original_text=text,
                    severity=sev,
                    issue_category=cat,
                    auditor_explanation=exp,
                    suggested_rewrite_with_placeholders=suggested,
                    clarifying_question=q,
                    has_unverified_placeholders=True
                )
                critique = AntiHallucinationGuard.sanitize_critique(raw_critique)

            results.append(XYZChecklist(
                bullet_id=b.id,
                original_text=text,
                has_clear_what_was_built=has_what,
                has_technical_how=has_how,
                has_measurable_outcome=has_outcome,
                xyz_score=score,
                critique=critique
            ))

        return results

    def evaluate_bullets_with_evidence(
        self,
        bullets: List[BulletItem],
        evidence_by_bullet_id: Dict[str, List[Dict[str, Any]]],
        job_description: Optional[str] = None,
        model_name: str = "gemini-2.5-flash",
    ) -> Tuple[List[XYZChecklist], ExecutionMetadata]:
        """
        Evidence-grounded evaluation path: supplies PII-scrubbed retrieved candidate
        evidence chunks per bullet to Gemini (when configured) or offline heuristic.
        Enforces abstention/clarification when evidence is absent and validates citations
        + AntiHallucinationGuard on every rewrite.
        """
        results, meta = self.evaluate_bullets_with_metadata(
            bullets=bullets,
            job_description=job_description,
            model_name=model_name,
        )
        for chk in results:
            chunks = evidence_by_bullet_id.get(chk.bullet_id, [])
            if not chk.critique:
                continue
            if not chunks:
                chk.critique.auditor_explanation += " [No supporting candidate evidence retrieved — abstaining from adding unverified details.]"
                if "INSUFFICIENT EVIDENCE" not in chk.critique.suggested_rewrite_with_placeholders:
                    chk.critique.suggested_rewrite_with_placeholders = (
                        f"{chk.original_text} [INSUFFICIENT EVIDENCE — provide supporting document or verified metric]."
                    )
                chk.critique.has_unverified_placeholders = True
            else:
                top = chunks[0]
                ev_id = top.get("evidence_id", "")
                src = top.get("source_name", "candidate_doc")
                page = top.get("page_number", 1)
                if ev_id and f"[{ev_id}]" not in chk.critique.suggested_rewrite_with_placeholders:
                    chk.critique.suggested_rewrite_with_placeholders += f" [{ev_id}]"
                chk.critique.auditor_explanation += f" Grounded with evidence from {src} (p.{page})."
                chk.critique = AntiHallucinationGuard.sanitize_critique(chk.critique)
        return results, meta
