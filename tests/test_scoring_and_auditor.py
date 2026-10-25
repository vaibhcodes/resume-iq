import pytest
from app.schemas.resume import ParsedResume, BulletItem, ResumeSectionType
from app.ingestion.pii_scrubber import ContactCompleteness
from app.scoring.rubric_calculator import RubricCalculator, TransparentScoreResult
from app.auditor.rubric_auditor import LLMRubricAuditor
from app.schemas.audit import SeverityLevel, BulletCritique


def test_transparent_rubric_calculator():
    bullets = [
        BulletItem(
            id="b1",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Architected distributed caching layer with Redis, reducing query latency by 45%.",
            has_action_verb=True,
            has_metric=True,
            word_count=11
        ),
        BulletItem(
            id="b2",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Engineered CI/CD pipeline automation in GitHub Actions, slashing release cycle from 3 days to 20 minutes.",
            has_action_verb=True,
            has_metric=True,
            word_count=16
        ),
        BulletItem(
            id="b3",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Optimized PostgreSQL database queries, saving $40,000 annually in cloud infrastructure spend.",
            has_action_verb=True,
            has_metric=True,
            word_count=12
        ),
        BulletItem(
            id="b4",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Mentored 6 junior engineers on unit testing with pytest and clean code architecture.",
            has_action_verb=True,
            has_metric=True,
            word_count=13
        ),
    ]

    parsed = ParsedResume(
        version_id="v_score_test",
        redacted_text="Alex Rivera\n[EMAIL_REDACTED] | [PHONE_REDACTED]\n\nSKILLS\nPython, Redis, PostgreSQL, Docker",
        sections={
            ResumeSectionType.SKILLS: "Python, Redis, PostgreSQL, Docker"
        },
        bullets=bullets,
        extracted_skills=["Python", "Redis", "PostgreSQL", "Docker"]
    )

    contact = ContactCompleteness(
        has_email=True,
        has_phone=True,
        has_linkedin=True,
        has_github=True,
        has_location=True
    )

    result = RubricCalculator.calculate_rubric(
        parsed_resume=parsed,
        contact_info=contact,
        job_description="Senior Python Backend Engineer with PostgreSQL, Redis, and cloud optimization experience."
    )

    assert isinstance(result, TransparentScoreResult)
    assert result.total_deterministic_score >= 80.0
    assert len(result.sub_scores) == 5

    # Check that each sub-score is within max points
    for sub in result.sub_scores:
        assert sub.earned_points <= sub.max_points
        assert sub.earned_points >= 0.0


def test_anti_hallucination_validator_and_xyz_auditor():
    auditor = LLMRubricAuditor()
    sample_bullets = [
        BulletItem(
            id="b_test_1",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Responsible for fixing bugs and attending standups.",
            has_action_verb=False,
            has_metric=False,
            word_count=7
        )
    ]

    critiques = auditor.evaluate_bullets(sample_bullets)
    assert len(critiques) == 1
    c = critiques[0]

    # Verify bracketed placeholders guardrail
    assert "[" in c.suggested_rewrite_with_placeholders
    assert "]" in c.suggested_rewrite_with_placeholders
    assert c.has_unverified_placeholders is True
    assert len(c.clarifying_question.strip()) > 0
    assert c.severity in (SeverityLevel.CRITICAL, SeverityLevel.HIGH_IMPACT)


def test_critique_validator_forces_bracket_guardrail():
    raw_critique = BulletCritique(
        bullet_id="b99",
        original_text="Maintained web servers.",
        severity=SeverityLevel.HIGH_IMPACT,
        issue_category="VAGUE_METRICS",
        auditor_explanation="No numbers.",
        suggested_rewrite_with_placeholders="Maintained 50 web servers",  # Omitted brackets!
        clarifying_question=""
    )

    sanitized = LLMRubricAuditor.validate_critique(raw_critique)
    assert "[" in sanitized.suggested_rewrite_with_placeholders
    assert "]" in sanitized.suggested_rewrite_with_placeholders
    assert len(sanitized.clarifying_question) > 0
