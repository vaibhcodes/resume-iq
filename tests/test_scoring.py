import pytest
from app.schemas.resume import ParsedResume, BulletItem, ResumeSectionType
from app.ingestion.pii_scrubber import ContactCompleteness
from app.nlp.lexical_analyzer import LexicalAnalyzer
from app.nlp.skill_verifier import SkillVerifier
from app.nlp.jd_matcher import JobDescriptionMatcher, MatchMode
from app.auditor.llm_reviewer import LLMReviewer
from app.scoring.calculator import ScoringCalculator, AuditScoreReport


@pytest.fixture
def baseline_resume() -> ParsedResume:
    bullets = [
        BulletItem(
            id="b1",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Architected distributed event-driven pipeline in Python and Kafka processing 120,000+ RPS with 99.99% uptime.",
            has_action_verb=True,
            has_metric=True,
            word_count=14
        ),
        BulletItem(
            id="b2",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Optimized PostgreSQL queries and Redis caching layer, reducing p99 latency by 45% and saving $60,000 annually.",
            has_action_verb=True,
            has_metric=True,
            word_count=16
        ),
        BulletItem(
            id="b3",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Automated Kubernetes multi-region deployments with Docker, accelerating release cycle from 3 days to 15 minutes.",
            has_action_verb=True,
            has_metric=True,
            word_count=15
        ),
        BulletItem(
            id="b4",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Mentored 8 junior software engineers in test-driven development and clean microservices architecture.",
            has_action_verb=True,
            has_metric=True,
            word_count=12
        ),
    ]

    redacted_text = (
        "Taylor Morgan\n[EMAIL_REDACTED] | [PHONE_REDACTED] | San Francisco, CA | [URL_REDACTED]\n\n"
        "EXPERIENCE\n"
        "Senior Infrastructure Engineer | ScaleTech (2021 - Present)\n"
        "- Architected distributed event-driven pipeline in Python and Kafka processing 120,000+ RPS.\n"
        "- Optimized PostgreSQL queries and Redis caching layer, reducing p99 latency by 45%.\n"
        "- Automated Kubernetes multi-region deployments with Docker.\n"
        "- Mentored 8 junior software engineers in test-driven development.\n\n"
        "EDUCATION\n"
        "B.S. in Computer Science | University of California (2017 - 2021)\n\n"
        "SKILLS\n"
        "Python, Kafka, PostgreSQL, Redis, Kubernetes, Docker, Go, AWS, CI/CD"
    )

    return ParsedResume(
        version_id="v_baseline",
        redacted_text=redacted_text,
        sections={
            ResumeSectionType.CONTACT: "[EMAIL_REDACTED] | [PHONE_REDACTED] | San Francisco, CA",
            ResumeSectionType.EXPERIENCE: "- Architected distributed pipeline...",
            ResumeSectionType.EDUCATION: "B.S. in Computer Science...",
            ResumeSectionType.SKILLS: "Python, Kafka, PostgreSQL, Redis, Kubernetes, Docker, Go, AWS, CI/CD"
        },
        bullets=bullets,
        extracted_skills=["Python", "Kafka", "PostgreSQL", "Redis", "Kubernetes", "Docker", "Go", "AWS", "CI/CD"]
    )


@pytest.fixture
def baseline_contact() -> ContactCompleteness:
    return ContactCompleteness(
        has_email=True,
        has_phone=True,
        has_linkedin=True,
        has_location=True
    )


