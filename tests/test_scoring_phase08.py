"""Phase 08 comprehensive tests for the canonical 6-pillar explainable scoring engine."""
from app.auditor.llm_reviewer import LLMReviewer
from app.ingestion.pii_scrubber import ContactCompleteness
from app.ingestion.segmenter import ResumeSegmenter
from app.schemas.resume import BulletItem, ParsedResume, ResumeSectionType
from app.scoring.calculator import ScoringCalculator


def _make_standard_resume() -> ParsedResume:
    text = """
EXPERIENCE
Senior Engineer | Acme Corp (2021 - Present)
- Architected distributed caching layer with Redis, reducing p99 latency by 45%.
- Engineered automated CI/CD pipeline in Docker, cutting release time by 60%.
- Optimized PostgreSQL queries saving $40,000 annually on cloud compute.
- Mentored 6 junior engineers on clean Python architecture and unit testing.

EDUCATION
B.S. in Computer Science, Example University (2017 - 2021)

SKILLS
Python, Redis, Docker, PostgreSQL
"""
    return ResumeSegmenter.build_parsed_resume(text, filename="std.txt")


def test_weights_sum_to_100_and_mathematical_aggregation_holds():
    parsed = _make_standard_resume()
    contact = ContactCompleteness(has_email=True, has_phone=True, has_linkedin=True, has_location=True)
    xyz = LLMReviewer(api_key="").evaluate_bullets(parsed.bullets)

    for mode, exp_det_w in (("GENERAL", 0.75), ("JD_MATCH", 0.80)):
        rep = ScoringCalculator.calculate_6_pillars(
            parsed_resume=parsed,
            contact_info=contact,
            xyz_checklists=xyz,
            profile=mode,
        )
        assert round(sum(p.max_points for p in rep.pillars), 1) == 100.0
        assert rep.deterministic_ratio == exp_det_w
        reconstructed = round(
            rep.deterministic_ratio * rep.deterministic_score
            + (1.0 - rep.deterministic_ratio) * rep.llm_component_score,
            1,
        )
        assert abs(rep.overall_score - reconstructed) <= 0.2
        assert 0.0 <= rep.overall_score <= 100.0


def test_empty_document_scores_within_bounds_without_crashing():
    empty = ParsedResume(version_id="v_empty", redacted_text="", sections={}, bullets=[], extracted_skills=[])
    rep = ScoringCalculator.calculate_6_pillars(parsed_resume=empty, contact_info=None, xyz_checklists=[], profile="GENERAL")
    assert 0.0 <= rep.overall_score <= 100.0
    assert rep.llm_available is False
    assert rep.overall_score < 40.0


def test_academic_projects_only_candidate_not_penalized_for_missing_experience():
    proj_only = ResumeSegmenter.build_parsed_resume(
        """
PROJECTS
Retinal Disease Detection (2024 - 2025)
- Trained ResNet-18 classifier in PyTorch achieving 0.91 AUC on 3,200 images.
- Built FastAPI inference endpoint cutting latency by 35% to 90ms.

EDUCATION
B.S. Computer Science (2021 - 2025)

SKILLS
PyTorch, FastAPI, Python
"""
    )
    contact = ContactCompleteness(has_email=True, has_phone=True, has_linkedin=True, has_location=True)
    rep = ScoringCalculator.calculate_6_pillars(parsed_resume=proj_only, contact_info=contact, xyz_checklists=[], profile="GENERAL")
    p1 = next(p for p in rep.pillars if "Pillar 1" in p.category_name)
    assert not any("Missing standard 'Experience'" in d for d in p1.deductions_ledger)


def test_duplicate_bullets_do_not_inflate_bullet_density():
    dup_bullet = BulletItem(
        id="dup",
        section=ResumeSectionType.EXPERIENCE,
        raw_text="Built backend service in Python.",
        normalized_text="Built backend service in Python.",
        has_action_verb=True,
        has_metric=False,
        word_count=5,
    )
    parsed = ParsedResume(
        version_id="v_dup",
        redacted_text="EXPERIENCE\n2021 - Present\nBuilt backend service in Python.\nEDUCATION\nB.S. CS\nSKILLS\nPython",
        sections={ResumeSectionType.EXPERIENCE: "x", ResumeSectionType.EDUCATION: "y", ResumeSectionType.SKILLS: "Python"},
        bullets=[dup_bullet, dup_bullet.model_copy(update={"id": "dup2"}), dup_bullet.model_copy(update={"id": "dup3"}), dup_bullet.model_copy(update={"id": "dup4"})],
        extracted_skills=["Python"],
    )
    rep = ScoringCalculator.calculate_6_pillars(parsed_resume=parsed, contact_info=None, xyz_checklists=[], profile="GENERAL")
    p6 = next(p for p in rep.pillars if "Pillar 6" in p.category_name)
    assert any("Only 1 unique" in d for d in p6.deductions_ledger)


def test_identical_inputs_produce_identical_scores():
    parsed = _make_standard_resume()
    contact = ContactCompleteness(has_email=True, has_phone=True, has_linkedin=True, has_location=True)
    xyz = LLMReviewer(api_key="").evaluate_bullets(parsed.bullets)
    r1 = ScoringCalculator.calculate_6_pillars(parsed_resume=parsed, contact_info=contact, xyz_checklists=xyz, profile="GENERAL")
    r2 = ScoringCalculator.calculate_6_pillars(parsed_resume=parsed, contact_info=contact, xyz_checklists=xyz, profile="GENERAL")
    assert r1.model_dump() == r2.model_dump()
