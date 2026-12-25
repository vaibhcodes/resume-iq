"""Phase 09 tests for the 12-stage bounded workflow state machine."""
from app.auditor.llm_reviewer import LLMReviewer, XYZChecklist
from app.schemas.audit import BulletCritique, SeverityLevel
from app.workflow.state_machine import (
    BoundedAnalysisStateMachine,
    PipelineStrategy,
    WorkflowStage,
)

SAMPLE_RESUME = """
Alex Rivera
alex.secret@example.com | (555) 888-9999

EXPERIENCE
Backend Engineer | Acme (2022 - Present)
- Built Python backend service for billing workflows.
"""


def test_state_machine_emits_all_12_stages_without_pii_in_traces():
    sm = BoundedAnalysisStateMachine(reviewer=LLMReviewer(api_key=""))
    rep = sm.run(SAMPLE_RESUME, job_description="Python Engineer", strategy=PipelineStrategy.WITH_CORRECTIVE_RETRY)
    assert rep.completed is True
    assert len(rep.traces) == 12
    stages = [t.stage for t in rep.traces]
    assert stages[0] == WorkflowStage.INGESTION
    assert stages[-1] == WorkflowStage.FINAL_REPORT
    serialized_traces = " ".join(t.model_dump_json() for t in rep.traces)
    assert "alex.secret@example.com" not in serialized_traces
    assert "888-9999" not in serialized_traces
    assert rep.score_report is not None


def test_context_truncation_and_empty_input_handling():
    sm = BoundedAnalysisStateMachine(reviewer=LLMReviewer(api_key=""), max_context_chars=220)
    rep_long = sm.run(SAMPLE_RESUME + (" filler word" * 50))
    assert rep_long.context_truncated is True
    assert rep_long.completed is True

    rep_empty = sm.run("   ")
    assert rep_empty.completed is False
    assert rep_empty.review_required is True
    assert rep_empty.traces[0].error_category == "EMPTY_INPUT"


def test_retry_exhaustion_flags_review_required_and_respects_budget():
    class FabricatingReviewer(LLMReviewer):
        def evaluate_bullets_with_metadata(self, bullets, job_description=None, model_name="mock", batch_size=None):
            chks, meta = super().evaluate_bullets_with_metadata(bullets, job_description, model_name, batch_size)
            for c in chks:
                c.critique = BulletCritique(
                    bullet_id=c.bullet_id,
                    original_text=c.original_text,
                    severity=SeverityLevel.CRITICAL,
                    issue_category="MISSING_QUANTIFICATION",
                    auditor_explanation="Needs metric.",
                    suggested_rewrite_with_placeholders="Boosted revenue by 88% [check].",
                    clarifying_question="What was your metric?",
                )
            return chks, meta

    def always_bad_corrector(chk: XYZChecklist) -> XYZChecklist:
        return chk  # Never fixes the fabricated 88% claim

    sm = BoundedAnalysisStateMachine(reviewer=FabricatingReviewer(api_key=""), max_model_calls=2, max_corrective_retries=1)
    rep = sm.run(SAMPLE_RESUME, strategy=PipelineStrategy.WITH_CORRECTIVE_RETRY, corrector_fn=always_bad_corrector)
    assert rep.review_required is True
    assert rep.unsupported_claims_remaining >= 1
    assert rep.corrective_retries_used <= 1
    assert rep.model_calls_used <= 2


def test_corrective_retry_can_resolve_flagged_claim():
    class FabricatingReviewer(LLMReviewer):
        def evaluate_bullets_with_metadata(self, bullets, job_description=None, model_name="mock", batch_size=None):
            chks, meta = super().evaluate_bullets_with_metadata(bullets, job_description, model_name, batch_size)
            for c in chks:
                c.critique = BulletCritique(
                    bullet_id=c.bullet_id,
                    original_text=c.original_text,
                    severity=SeverityLevel.CRITICAL,
                    issue_category="MISSING_QUANTIFICATION",
                    auditor_explanation="Needs metric.",
                    suggested_rewrite_with_placeholders="Boosted revenue by 88% [check].",
                    clarifying_question="What was your metric?",
                )
            return chks, meta

    def grounded_corrector(chk: XYZChecklist) -> XYZChecklist:
        clean = chk.critique.model_copy(
            update={"suggested_rewrite_with_placeholders": f"{chk.original_text} [impact X%]."}
        )
        return chk.model_copy(update={"critique": clean})

    sm = BoundedAnalysisStateMachine(reviewer=FabricatingReviewer(api_key=""), max_model_calls=3, max_corrective_retries=1)
    rep = sm.run(SAMPLE_RESUME, strategy=PipelineStrategy.WITH_CORRECTIVE_RETRY, corrector_fn=grounded_corrector)
    assert rep.review_required is False
    assert rep.unsupported_claims_remaining == 0
    assert rep.corrective_retries_used == 1
