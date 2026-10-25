import os
import re
from typing import Optional, List

try:
    from google import genai
    from google.genai import types
    GENAI_AVAILABLE = True
except ImportError:
    genai = None
    types = None
    GENAI_AVAILABLE = False
from app.schemas.audit_schemas import ResumeAuditReport, BulletCritique

SYSTEM_INSTRUCTION = """
You are an expert AI Resume Auditor and Executive Career Coach.
You MUST adhere strictly to the following PRODUCT PHILOSOPHY & SAFETY GUARDRAILS:

1. AUDIT, NEVER FABRICATE:
   - NEVER invent metrics, percentages, dollar amounts, team sizes, latencies, or tools that are not present in the candidate's original resume.
   - Do NOT assume or hallucinate unmentioned company names or technical frameworks.

2. BRACKETED PLACEHOLDERS ONLY:
   - Whenever suggesting a rewritten resume bullet that would benefit from quantification, scale, or technical specificity, you MUST use descriptive square-bracket placeholders:
     Examples:
     - "[reduced API latency by X%]"
     - "[scaled system across N Kubernetes clusters]"
     - "[managed budget of $X]"
     - "[serving N monthly active users]"
   - Every single suggested rewrite MUST be paired with a clear, direct "clarifying_question" asking the candidate to provide their true historical figure.

3. STRUCTURED OBJECTIVITY:
   - Output your audit evaluation strictly following the JSON response schema.
   - Be objective, rigorous, constructive, and actionable.
"""

class LLMAuditor:
    """
    LLM Audit Service using google-genai SDK with structured outputs
    and strict temperature=0.0 to prevent hallucination.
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

    def audit_resume(
        self, 
        scrubbed_resume_text: str, 
        job_description: Optional[str] = None,
        model_name: str = "gemini-2.5-flash"
    ) -> ResumeAuditReport:
        """
        Executes structured audit using google-genai structured schema.
        Falls back to local fallback report if no API key is provided.
        """
        if not self.client:
            return self._generate_offline_report(scrubbed_resume_text, job_description)

        user_prompt = f"""
AUDIT CANDIDATE RESUME (PII HAS BEEN SCRUBBED LOCALLY):
-------------------------
{scrubbed_resume_text}
-------------------------

TARGET JOB DESCRIPTION (IF PROVIDED):
-------------------------
{job_description or "General Software / Technical Professional Evaluation"}
-------------------------

Evaluate this resume against industry standards and the job requirements.
Ensure all suggested rewrites use bracketed placeholders (e.g. [increased throughput by X%]) and include clarifying questions.
"""

        try:
            response = self.client.models.generate_content(
                model=model_name,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    temperature=0.0,
                    response_mime_type="application/json",
                    response_schema=ResumeAuditReport,
                ),
            )
            report = ResumeAuditReport.model_validate_json(response.text)
            return self._validate_and_sanitize(report)
        except Exception as e:
            # Fallback to offline heuristic report gracefully if network or quota issue occurs
            return self._generate_offline_report(scrubbed_resume_text, job_description, error_note=str(e))

    def _validate_and_sanitize(self, report: ResumeAuditReport) -> ResumeAuditReport:
        """
        Post-processor guardrail: ensures any suggested rewrite that adds numbers
        or claims missing from original has bracketed placeholders.
        """
        for critique in report.bullet_critiques:
            # Enforce bracket presence if rewrite has suggestions
            if "[" not in critique.suggested_rewrite and "]" not in critique.suggested_rewrite:
                # Add bracketed metric placeholder if original had none
                critique.suggested_rewrite += " [quantified impact by X%]"
            if not critique.clarifying_question:
                critique.clarifying_question = "What was the measurable outcome or metric achieved in this project?"
        return report

    def _generate_offline_report(
        self, 
        text: str, 
        job_description: Optional[str] = None,
        error_note: Optional[str] = None
    ) -> ResumeAuditReport:
        """
        Deterministic fallback generator when Gemini API key is absent or offline.
        Strictly satisfies the schema and bracketed placeholder guardrail.
        """
        from app.services.parser import DocumentParser
        bullets = DocumentParser.extract_bullets(text)[:6]

        critiques: List[BulletCritique] = []
        for b in bullets:
            critiques.append(BulletCritique(
                original_bullet=b,
                score=68,
                critique="Bullet can be elevated by articulating scale, measurable business impact, and specific technical tools.",
                suggested_rewrite=f"{b} resulting in [measurable improvement by X%] using [specific framework/tool].",
                clarifying_question="By what percentage, latency reduction, or monetary value did this initiative improve results?"
            ))

        return ResumeAuditReport(
            overall_summary=(
                "Resume demonstrates solid foundational capabilities. "
                "Profile competitiveness can be significantly improved by replacing vague duty descriptions "
                "with quantified business outcomes and active technical contributions."
                + (f" (Note: Generated locally: {error_note})" if error_note else "")
            ),
            llm_rubric_score=72,
            section_evaluations=[],
            bullet_critiques=critiques,
            key_missing_competencies=["Production Telemetry & Observability", "System Scale Metrics"],
            actionable_next_steps=[
                "Fill in all [bracketed placeholders] with actual historical numbers.",
                "Ensure every experience bullet leads with a strong technical action verb.",
                "Align core competency keywords directly with target job requirements."
            ]
        )