def test_scoring_deterministic_repeatability(baseline_resume, baseline_contact):
    """
    Test that running the scoring calculator on the exact same resume twice
    yields identical scores down to floating-point values across all pillars.
    """
    lexical = LexicalAnalyzer.analyze_resume(baseline_resume)
    skills = SkillVerifier.verify_skills(baseline_resume)
    reviewer = LLMReviewer()
    xyz = reviewer.evaluate_bullets(baseline_resume.bullets)

    report_run1 = ScoringCalculator.calculate_6_pillars(
        parsed_resume=baseline_resume,
        contact_info=baseline_contact,
        lexical_summary=lexical,
        skill_verification=skills,
        xyz_checklists=xyz,
        mode="GENERAL"
    )

    report_run2 = ScoringCalculator.calculate_6_pillars(
        parsed_resume=baseline_resume,
        contact_info=baseline_contact,
        lexical_summary=lexical,
        skill_verification=skills,
        xyz_checklists=xyz,
        mode="GENERAL"
    )

    assert report_run1.overall_score == report_run2.overall_score
    for p1, p2 in zip(report_run1.pillars, report_run2.pillars):
        assert p1.category_name == p2.category_name
        assert p1.earned_points == p2.earned_points
        assert p1.deductions_ledger == p2.deductions_ledger


def test_action_verb_degradation_perturbation(baseline_resume, baseline_contact):
    """
    Perturbation Test: Degrade strong action verbs to weak passive phrasing ('Responsible for', 'Worked on').
    Verify that Pillar 3 (Content Quality & Impact) score drops deterministically,
    while Pillar 1 (Parseability & ATS Hygiene) remains invariant.
    """
    # 1. Baseline Score
    lexical_base = LexicalAnalyzer.analyze_resume(baseline_resume)
    skills_base = SkillVerifier.verify_skills(baseline_resume)
    reviewer = LLMReviewer()
    xyz_base = reviewer.evaluate_bullets(baseline_resume.bullets)

    report_base = ScoringCalculator.calculate_6_pillars(
        parsed_resume=baseline_resume,
        contact_info=baseline_contact,
        lexical_summary=lexical_base,
        skill_verification=skills_base,
        xyz_checklists=xyz_base,
        mode="GENERAL"
    )

    # 2. Perturbed Resume with Weak Passive Phrasing
    degraded_bullets = [
        BulletItem(
            id="b1_deg",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Responsible for event-driven pipeline in Python processing 120,000+ RPS with 99.99% uptime.",
            has_action_verb=False,
            has_metric=True,
            word_count=13
        ),
        BulletItem(
            id="b2_deg",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Worked on PostgreSQL queries and Redis caching, reducing p99 latency by 45%.",
            has_action_verb=False,
            has_metric=True,
            word_count=13
        ),
        BulletItem(
            id="b3_deg",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Helped with Kubernetes multi-region deployments with Docker.",
            has_action_verb=False,
            has_metric=False,
            word_count=8
        ),
        BulletItem(
            id="b4_deg",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Assisted in mentoring junior software engineers.",
            has_action_verb=False,
            has_metric=False,
            word_count=6
        ),
    ]

    degraded_resume = baseline_resume.model_copy(update={"bullets": degraded_bullets})
    lexical_deg = LexicalAnalyzer.analyze_resume(degraded_resume)
    xyz_deg = reviewer.evaluate_bullets(degraded_bullets)

    report_deg = ScoringCalculator.calculate_6_pillars(
        parsed_resume=degraded_resume,
        contact_info=baseline_contact,
        lexical_summary=lexical_deg,
        skill_verification=skills_base,
        xyz_checklists=xyz_deg,
        mode="GENERAL"
    )

    # Pillar 1 (Parseability & ATS Hygiene) must remain unchanged
    p1_base = next(p for p in report_base.pillars if "Pillar 1" in p.category_name)
    p1_deg = next(p for p in report_deg.pillars if "Pillar 1" in p.category_name)
    assert p1_base.earned_points == p1_deg.earned_points

    # Pillar 3 (Content Quality & Impact) must drop deterministically
    p3_base = next(p for p in report_base.pillars if "Pillar 3" in p.category_name)
    p3_deg = next(p for p in report_deg.pillars if "Pillar 3" in p.category_name)
    assert p3_deg.earned_points < p3_base.earned_points
    assert any("passive phrasing" in d for d in p3_deg.deductions_ledger)


