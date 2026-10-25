import os
import re
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

try:
    from google import genai
    from google.genai import types
    GENAI_AVAILABLE = True
except ImportError:
    genai = None
    types = None
    GENAI_AVAILABLE = False

from app.schemas.audit import SeverityLevel, BulletCritique
from app.schemas.resume import BulletItem, ResumeSectionType
from app.auditor.hallucination_guard import AntiHallucinationGuard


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
        description="Quality score according to the XYZ benchmark"
    )
    critique: Optional[BulletCritique] = None


class BatchAuditResponse(BaseModel):
    checklists: List[XYZChecklist]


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

3. STRUCTURED OUTPUT:
   - Return evaluations following the provided response schema strictly.
"""


class LLMReviewer:
    """
    Constrained LLM Auditing Engine using google-genai SDK at temperature=0.0.
    Produces binary XYZ checklists and enforces anti-hallucination post-processing.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if self.api_key and GENAI_AVAILABLE and genai:
            try:
                self.client = genai.Client(api_key=self.api_key)
            except Exception:
                self.client = None
        else:
            self.client = None

    def evaluate_bullets(
        self,
        bullets: List[BulletItem],
        job_description: Optional[str] = None,
        model_name: str = "gemini-2.5-flash"
    ) -> List[XYZChecklist]:
        """
        Evaluates bullets against the XYZ formula and runs every critique through
        the deterministic AntiHallucinationGuard post-processor.
        """
        if not self.client:
            return self._generate_offline_checklists(bullets)

        bullets_payload = "\n".join([f"ID: {b.id} | TEXT: {b.raw_text}" for b in bullets[:10]])
        prompt = f"""
AUDIT THESE RESUME BULLETS USING THE XYZ FORMULA:
-------------------------
{bullets_payload}
-------------------------

TARGET JOB DESCRIPTION:
-------------------------
{job_description or "General Senior Technical Role"}
-------------------------

For each bullet, evaluate:
- has_clear_what_was_built (bool)
- has_technical_how (bool)
- has_measurable_outcome (bool)
- xyz_score (0-100)
- critique (BulletCritique with bracketed placeholders in suggested_rewrite_with_placeholders and a clarifying_question)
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
            batch = BatchAuditResponse.model_validate_json(response.text)
            
            # Run deterministic anti-hallucination post-processor on every critique
            for item in batch.checklists:
                if item.critique:
                    item.critique = AntiHallucinationGuard.sanitize_critique(item.critique)
            return batch.checklists

        except Exception:
            return self._generate_offline_checklists(bullets)

    def _generate_offline_checklists(self, bullets: List[BulletItem]) -> List[XYZChecklist]:
        """
        Deterministic offline evaluation complying strictly with the XYZ framework
        and bracketed placeholder guardrails.
        """
        results: List[XYZChecklist] = []

        for b in bullets[:10]:
            text = b.raw_text
            has_metric = b.has_metric
            has_verb = b.has_action_verb

            # Evaluate XYZ dimensions
            has_what = len(text.split()) >= 4
            has_how = any(k in text.lower() for k in ("using", "with", "via", "by", "in", "through", "on")) or has_verb
            has_outcome = has_metric

            score = 50
            if has_what:
                score += 15
            if has_how:
                score += 15
            if has_outcome:
                score += 20

            critique: Optional[BulletCritique] = None

            if not has_outcome or not has_verb or not has_how:
                if not has_outcome:
                    sev = SeverityLevel.CRITICAL
                    cat = "MISSING_QUANTIFICATION"
                    exp = "Bullet lacks measurable outcomes under Google's XYZ formula (Accomplished X as measured by Y, by doing Z)."
                    suggested = f"{text} resulting in [measurable improvement by X%] across [N systems]."
                    q = "By what percentage, latency reduction, or scale did this project improve results?"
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
