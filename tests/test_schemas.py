import json
import pytest
from pydantic import ValidationError

from app.schemas.resume import ResumeSectionType, BulletItem, ParsedResume
from app.schemas.audit import SeverityLevel, BulletCritique, SubScoreItem, AuditReport


def test_resume_section_type_enum():
    assert ResumeSectionType.EXPERIENCE == "EXPERIENCE"
    assert ResumeSectionType.PROJECTS == "PROJECTS"
    assert ResumeSectionType.SKILLS == "SKILLS"
    assert "CONTACT" in [s.value for s in ResumeSectionType]


def test_bullet_item_validation():
    bullet = BulletItem(
        id="bullet_01",
        section=ResumeSectionType.EXPERIENCE,
        raw_text="Architected distributed cache using Redis, reducing query latency by 45%.",
        line_number=14,
        has_action_verb=True,
        has_metric=True,
        word_count=10
    )
    assert bullet.id == "bullet_01"
    assert bullet.has_metric is True
    assert bullet.has_action_verb is True
    assert bullet.word_count == 10

    # Test serialization and deserialization
    json_data = bullet.model_dump_json()
    reloaded = BulletItem.model_validate_json(json_data)
    assert reloaded == bullet

    # Invalid empty raw text raises ValidationError
    with pytest.raises(ValidationError):
        BulletItem(
            id="bullet_bad",
            section=ResumeSectionType.SUMMARY,
            raw_text="   ",
            word_count=0
        )


def test_parsed_resume_schema():
    parsed = ParsedResume(
        version_id="ver_2026_01",
        filename="resume_test.pdf",
        layout_warnings=["Potential two-column layout detected in Experience"],
        redacted_text="[EMAIL_REDACTED] | [PHONE_REDACTED]\n\nEXPERIENCE\n- Built API.",
        sections={
            ResumeSectionType.CONTACT: "[EMAIL_REDACTED] | [PHONE_REDACTED]",
            ResumeSectionType.EXPERIENCE: "- Built API."
        },
        bullets=[
            BulletItem(
                id="b1",
                section=ResumeSectionType.EXPERIENCE,
                raw_text="Built API.",
                word_count=2
            )
        ],
        extracted_skills=["Python", "FastAPI", "Redis"]
    )

    assert parsed.version_id == "ver_2026_01"
    assert len(parsed.bullets) == 1
    assert "Python" in parsed.extracted_skills

    # Round-trip JSON validation
    parsed_json = parsed.model_dump_json()
    assert "ver_2026_01" in parsed_json
    reloaded = ParsedResume.model_validate_json(parsed_json)
    assert reloaded.version_id == parsed.version_id
    assert reloaded.sections[ResumeSectionType.CONTACT] == "[EMAIL_REDACTED] | [PHONE_REDACTED]"


def test_bullet_critique_bracket_guardrail():
    # When brackets are present, preserves suggested rewrite
    critique = BulletCritique(
        bullet_id="b1",
        original_text="Worked on database queries.",
        severity=SeverityLevel.CRITICAL,
        issue_category="MISSING_QUANTIFICATION",
        auditor_explanation="Bullet lacks measurable impact and business outcomes.",
        suggested_rewrite_with_placeholders="Optimized database queries, reducing p99 response time by [X%] across [N endpoints].",
        clarifying_question="By what percentage did query times decrease, and how many endpoints were optimized?",
        has_unverified_placeholders=True
    )
    assert "[X%]" in critique.suggested_rewrite_with_placeholders
    assert critique.has_unverified_placeholders is True

    # If suggested rewrite omits brackets, guardrail validator automatically appends placeholder
    critique_auto = BulletCritique(
        bullet_id="b2",
        original_text="Maintained servers.",
        severity=SeverityLevel.HIGH_IMPACT,
        issue_category="VAGUE_SCOPE",
        auditor_explanation="Needs technical scale detail.",
        suggested_rewrite_with_placeholders="Maintained high-availability servers",
        clarifying_question="How many servers and what uptime SLA was achieved?"
    )
    assert "[" in critique_auto.suggested_rewrite_with_placeholders
    assert "]" in critique_auto.suggested_rewrite_with_placeholders


def test_sub_score_item_and_audit_report():
    sub1 = SubScoreItem(
        category_name="Quantification & Metrics",
        max_points=25.0,
        earned_points=20.0,
        deductions_ledger=["-5.0 pts: 2 bullets lack measurable quantitative outcome."]
    )
    sub2 = SubScoreItem(
        category_name="Action Verbs & Voice",
        max_points=25.0,
        earned_points=22.5,
        deductions_ledger=["-2.5 pts: 1 passive voice construction detected."]
    )

    # Validating earned_points cannot exceed max_points
    with pytest.raises(ValidationError):
        SubScoreItem(
            category_name="Format",
            max_points=20.0,
            earned_points=25.0,
            deductions_ledger=[]
        )

    report = AuditReport(
        overall_score=85.0,
        analysis_mode="DETERMINISTIC_HYBRID",
        sub_scores=[sub1, sub2],
        bullet_critiques=[],
        skill_match_matrix={
            "matched_skills": ["Python", "FastAPI"],
            "missing_skills": ["Kubernetes"],
            "alignment_percentage": 66.7
        }
    )

    assert report.overall_score == 85.0
    assert len(report.sub_scores) == 2
    assert report.skill_match_matrix["alignment_percentage"] == 66.7

    # JSON serialization round trip
    report_json = report.model_dump_json()
    reloaded = AuditReport.model_validate_json(report_json)
    assert reloaded.overall_score == report.overall_score
    assert len(reloaded.sub_scores) == 2
