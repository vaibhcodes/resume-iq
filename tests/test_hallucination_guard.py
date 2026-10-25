import pytest
from app.schemas.audit import BulletCritique, SeverityLevel
from app.schemas.resume import BulletItem, ResumeSectionType
from app.auditor.hallucination_guard import AntiHallucinationGuard
from app.auditor.llm_reviewer import LLMReviewer, XYZChecklist


def test_adversarial_unbracketed_metric_injection():
    """
    Adversarial Case: A mock LLM tries to sneak an unbracketed '45% improvement'
    into the suggestion when the original bullet had no metrics.
    """
    sneaky_critique = BulletCritique(
        bullet_id="b_adversarial_1",
        original_text="Worked on improving API performance and database queries.",
        severity=SeverityLevel.CRITICAL,
        issue_category="MISSING_QUANTIFICATION",
        auditor_explanation="Lacks metrics.",
        # Adversarial rewrite sneaking unbracketed numbers outside brackets:
        suggested_rewrite_with_placeholders="Optimized API queries, achieving a 45% reduction in latency across 12 servers.",
        clarifying_question=""
    )

    sanitized = AntiHallucinationGuard.sanitize_critique(sneaky_critique)

    # Assert that 45% was intercepted and wrapped in [VERIFY: ...]
    assert "[VERIFY: 45%]" in sanitized.suggested_rewrite_with_placeholders
    assert "[VERIFY: 12]" in sanitized.suggested_rewrite_with_placeholders
    assert sanitized.has_unverified_placeholders is True
    assert len(sanitized.clarifying_question) > 0


def test_adversarial_unbracketed_technology_injection():
    """
    Adversarial Case: A mock LLM injects an unmentioned technical tool ('Kafka' and 'Redis')
    outside of brackets when the original resume did not contain them.
    """
    sneaky_tech_critique = BulletCritique(
        bullet_id="b_adversarial_2",
        original_text="Maintained background job processing pipeline in Python.",
        severity=SeverityLevel.HIGH_IMPACT,
        issue_category="LACKS_TECH_SPECIFICITY",
        auditor_explanation="Specify message queue.",
        # Sneaking unbracketed 'Kafka' and 'Redis' outside brackets:
        suggested_rewrite_with_placeholders="Architected background job pipeline in Python using Kafka and Redis [processing N jobs/sec].",
        clarifying_question="What message queue was used?"
    )

    sanitized = AntiHallucinationGuard.sanitize_critique(sneaky_tech_critique)

    # Assert that unmentioned technical frameworks were intercepted and marked [VERIFY tool: ...]
    assert "[VERIFY tool: Kafka]" in sanitized.suggested_rewrite_with_placeholders
    assert "[VERIFY tool: Redis]" in sanitized.suggested_rewrite_with_placeholders
    assert sanitized.has_unverified_placeholders is True


def test_compliant_bracketed_suggestion_preservation():
    """
    Compliant Case: Rewrite properly uses [bracketed placeholders].
    The guard should preserve it without adding false [VERIFY] tags.
    """
    compliant_critique = BulletCritique(
        bullet_id="b_compliant",
        original_text="Worked on improving database performance.",
        severity=SeverityLevel.CRITICAL,
        issue_category="MISSING_QUANTIFICATION",
        auditor_explanation="Lacks outcomes.",
        suggested_rewrite_with_placeholders="Optimized database queries, reducing p99 latency by [X%] across [N endpoints] using [specific indexing technique].",
        clarifying_question="By what percentage did p99 latency drop?",
        has_unverified_placeholders=True
    )

    sanitized = AntiHallucinationGuard.sanitize_critique(compliant_critique)

    assert "[X%]" in sanitized.suggested_rewrite_with_placeholders
    assert "[N endpoints]" in sanitized.suggested_rewrite_with_placeholders
    assert "[VERIFY:" not in sanitized.suggested_rewrite_with_placeholders
    assert sanitized.has_unverified_placeholders is True


def test_existing_metric_in_original_not_flagged():
    """
    Legitimate Case: The original bullet already had '35%' and 'PostgreSQL'.
    The suggestion reiterates them legitimately outside brackets.
    """
    legit_critique = BulletCritique(
        bullet_id="b_legit",
        original_text="Engineered PostgreSQL caching reducing query latency by 35%.",
        severity=SeverityLevel.OPTIONAL_POLISH,
        issue_category="SCOPE",
        auditor_explanation="Clarify user scale.",
        suggested_rewrite_with_placeholders="Engineered PostgreSQL caching reducing query latency by 35% [serving N concurrent users].",
        clarifying_question="How many users were served?"
    )

    sanitized = AntiHallucinationGuard.sanitize_critique(legit_critique)

    # 35% and PostgreSQL were in the original text, so they must NOT be flagged as VERIFY
    assert "[VERIFY: 35%]" not in sanitized.suggested_rewrite_with_placeholders
    assert "[VERIFY tool: PostgreSQL]" not in sanitized.suggested_rewrite_with_placeholders
    assert "35%" in sanitized.suggested_rewrite_with_placeholders


def test_llm_reviewer_xyz_checklist_generation():
    reviewer = LLMReviewer()
    bullets = [
        BulletItem(
            id="b1",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Architected distributed database streaming pipeline with Kafka, processing 100,000+ RPS with 99.99% uptime.",
            has_action_verb=True,
            has_metric=True,
            word_count=13
        ),
        BulletItem(
            id="b2",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Responsible for fixing frontend bugs.",
            has_action_verb=False,
            has_metric=False,
            word_count=5
        )
    ]

    checklists = reviewer.evaluate_bullets(bullets)
    assert len(checklists) == 2

    # Bullet 1 has all XYZ dimensions
    chk1 = checklists[0]
    assert chk1.has_clear_what_was_built is True
    assert chk1.has_technical_how is True
    assert chk1.has_measurable_outcome is True
    assert chk1.xyz_score >= 80

    # Bullet 2 lacks outcomes and action verbs
    chk2 = checklists[1]
    assert chk2.has_measurable_outcome is False
    assert chk2.critique is not None
    assert "[" in chk2.critique.suggested_rewrite_with_placeholders
    assert "]" in chk2.critique.suggested_rewrite_with_placeholders
    assert len(chk2.critique.clarifying_question) > 0
