import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import app.auditor.llm_reviewer as llm_reviewer_module
from app.auditor.hallucination_guard import AntiHallucinationGuard
from app.auditor.llm_reviewer import LLMReviewer, compute_xyz_score, BatchAuditResponse
from app.ingestion.pii_scrubber import ContactCompleteness
from app.schemas.audit import AuditReport, BulletCritique, ExecutionMode, SeverityLevel
from app.schemas.resume import BulletItem, ParsedResume, ResumeSectionType
from app.scoring.calculator import ScoringCalculator


def _make_bullets(count: int):
    return [
        BulletItem(
            id=f"b_{i}",
            section=ResumeSectionType.EXPERIENCE,
            raw_text=f"Built backend service component {i} in Python for internal APIs.",
            has_action_verb=True,
            has_metric=False,
            word_count=9,
        )
        for i in range(1, count + 1)
    ]


def _make_mock_reviewer(fake_generate_content, batch_size: int = 4) -> LLMReviewer:
    reviewer = LLMReviewer(api_key=None, batch_size=batch_size)
    fake_client = SimpleNamespace(
        models=SimpleNamespace(generate_content=fake_generate_content)
    )
    reviewer.client = fake_client
    reviewer.init_failure_reason = None
    return reviewer


def _stub_genai_types(monkeypatch_or_setter):
    """Ensure LLMReviewer can construct GenerateContentConfig even if google-genai isn't installed."""
    if llm_reviewer_module.types is None:
        class DummyConfig:
            def __init__(self, **kwargs):
                self.__dict__.update(kwargs)

        monkeypatch_or_setter(SimpleNamespace(GenerateContentConfig=DummyConfig))


def test_offline_no_client_reports_explicit_metadata():
    bullets = _make_bullets(13)
    reviewer = LLMReviewer(api_key="")
    results, meta = reviewer.evaluate_bullets_with_metadata(bullets, model_name="gemini-2.5-flash", batch_size=5)

    assert len(results) == 13
    assert meta.provider == "offline_heuristic"
    assert meta.requested_model == "gemini-2.5-flash"
    assert meta.actual_execution_mode == ExecutionMode.OFFLINE_NO_CLIENT
    assert meta.fallback_used is True
    assert meta.failure_reason is not None
    assert meta.batch_size == 5
    assert meta.batches_processed == 3
    assert meta.bullets_total == 13
    assert meta.bullets_evaluated == 13
    assert meta.complete_coverage is True
    assert reviewer.last_execution_metadata == meta


def test_empty_bullets_metadata():
    reviewer = LLMReviewer(api_key="")
    results, meta = reviewer.evaluate_bullets_with_metadata([])
    assert results == []
    assert meta.bullets_total == 0
    assert meta.bullets_evaluated == 0
    assert meta.batches_processed == 0
    assert meta.complete_coverage is True


def test_live_llm_batching_covers_more_than_ten_bullets_and_scrubs_jd():
    orig_types = llm_reviewer_module.types
    _stub_genai_types(lambda t: setattr(llm_reviewer_module, "types", t))
    try:
        bullets = _make_bullets(15)
        captured_prompts = []

        def fake_generate(model, contents, config):
            captured_prompts.append(contents)
            assert config.temperature == 0.0
            assert "xyz_score" not in BatchAuditResponse.model_json_schema().get("properties", {})
            # Return checklists for every bullet ID referenced in this batch prompt
            ids = []
            for line in contents.splitlines():
                if line.startswith("ID: "):
                    ids.append(line.split("|")[0].replace("ID:", "").strip())
            payload = {
                "checklists": [
                    {
                        "bullet_id": bid,
                        "original_text": "LLM altered text should be overwritten",
                        "has_clear_what_was_built": True,
                        "has_technical_how": True,
                        "has_measurable_outcome": False,
                        "critique": {
                            "bullet_id": bid,
                            "original_text": "LLM altered text",
                            "severity": "CRITICAL",
                            "issue_category": "MISSING_QUANTIFICATION",
                            "auditor_explanation": "Missing metric.",
                            "suggested_rewrite_with_placeholders": "Built service achieving 45% speedup [across N nodes].",
                            "clarifying_question": "What speedup did you achieve?",
                            "has_unverified_placeholders": True,
                        },
                    }
                    for bid in ids
                ]
            }
            return SimpleNamespace(text=json.dumps(payload))

        reviewer = _make_mock_reviewer(fake_generate, batch_size=4)
        jd_with_pii = "Hiring Backend SWE. Contact recruiter@secretcorp.com or (555) 111-2222."
        results, meta = reviewer.evaluate_bullets_with_metadata(
            bullets,
            job_description=jd_with_pii,
            model_name="gemini-2.5-flash",
        )

        # Full coverage across 4 batches (4+4+4+3 = 15)
        assert len(captured_prompts) == 4
        assert len(results) == 15
        assert [r.bullet_id for r in results] == [b.id for b in bullets]
        assert meta.actual_execution_mode == ExecutionMode.LIVE_LLM
        assert meta.provider == "google_gemini"
        assert meta.fallback_used is False
        assert meta.failed_batches == 0
        assert meta.complete_coverage is True

        # JD PII must never reach prompt
        for prompt in captured_prompts:
            assert "recruiter@secretcorp.com" not in prompt
            assert "(555) 111-2222" not in prompt
            assert "[EMAIL_REDACTED]" in prompt
            assert "[PHONE_REDACTED]" in prompt

        # Deterministic XYZ score & verbatim text restoration & hallucination guard
        for b, r in zip(bullets, results):
            assert r.original_text == b.raw_text
            assert r.xyz_score == compute_xyz_score(True, True, False)
            assert r.critique is not None
            assert r.critique.original_text == b.raw_text
            assert "[VERIFY: 45%]" in r.critique.suggested_rewrite_with_placeholders
    finally:
        llm_reviewer_module.types = orig_types


