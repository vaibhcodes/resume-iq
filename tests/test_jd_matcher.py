import pytest
from app.schemas.resume import ParsedResume, BulletItem, ResumeSectionType
from app.nlp.jd_matcher import (
    JobDescriptionMatcher,
    MatchMode,
    MatchTier,
    SkillMatchMatrix,
)


@pytest.fixture
def sample_backend_resume() -> ParsedResume:
    bullets = [
        BulletItem(
            id="b_exp_1",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Architected distributed microservices in Python and FastAPI, serving 100,000+ RPS with 99.99% uptime.",
            has_action_verb=True,
            has_metric=True,
            word_count=13
        ),
        BulletItem(
            id="b_exp_2",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Optimized PostgreSQL queries and integrated Redis caching, cutting p99 latency by 45%.",
            has_action_verb=True,
            has_metric=True,
            word_count=11
        ),
        BulletItem(
            id="b_exp_3",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Automated Kubernetes cluster deployments via GitHub Actions CI/CD pipelines.",
            has_action_verb=True,
            has_metric=False,
            word_count=9
        ),
    ]

    return ParsedResume(
        version_id="v_backend_test",
        redacted_text=(
            "Alex Developer\n[EMAIL_REDACTED] | [PHONE_REDACTED]\n\n"
            "EXPERIENCE\n"
            "- Architected distributed microservices in Python and FastAPI.\n"
            "- Optimized PostgreSQL queries and integrated Redis caching.\n"
            "- Automated Kubernetes cluster deployments.\n\n"
            "SKILLS\n"
            "Python, FastAPI, PostgreSQL, Redis, Kubernetes, Docker, Go, Kafka, Cassandra"
        ),
        sections={
            ResumeSectionType.SKILLS: "Python, FastAPI, PostgreSQL, Redis, Kubernetes, Docker, Go, Kafka, Cassandra"
        },
        bullets=bullets,
        extracted_skills=["Python", "FastAPI", "PostgreSQL", "Redis", "Kubernetes", "Docker", "Go", "Kafka", "Cassandra"]
    )


def test_target_role_mode_backend_swe(sample_backend_resume: ParsedResume):
    matrix = JobDescriptionMatcher.match(
        parsed_resume=sample_backend_resume,
        mode=MatchMode.TARGET_ROLE,
        target_role="Backend SWE"
    )

    assert isinstance(matrix, SkillMatchMatrix)
    assert matrix.mode == MatchMode.TARGET_ROLE
    assert "Backend" in matrix.target_role_or_title
    assert matrix.overall_alignment_score > 50.0

    # Strong matches (proven in bullets)
    strong_names = {item.skill_name.lower() for item in matrix.strong_matches}
    assert "python" in strong_names
    assert "redis" in strong_names
    assert "postgresql" in strong_names
    assert "kubernetes" in strong_names

    # Check that strong matches have evidence bullet IDs
    python_match = next(item for item in matrix.strong_matches if item.skill_name.lower() == "python")
    assert "b_exp_1" in python_match.evidence_bullet_ids
    assert python_match.confidence_score == 1.0

    # Unproven matches (listed in resume skills, but absent in bullets)
    unproven_names = {item.skill_name.lower() for item in matrix.unproven_matches}
    assert "go" in unproven_names or "kafka" in unproven_names
    for item in matrix.unproven_matches:
        assert item.recommendation is not None
        assert "never demonstrated" in item.recommendation.lower()

    # Missing skills (not in bullets and not in skills section)
    missing_names = {item.skill_name.lower() for item in matrix.missing_skills}
    for item in matrix.missing_skills:
        assert item.recommendation is not None
        assert "do not fabricate" in item.recommendation.lower()

    # Project archetypes should be loaded from role_benchmarks.json
    assert len(matrix.expected_project_archetypes) > 0


def test_target_role_mode_data_scientist(sample_backend_resume: ParsedResume):
    # A backend engineer evaluated against Data Scientist role benchmark
    matrix = JobDescriptionMatcher.match(
        parsed_resume=sample_backend_resume,
        mode=MatchMode.TARGET_ROLE,
        target_role="Data Scientist / AI-ML Engineer"
    )

    assert "Data Scientist" in matrix.target_role_or_title
    missing_names = {item.skill_name.lower() for item in matrix.missing_skills}
    # PyTorch, TensorFlow, Scikit-learn should be missing from this backend resume
    assert "pytorch" in missing_names
    assert "tensorflow" in missing_names


def test_jd_match_mode_custom_job_description(sample_backend_resume: ParsedResume):
    custom_jd = """
    Job Title: Senior Infrastructure Platform Engineer
    
    Requirements:
    - 4+ years experience with Python and high-performance microservices.
    - Deep hands-on expertise with Kubernetes, Docker, and PostgreSQL.
    - Experience with Redis caching and distributed data stores.
    
    Preferred Qualifications:
    - Experience with Kafka streaming and Terraform.
    - Familiarity with Cassandra or distributed NoSQL databases.
    """

    matrix = JobDescriptionMatcher.match(
        parsed_resume=sample_backend_resume,
        mode=MatchMode.JD_MATCH,
        job_description=custom_jd
    )

    assert matrix.mode == MatchMode.JD_MATCH
    assert matrix.overall_alignment_score >= 60.0

    strong_names = {item.skill_name.lower() for item in matrix.strong_matches}
    assert "python" in strong_names
    assert "kubernetes" in strong_names
    assert "redis" in strong_names

    # Check actionable recommendations
    assert len(matrix.actionable_recommendations) > 0


def test_general_mode_matching(sample_backend_resume: ParsedResume):
    matrix = JobDescriptionMatcher.match(
        parsed_resume=sample_backend_resume,
        mode=MatchMode.GENERAL
    )

    assert matrix.mode == MatchMode.GENERAL
    assert "General" in matrix.target_role_or_title
    assert matrix.overall_alignment_score > 0.0
