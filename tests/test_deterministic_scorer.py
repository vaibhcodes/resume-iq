import pytest
from app.services.deterministic_scorer import DeterministicAuditor

SAMPLE_STRONG_BULLETS = [
    "Architected and deployed distributed event-driven pipeline processing 100,000+ RPS with 99.99% uptime.",
    "Engineered database query optimizations, reducing p99 latency by 45% and saving $120k annually in cloud spend.",
    "Automated CI/CD deployment pipelines using GitHub Actions, decreasing release cycle from 3 days to 25 minutes."
]

SAMPLE_WEAK_BULLETS = [
    "Responsible for helping the team with bug fixes and daily meetings.",
    "Worked on database queries and participated in backend discussions.",
    "Assisted with customer support tickets and documentation."
]

def test_metric_detection():
    metric_bullet = "Reduced API latency by 35% and scaled traffic to 50,000 requests per second."
    res = DeterministicAuditor.analyze_bullet_metrics(metric_bullet)
    assert res["has_metric"] is True
    assert res["metric_count"] >= 2

def test_verb_detection():
    strong = "Spearheaded migration to microservices architecture."
    weak = "Responsible for handling microservices migrations."
    
    res_strong = DeterministicAuditor.analyze_bullet_verbs(strong)
    res_weak = DeterministicAuditor.analyze_bullet_verbs(weak)

    assert res_strong["is_strong_start"] is True
    assert res_strong["is_passive"] is False

    assert res_weak["is_strong_start"] is False
    assert res_weak["is_passive"] is True

def test_deterministic_scoring_strong_vs_weak():
    strong_report = DeterministicAuditor.calculate_deterministic_score(
        resume_text="\n".join(SAMPLE_STRONG_BULLETS * 3),
        bullets=SAMPLE_STRONG_BULLETS
    )
    weak_report = DeterministicAuditor.calculate_deterministic_score(
        resume_text="\n".join(SAMPLE_WEAK_BULLETS * 3),
        bullets=SAMPLE_WEAK_BULLETS
    )

    assert strong_report["total_deterministic_score"] > weak_report["total_deterministic_score"]
    assert strong_report["breakdown"]["quantification"]["score"] > weak_report["breakdown"]["quantification"]["score"]
    assert strong_report["breakdown"]["action_verbs"]["score"] > weak_report["breakdown"]["action_verbs"]["score"]

def test_job_description_alignment():
    jd = "Seeking Senior Backend Engineer with expertise in Python, Kubernetes, PostgreSQL, and distributed caching."
    resume = "Senior Software Engineer with 6 years experience architecting Python microservices, PostgreSQL clusters, and Kubernetes infrastructure."
    
    report = DeterministicAuditor.calculate_deterministic_score(
        resume_text=resume,
        bullets=["Architected Python microservices on Kubernetes.", "Optimized PostgreSQL queries by 40%."],
        job_description=jd
    )

    matched = report["breakdown"]["competency_or_jd_alignment"]["matched_keywords"]
    assert "python" in matched
    assert "kubernetes" in matched
    assert "postgresql" in matched
    assert report["breakdown"]["competency_or_jd_alignment"]["score"] > 10.0