def test_partial_batch_failure_sets_explicit_fallback_metadata():
    orig_types = llm_reviewer_module.types
    _stub_genai_types(lambda t: setattr(llm_reviewer_module, "types", t))
    try:
        bullets = _make_bullets(6)
        call_count = {"n": 0}

        def fake_generate(model, contents, config):
            call_count["n"] += 1
            if "ID: b_4" in contents:
                raise RuntimeError("429 Quota exceeded")
            ids = [
                line.split("|")[0].replace("ID:", "").strip()
                for line in contents.splitlines()
                if line.startswith("ID: ")
            ]
            payload = {
                "checklists": [
                    {
                        "bullet_id": bid,
                        "original_text": "ignored",
                        "has_clear_what_was_built": True,
                        "has_technical_how": False,
                        "has_measurable_outcome": False,
                        "critique": None,
                    }
                    for bid in ids
                ]
            }
            return SimpleNamespace(text=json.dumps(payload))

        reviewer = _make_mock_reviewer(fake_generate, batch_size=3)
        results, meta = reviewer.evaluate_bullets_with_metadata(bullets)

        assert len(results) == 6
        assert meta.actual_execution_mode == ExecutionMode.PARTIAL_FALLBACK
        assert meta.fallback_used is True
        assert meta.failed_batches == 1
        assert meta.batches_processed == 2
        assert "429 Quota exceeded" in (meta.failure_reason or "")
        assert meta.complete_coverage is True
    finally:
        llm_reviewer_module.types = orig_types


def test_full_api_failure_sets_offline_fallback_metadata():
    orig_types = llm_reviewer_module.types
    _stub_genai_types(lambda t: setattr(llm_reviewer_module, "types", t))
    try:
        bullets = _make_bullets(4)

        def fake_fail(model, contents, config):
            raise ConnectionError("network unreachable")

        reviewer = _make_mock_reviewer(fake_fail, batch_size=2)
        results, meta = reviewer.evaluate_bullets_with_metadata(bullets)

        assert len(results) == 4
        assert meta.actual_execution_mode == ExecutionMode.OFFLINE_FALLBACK
        assert meta.provider == "offline_heuristic"
        assert meta.fallback_used is True
        assert meta.failed_batches == 2
        assert "network unreachable" in (meta.failure_reason or "")
    finally:
        llm_reviewer_module.types = orig_types


def test_hallucination_guard_detects_currency_parens_multiplier_duration_cpp_and_claims():
    critique = BulletCritique(
        bullet_id="b_adv",
        original_text="Maintained backend service in Python.",
        severity=SeverityLevel.CRITICAL,
        issue_category="MISSING_QUANTIFICATION",
        auditor_explanation="Needs real numbers.",
        suggested_rewrite_with_placeholders=(
            "Saved $40,000 annually (45%) with 10x throughput and 50ms latency using C++ "
            "and achieved zero downtime after it doubled revenue [add scale]."
        ),
        clarifying_question="What were your actual verified figures?",
    )

    sanitized = AntiHallucinationGuard.sanitize_critique(critique)
    text = sanitized.suggested_rewrite_with_placeholders

    assert "[VERIFY: $40,000]" in text
    assert "[VERIFY: 45%]" in text
    assert "[VERIFY: 10x]" in text
    assert "[VERIFY: 50ms]" in text
    assert "[VERIFY tool: C++]" in text
    assert "[VERIFY claim: zero downtime]" in text
    assert "[VERIFY claim: doubled]" in text
    assert "[add scale]" in text
    assert sanitized.has_unverified_placeholders is True


def test_scoring_calculator_reports_true_weights_and_effective_mode():
    bullets = _make_bullets(4)
    parsed = ParsedResume(
        version_id="v_test",
        redacted_text="EXPERIENCE\n2021 - Present\nBuilt backend service.\n\nEDUCATION\nB.S. CS\n\nSKILLS\nPython",
        sections={
            ResumeSectionType.EXPERIENCE: "Built backend service.",
            ResumeSectionType.EDUCATION: "B.S. CS",
            ResumeSectionType.SKILLS: "Python",
        },
        bullets=bullets,
        extracted_skills=["Python"],
    )
    contact = ContactCompleteness(has_email=True, has_phone=True, has_linkedin=True, has_location=True)

    general_report = ScoringCalculator.calculate_6_pillars(parsed_resume=parsed, contact_info=contact, profile="GENERAL")
    jd_report = ScoringCalculator.calculate_6_pillars(parsed_resume=parsed, contact_info=contact, profile="JD_MATCH")

    assert general_report.profile_mode == "GENERAL"
    assert general_report.deterministic_ratio == 0.75
    assert jd_report.profile_mode == "JD_MATCH"
    assert jd_report.deterministic_ratio == 0.80


def test_audit_report_accepts_execution_metadata():
    _, meta = LLMReviewer(api_key="").evaluate_bullets_with_metadata(_make_bullets(2))
    report = AuditReport(overall_score=72.0, execution_metadata=meta)
    assert report.execution_metadata is not None
    assert report.execution_metadata.actual_execution_mode == ExecutionMode.OFFLINE_NO_CLIENT
