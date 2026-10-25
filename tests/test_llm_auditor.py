import pytest
from app.services.llm_auditor import LLMAuditor
from app.schemas.audit_schemas import ResumeAuditReport

def test_offline_rubric_generation():
    auditor = LLMAuditor()
    sample_text = """
    EXPERIENCE
    Software Engineer at TechCorp
    - Worked on backend APIs and fixed system bugs.
    - Helped with database maintenance and customer onboarding.
    """
    report = auditor.audit_resume(scrubbed_resume_text=sample_text)
    assert isinstance(report, ResumeAuditReport)
    assert report.llm_rubric_score > 0
    assert len(report.bullet_critiques) > 0
    
    # Strict Guardrail: check that every single rewrite uses bracketed placeholders!
    for critique in report.bullet_critiques:
        assert "[" in critique.suggested_rewrite and "]" in critique.suggested_rewrite, (
            f"Rewrite violated guardrail: {critique.suggested_rewrite}"
        )
        assert len(critique.clarifying_question.strip()) > 0
