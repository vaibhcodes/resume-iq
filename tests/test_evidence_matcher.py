"""Phase 04 tests for evidence-based skill verification and JD matching."""
from app.ingestion.segmenter import ResumeSegmenter
from app.nlp.evidence_matcher import (
    EVIDENCE_WEIGHTS,
    EvidenceBasedSkillMatcher,
    SkillEvidenceCategory,
    parse_structured_jd,
)


def test_java_does_not_match_javascript_and_pandas_does_not_establish_pytorch():
    resume = """
EXPERIENCE
Software Engineer | Acme (2022 - Present)
- Built web frontend dashboards using JavaScript and React.
- Analyzed tabular CSV datasets using Pandas and SQL.
"""
    parsed = ResumeSegmenter.build_parsed_resume(resume)
    jd = "Required: Java, JavaScript, PyTorch, SQL"
    report = EvidenceBasedSkillMatcher.match(parsed, jd)
    by_skill = {r.canonical_skill: r for r in report.skill_records}

    assert by_skill["javascript"].category == SkillEvidenceCategory.DEMONSTRATED_IN_EXPERIENCE
    assert by_skill["java"].category == SkillEvidenceCategory.NO_EVIDENCE
    assert by_skill["pytorch"].category == SkillEvidenceCategory.NO_EVIDENCE
    assert by_skill["sql"].category == SkillEvidenceCategory.DEMONSTRATED_IN_EXPERIENCE


def test_aliases_and_evidence_weight_hierarchy():
    resume = """
EXPERIENCE
Backend Engineer | Corp (2022 - Present)
- Tuned Postgres queries reducing latency by 35%.

PROJECTS
ML Classifier
- Trained churn model using sklearn.

EDUCATION
B.S. Computer Science (completed AWS cloud coursework)

SKILLS
Kubernetes
"""
    parsed = ResumeSegmenter.build_parsed_resume(resume)
    jd = "Required: PostgreSQL, Scikit-learn, AWS, Kubernetes, Kafka"
    report = EvidenceBasedSkillMatcher.match(parsed, jd)
    by_skill = {r.canonical_skill: r for r in report.skill_records}

    assert by_skill["postgresql"].category == SkillEvidenceCategory.DEMONSTRATED_IN_EXPERIENCE
    assert by_skill["postgresql"].matching_method == "alias"
    assert by_skill["scikit-learn"].category == SkillEvidenceCategory.DEMONSTRATED_IN_PROJECT
    assert by_skill["aws"].category == SkillEvidenceCategory.EDUCATION_OR_CERTIFICATION
    assert by_skill["kubernetes"].category == SkillEvidenceCategory.SKILLS_SECTION_ONLY
    assert by_skill["kafka"].category == SkillEvidenceCategory.NO_EVIDENCE

    assert (
        EVIDENCE_WEIGHTS[SkillEvidenceCategory.DEMONSTRATED_IN_EXPERIENCE]
        > EVIDENCE_WEIGHTS[SkillEvidenceCategory.DEMONSTRATED_IN_PROJECT]
        > EVIDENCE_WEIGHTS[SkillEvidenceCategory.EDUCATION_OR_CERTIFICATION]
        > EVIDENCE_WEIGHTS[SkillEvidenceCategory.SKILLS_SECTION_ONLY]
        > EVIDENCE_WEIGHTS[SkillEvidenceCategory.NO_EVIDENCE]
    )


def test_negation_does_not_count_as_demonstrated_skill():
    resume = """
EXPERIENCE
Engineer | Beta (2022 - Present)
- Built REST APIs in Python; no experience with Kubernetes or PyTorch.
"""
    parsed = ResumeSegmenter.build_parsed_resume(resume)
    jd = "Required: Python, Kubernetes, PyTorch"
    report = EvidenceBasedSkillMatcher.match(parsed, jd)
    by_skill = {r.canonical_skill: r for r in report.skill_records}

    assert by_skill["python"].category == SkillEvidenceCategory.DEMONSTRATED_IN_EXPERIENCE
    assert by_skill["kubernetes"].category == SkillEvidenceCategory.NO_EVIDENCE
    assert by_skill["pytorch"].category == SkillEvidenceCategory.NO_EVIDENCE


def test_keyword_stuffing_warning_and_non_fabricating_recommendations():
    resume = """
EXPERIENCE
Intern | Gamma (2023 - Present)
- Wrote basic Python helper scripts for data formatting.

SKILLS
Python, Java, Go, Rust, Kubernetes, Docker, Kafka, Redis, Terraform, AWS
"""
    parsed = ResumeSegmenter.build_parsed_resume(resume)
    jd = "Required: Python, Kubernetes, Go\nPreferred: Kafka"
    report = EvidenceBasedSkillMatcher.match(parsed, jd)

    assert report.keyword_stuffing_warning is not None
    assert "keyword stuffing" in report.keyword_stuffing_warning.lower()
    for gap in report.prioritized_skill_gaps:
        assert "add" not in gap.recommendation.lower() or "do not add" in gap.recommendation.lower() or "if you genuinely used" in gap.recommendation.lower()


def test_structured_jd_parsing_separates_sections():
    jd = """
Requirements:
- 3+ years of backend engineering experience.
- Proficiency in Python and PostgreSQL.
Preferred:
- Experience with Kafka or Redis.
Responsibilities:
- Design scalable APIs.
Education:
- Bachelor's degree in Computer Science.
"""
    parsed_jd = parse_structured_jd(jd)
    assert "python" in parsed_jd.required_skills
    assert "postgresql" in parsed_jd.required_skills
    assert "kafka" in parsed_jd.preferred_skills
    assert "redis" in parsed_jd.preferred_skills
    assert len(parsed_jd.experience_requirements) == 1
    assert len(parsed_jd.education_requirements) == 1
    assert len(parsed_jd.responsibilities) >= 1


def test_semantic_backend_reported_honestly():
    resume = "EXPERIENCE\n- Built Python services."
    parsed = ResumeSegmenter.build_parsed_resume(resume)
    report = EvidenceBasedSkillMatcher.match(parsed, "Required: Python")
    assert report.semantic_backend in (
        "sentence_transformers:all-MiniLM-L6-v2",
        "lexical_token_overlap_fallback",
    )
