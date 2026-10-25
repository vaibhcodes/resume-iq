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

from app.schemas.audit import SeverityLevel, BulletCritique, AuditReport, SubScoreItem
from app.schemas.resume import ParsedResume, BulletItem, ResumeSectionType
from app.scoring.rubric_calculator import TransparentScoreResult


XYZ_SYSTEM_INSTRUCTION = """
You are an elite Executive Resume Auditor trained in Google's "X-Y-Z" Accomplishment Formula:
"Accomplished [X] as measured by [Y], by doing [Z]"

STRICT SAFETY GUARDRAILS (ZERO HALLUCINATION):
1. AUDIT, NEVER FABRICATE:
   - NEVER invent metrics, percentages, dollar amounts, team sizes, latencies, or tools not present in the candidate's original resume.
   - Do NOT invent unmentioned company names or technical frameworks.

2. BRACKETED PLACEHOLDERS ONLY:
   - Whenever suggesting a rewritten resume bullet that needs quantification, scale, or technical specificity, you MUST use descriptive square-bracket placeholders:
     Examples:
     - "[reduced API latency by X%]"
     - "[scaled system across N Kubernetes clusters]"
     - "[managed budget of $X]"
     - "[serving N monthly active users]"
   - Every suggested rewrite MUST be accompanied by an explicit candidate "clarifying_question" asking for the real number.

3. OBJECTIVE CRITIQUE:
   - Identify weak verbs, passive constructions, missing metrics, and vague scopes.
"""


class LLMRubricAuditor:
    """
    Constrained LLM Prompting & Anti-Hallucination Validator.
    Uses google-genai structured schema outputs with temperature=0.0
    and enforces post-generation bracketed placeholder verification.
    """

    def __init__(self, api_key: Optional[str] = None):
        import os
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
    ) -> List[BulletCritique]:
        """
        Evaluates bullets using constrained XYZ rubric and validates output.
        """
        if not self.client:
            return self._generate_offline_critiques(bullets)

        bullets_payload = "\n".join([f"ID: {b.id} | TEXT: {b.raw_text}" for b in bullets[:10]])
        prompt = f"""
AUDIT CANDIDATE BULLETS USING GOOGLE'S X-Y-Z FORMULA:
-------------------------
{bullets_payload}
-------------------------

TARGET JOB DESCRIPTION:
-------------------------
{job_description or "General Senior Technical Role"}
-------------------------

For each bullet, provide:
- issue_category
- severity (CRITICAL, HIGH_IMPACT, OPTIONAL_POLISH)
- auditor_explanation
- suggested_rewrite_with_placeholders (enforcing [bracketed placeholders])
- clarifying_question
"""
        class BulletCritiqueBatch(BaseModel):
            critiques: List[BulletCritique]

        try:
            response = self.client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=XYZ_SYSTEM_INSTRUCTION,
                    temperature=0.0,
                    response_mime_type="application/json",
                    response_schema=BulletCritiqueBatch,
                ),
            )
            batch = BulletCritiqueBatch.model_validate_json(response.text)
            return [self.validate_critique(c) for c in batch.critiques]
        except Exception:
            return self._generate_offline_critiques(bullets)

    @classmethod
    def validate_critique(cls, critique: BulletCritique) -> BulletCritique:
        """
        Anti-Hallucination Post-Processor:
        Ensures any rewrite suggestion contains bracketed placeholders and clarifying questions.
        """
        rewrite = critique.suggested_rewrite_with_placeholders.strip()
        if "[" not in rewrite or "]" not in rewrite:
            critique.suggested_rewrite_with_placeholders = f"{rewrite} [measurable impact by X%]"
            critique.has_unverified_placeholders = True
        
        if not critique.clarifying_question.strip():
            critique.clarifying_question = "What was the measurable metric, percentage, or volume achieved?"

        return critique

    @classmethod
    def _generate_offline_critiques(cls, bullets: List[BulletItem]) -> List[BulletCritique]:
        """
        Deterministic fallback generator strictly obeying the XYZ rubric and bracket guardrails.
        """
        critiques: List[BulletCritique] = []
        for b in bullets[:8]:
            text = b.raw_text
            has_metric = b.has_metric
            has_verb = b.has_action_verb

            if not has_metric:
                severity = SeverityLevel.CRITICAL
                category = "MISSING_QUANTIFICATION"
                explanation = "Bullet lacks concrete measurable outcomes or business impact under the XYZ formula."
                suggested = f"{text} resulting in [measurable improvement by X%] across [N systems]."
                question = "By what percentage, latency reduction, or scale did this initiative improve performance?"
            elif not has_verb:
                severity = SeverityLevel.HIGH_IMPACT
                category = "PASSIVE_OR_WEAK_VERB"
                explanation = "Bullet does not lead with a high-impact technical action verb."
                suggested = f"Architected and deployed {text.lower()} [achieving X% scale]."
                question = "What was your direct technical leadership role in architecting this system?"
            else:
                severity = SeverityLevel.OPTIONAL_POLISH
                category = "SCOPE_ELEVATION"
                explanation = "Bullet has strong metrics; technical scope can be elevated by articulating scale."
                suggested = f"{text} [serving N concurrent users]."
                question = "What was the peak throughput or production scale reached?"

            critique = BulletCritique(
                bullet_id=b.id,
                original_text=text,
                severity=severity,
                issue_category=category,
                auditor_explanation=explanation,
                suggested_rewrite_with_placeholders=suggested,
                clarifying_question=question,
                has_unverified_placeholders=True
            )
            critiques.append(cls.validate_critique(critique))

        return critiques
