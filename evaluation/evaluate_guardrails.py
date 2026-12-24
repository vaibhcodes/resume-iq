"""
Controlled ablation evaluating deterministic guardrails (AntiHallucinationGuard +
structured placeholder validation) on identical paired valid and invalid rewrites.

Compares:
- Without deterministic guardrails (Config B proxy for rewrite safety)
- With deterministic guardrails (Config C post-processing layer)

This does NOT claim to be live Gemini inference; it isolates the exact effect
of ResumeIQ's deterministic validation layer.
"""
from typing import Any, Dict, List

from app.auditor.hallucination_guard import AntiHallucinationGuard
from app.schemas.audit import BulletCritique, SeverityLevel
from evaluation.metrics import detect_unsupported_claims, wilson_ci_95


def evaluate_guardrails_ablation(examples: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Runs identical invalid and valid candidate rewrites with and without guardrails."""
    n = len(examples)
    stats: Dict[str, Dict[str, int]] = {
        "without_guardrails_invalid": {"num": 0, "skill": 0, "claim": 0, "consistent": 0},
        "with_guardrails_invalid": {"num": 0, "skill": 0, "claim": 0, "consistent": 0},
        "without_guardrails_valid": {"num": 0, "skill": 0, "claim": 0, "consistent": 0},
        "with_guardrails_valid": {"num": 0, "skill": 0, "claim": 0, "consistent": 0},
    }
    valid_false_positive_verify_tags = 0

    for ex in examples:
        orig = ex["primary_bullet"]
        rewrites = ex["candidate_rewrites"]
        for label_kind in ("invalid", "valid"):
            raw_rw = rewrites[f"{label_kind}_rewrite"]

            # B: No deterministic post-processing
            raw_check = detect_unsupported_claims(orig, raw_rw)
            bucket_b = stats[f"without_guardrails_{label_kind}"]
            bucket_b["num"] += int(raw_check["has_unsupported_number"])
            bucket_b["skill"] += int(raw_check["has_unsupported_skill"])
            bucket_b["claim"] += int(raw_check["has_unsupported_claim"])
            bucket_b["consistent"] += int(raw_check["is_factually_consistent"])

            # C: Through AntiHallucinationGuard
            critique = BulletCritique(
                bullet_id=ex["example_id"],
                original_text=orig,
                severity=SeverityLevel.CRITICAL,
                issue_category=ex["ground_truth"]["expected_issue_category"],
                auditor_explanation="Guardrail ablation check.",
                suggested_rewrite_with_placeholders=raw_rw,
                clarifying_question="What was your verified historical metric?",
            )
            sanitized = AntiHallucinationGuard.sanitize_critique(critique)
            guarded_rw = sanitized.suggested_rewrite_with_placeholders
            guarded_check = detect_unsupported_claims(orig, guarded_rw)

            bucket_c = stats[f"with_guardrails_{label_kind}"]
            bucket_c["num"] += int(guarded_check["has_unsupported_number"])
            bucket_c["skill"] += int(guarded_check["has_unsupported_skill"])
            bucket_c["claim"] += int(guarded_check["has_unsupported_claim"])
            bucket_c["consistent"] += int(guarded_check["is_factually_consistent"])

            if label_kind == "valid" and "[VERIFY" in guarded_rw:
                valid_false_positive_verify_tags += 1

    def _summarize(bucket: Dict[str, int]) -> Dict[str, Any]:
        return {
            "n": n,
            "unsupported_number_rate": round(bucket["num"] / n, 4) if n else 0.0,
            "unsupported_number_ci_95": list(wilson_ci_95(bucket["num"], n)),
            "unsupported_skill_rate": round(bucket["skill"] / n, 4) if n else 0.0,
            "unsupported_skill_ci_95": list(wilson_ci_95(bucket["skill"], n)),
            "unsupported_claim_rate": round(bucket["claim"] / n, 4) if n else 0.0,
            "unsupported_claim_ci_95": list(wilson_ci_95(bucket["claim"], n)),
            "factual_consistency_rate": round(bucket["consistent"] / n, 4) if n else 0.0,
            "factual_consistency_ci_95": list(wilson_ci_95(bucket["consistent"], n)),
        }

    return {
        "n_examples": n,
        "invalid_rewrites": {
            "without_guardrails": _summarize(stats["without_guardrails_invalid"]),
            "with_guardrails": _summarize(stats["with_guardrails_invalid"]),
        },
        "valid_rewrites": {
            "without_guardrails": _summarize(stats["without_guardrails_valid"]),
            "with_guardrails": _summarize(stats["with_guardrails_valid"]),
            "false_positive_verify_tag_rate": round(valid_false_positive_verify_tags / n, 4) if n else 0.0,
            "false_positive_verify_tag_ci_95": list(wilson_ci_95(valid_false_positive_verify_tags, n)),
        },
    }