def test_jd_skill_removal_perturbation(baseline_resume, baseline_contact):
    """
    Perturbation Test in JD_MATCH mode:
    Remove target skills required by the job description from the resume.
    Verify that Pillar 4 (Skill & Role Alignment) score drops deterministically
    and appends explicit human-readable deductions to the ledger.
    """
    target_jd = """
    Requirements:
    - 4+ years experience with Python and distributed systems.
    - Hands-on expertise with Kafka, Redis, and PostgreSQL.
    - Deep knowledge of Kubernetes orchestration and Docker containerization.
    """

    # 1. Full Match Baseline
    matrix_base = JobDescriptionMatcher.match(
        parsed_resume=baseline_resume,
        mode=MatchMode.JD_MATCH,
        job_description=target_jd
    )
    lexical = LexicalAnalyzer.analyze_resume(baseline_resume)
    skills_base = SkillVerifier.verify_skills(baseline_resume)
    reviewer = LLMReviewer()
    xyz = reviewer.evaluate_bullets(baseline_resume.bullets)

    report_jd_base = ScoringCalculator.calculate_6_pillars(
        parsed_resume=baseline_resume,
        contact_info=baseline_contact,
        lexical_summary=lexical,
        skill_verification=skills_base,
        xyz_checklists=xyz,
        skill_matrix=matrix_base,
        mode="JD_MATCH"
    )

    # 2. Perturbed Resume: Strip out Kafka, Redis, and Kubernetes from bullets and skills
    stripped_bullets = [
        BulletItem(
            id="b1_str",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Architected distributed pipeline in Python processing 120,000+ RPS with 99.99% uptime.",
            has_action_verb=True,
            has_metric=True,
            word_count=12
        ),
        BulletItem(
            id="b2_str",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Optimized database queries, reducing p99 latency by 45%.",
            has_action_verb=True,
            has_metric=True,
            word_count=8
        ),
    ]
    stripped_resume = baseline_resume.model_copy(update={
        "bullets": stripped_bullets,
        "extracted_skills": ["Python"]
    })

    matrix_stripped = JobDescriptionMatcher.match(
        parsed_resume=stripped_resume,
        mode=MatchMode.JD_MATCH,
        job_description=target_jd
    )

    report_jd_stripped = ScoringCalculator.calculate_6_pillars(
        parsed_resume=stripped_resume,
        contact_info=baseline_contact,
        lexical_summary=lexical,
        skill_verification=skills_base,
        xyz_checklists=xyz,
        skill_matrix=matrix_stripped,
        mode="JD_MATCH"
    )

    p4_base = next(p for p in report_jd_base.pillars if "Pillar 4" in p.category_name)
    p4_stripped = next(p for p in report_jd_stripped.pillars if "Pillar 4" in p.category_name)

    assert p4_stripped.max_points == 30.0  # JD match mode has 30 pts for Pillar 4
    assert p4_stripped.earned_points < p4_base.earned_points
    assert len(p4_stripped.deductions_ledger) > 0
    assert any("Missing core competencies" in d for d in p4_stripped.deductions_ledger)


def test_deductions_ledger_human_readable_strings(baseline_resume, baseline_contact):
    """
    Verify that every point deduction produces a clear, descriptive string.
    """
    # Remove contact info completely to trigger Pillar 1 deductions
    incomplete_contact = ContactCompleteness(
        has_email=False,
        has_phone=False,
        has_linkedin=False,
        has_location=False
    )

    lexical = LexicalAnalyzer.analyze_resume(baseline_resume)
    skills = SkillVerifier.verify_skills(baseline_resume)
    reviewer = LLMReviewer()
    xyz = reviewer.evaluate_bullets(baseline_resume.bullets)

    report = ScoringCalculator.calculate_6_pillars(
        parsed_resume=baseline_resume,
        contact_info=incomplete_contact,
        lexical_summary=lexical,
        skill_verification=skills,
        xyz_checklists=xyz,
        mode="GENERAL"
    )

    p1 = next(p for p in report.pillars if "Pillar 1" in p.category_name)
    assert len(p1.deductions_ledger) >= 3
    assert any("Missing email" in d for d in p1.deductions_ledger)
    assert any("Missing phone" in d for d in p1.deductions_ledger)
