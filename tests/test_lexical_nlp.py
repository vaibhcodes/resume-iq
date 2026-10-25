import pytest
from app.schemas.resume import BulletItem, ResumeSectionType, ParsedResume
from app.nlp.lexical_analyzer import LexicalAnalyzer
from app.nlp.skill_verifier import SkillVerifier, SkillStatus


def test_action_verb_and_passive_phrase_detection():
    # Strong action verb
    strong_bullet = BulletItem(
        id="b_strong",
        section=ResumeSectionType.EXPERIENCE,
        raw_text="Architected distributed database streaming pipeline with sub-second replication latency.",
        word_count=9
    )
    analysis_strong = LexicalAnalyzer.analyze_bullet(strong_bullet)
    assert analysis_strong.has_leading_action_verb is True
    assert analysis_strong.is_passive_or_weak is False
    assert analysis_strong.leading_word.lower() == "architected"

    # Weak passive phrasing
    weak_bullet = BulletItem(
        id="b_weak",
        section=ResumeSectionType.EXPERIENCE,
        raw_text="Responsible for maintaining server backups and assisting team with software installations.",
        word_count=11
    )
    analysis_weak = LexicalAnalyzer.analyze_bullet(weak_bullet)
    assert analysis_weak.is_passive_or_weak is True
    assert analysis_weak.has_leading_action_verb is False
    assert "responsible for" in analysis_weak.weak_phrase_matched.lower()


def test_action_verb_repetition_tracking():
    # Repeat "Developed" 4 times
    bullets = [
        BulletItem(id="b1", section=ResumeSectionType.EXPERIENCE, raw_text="Developed web microservices in Python.", word_count=5),
        BulletItem(id="b2", section=ResumeSectionType.EXPERIENCE, raw_text="Developed distributed caching layer using Redis.", word_count=6),
        BulletItem(id="b3", section=ResumeSectionType.EXPERIENCE, raw_text="Developed automated test suite in pytest.", word_count=6),
        BulletItem(id="b4", section=ResumeSectionType.EXPERIENCE, raw_text="Developed CI/CD deployment workflows with GitHub Actions.", word_count=7),
        BulletItem(id="b5", section=ResumeSectionType.EXPERIENCE, raw_text="Spearheaded architecture overhaul across 5 clusters.", word_count=6),
    ]

    resume = ParsedResume(
        version_id="v_rep_test",
        redacted_text="",
        sections={},
        bullets=bullets,
        extracted_skills=[]
    )

    summary = LexicalAnalyzer.analyze_resume(resume)
    assert "develop" in summary.repeated_action_verbs
    assert summary.repeated_action_verbs["develop"] == 4
    # "spearheaded" is only used once, should not be flagged as repeated
    assert "spearhead" not in summary.repeated_action_verbs


def test_quantification_and_length_boundaries():
    # Metric bullet with optimal length
    metric_bullet = BulletItem(
        id="b_metric",
        section=ResumeSectionType.EXPERIENCE,
        raw_text="Engineered query caching mechanism, slashing p99 API latency by 45% and saving $85,000 annually.",
        word_count=14
    )
    analysis = LexicalAnalyzer.analyze_bullet(metric_bullet)
    assert analysis.has_quantification is True
    assert analysis.is_length_valid is True
    assert analysis.length_warning is None
    assert any("45%" in m for m in analysis.detected_metrics)
    assert any("$85,000" in m for m in analysis.detected_metrics)

    # Bullet too short (< 8 words)
    short_bullet = BulletItem(
        id="b_short",
        section=ResumeSectionType.EXPERIENCE,
        raw_text="Built internal admin tools.",
        word_count=4
    )
    analysis_short = LexicalAnalyzer.analyze_bullet(short_bullet)
    assert analysis_short.is_length_valid is False
    assert analysis_short.length_warning == "TOO_SHORT"

    # Bullet too long (> 35 words)
    long_bullet = BulletItem(
        id="b_long",
        section=ResumeSectionType.EXPERIENCE,
        raw_text=(
            "Designed and implemented an end-to-end multi-tenant distributed cloud infrastructure "
            "incorporating asynchronous microservices, redundant message queues, elastic load balancers, "
            "failover databases, real-time telemetry streaming, zero-trust network policies, comprehensive "
            "vulnerability scanning, continuous integration pipelines, automated canary deployments, and "
            "multi-region data synchronization across global cloud environments."
        ),
        word_count=43
    )
    analysis_long = LexicalAnalyzer.analyze_bullet(long_bullet)
    assert analysis_long.is_length_valid is False
    assert analysis_long.length_warning == "TOO_LONG"


def test_cross_section_skill_verification_with_aliases():
    bullets = [
        BulletItem(
            id="b_exp_1",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Architected Kubernetes orchestration pipelines and optimized PostgreSQL relational database queries.",
            word_count=10
        ),
        BulletItem(
            id="b_exp_2",
            section=ResumeSectionType.EXPERIENCE,
            raw_text="Engineered scalable frontend web dashboard using React and TypeScript.",
            word_count=9
        ),
        BulletItem(
            id="b_proj_1",
            section=ResumeSectionType.PROJECTS,
            raw_text="Built deep learning recommendation system using PyTorch and Python.",
            word_count=9
        ),
    ]

    resume = ParsedResume(
        version_id="v_skill_test",
        redacted_text="",
        sections={
            ResumeSectionType.SKILLS: "Python, K8s, Postgres, Torch, TS, Golang, Ruby on Rails"
        },
        bullets=bullets,
        extracted_skills=["Python", "K8s", "Postgres", "Torch", "TS", "Golang", "Ruby on Rails"]
    )

    report = SkillVerifier.verify_skills(resume)

    assert report.total_skills_claimed == 7

    # Check proven skills via aliases
    verified_map = {item.skill_name: item for item in report.verified_skills}

    # "K8s" should be PROVEN_IN_WORK because bullet contains "Kubernetes"
    assert verified_map["K8s"].status == SkillStatus.PROVEN_IN_WORK
    assert "b_exp_1" in verified_map["K8s"].evidence_bullet_ids

    # "Postgres" should be PROVEN_IN_WORK because bullet contains "PostgreSQL"
    assert verified_map["Postgres"].status == SkillStatus.PROVEN_IN_WORK

    # "Torch" should be PROVEN_IN_WORK because project contains "PyTorch"
    assert verified_map["Torch"].status == SkillStatus.PROVEN_IN_WORK

    # "TS" should be PROVEN_IN_WORK because bullet contains "TypeScript"
    assert verified_map["TS"].status == SkillStatus.PROVEN_IN_WORK

    # "Python" is directly mentioned
    assert verified_map["Python"].status == SkillStatus.PROVEN_IN_WORK

    # "Golang" and "Ruby on Rails" are unproven claims (listed in skills, absent in bullets)
    assert verified_map["Golang"].status == SkillStatus.UNPROVEN_CLAIM
    assert verified_map["Ruby on Rails"].status == SkillStatus.UNPROVEN_CLAIM
    assert len(verified_map["Golang"].evidence_bullet_ids) == 0

    assert report.proven_skills_count == 5
    assert report.unproven_skills_count == 2
    assert report.proven_ratio == 0.71
