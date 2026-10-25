import pytest
from app.export.docx_exporter import ResumeExporter
from app.schemas.audit import AuditReport, SubScoreItem, BulletCritique, SeverityLevel
from app.schemas.resume import ParsedResume, ResumeSectionType, BulletItem


def test_docx_export_generation():
    sub = SubScoreItem(
        category_name="Impact & Quantification",
        max_points=25.0,
        earned_points=22.0,
        deductions_ledger=["-3.0 pts: Minor metric gaps."]
    )
    critique = BulletCritique(
        bullet_id="b1",
        original_text="Worked on APIs.",
        severity=SeverityLevel.CRITICAL,
        issue_category="MISSING_QUANTIFICATION",
        auditor_explanation="Lacks metrics.",
        suggested_rewrite_with_placeholders="Engineered APIs [reducing latency by X%].",
        clarifying_question="What was latency reduction?"
    )
    report = AuditReport(
        overall_score=88.0,
        analysis_mode="DETERMINISTIC_HYBRID",
        sub_scores=[sub],
        bullet_critiques=[critique],
        skill_match_matrix={}
    )
    parsed = ParsedResume(
        version_id="v_export_test",
        redacted_text="",
        sections={},
        bullets=[],
        extracted_skills=[]
    )

    docx_bytes = ResumeExporter.export_audit_report_docx(report, parsed)
    assert isinstance(docx_bytes, bytes)
    assert len(docx_bytes) > 1000
    assert docx_bytes[:2] == b"PK"  # Valid ZIP / DOCX magic bytes
