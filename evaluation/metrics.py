"""
Core evaluation metrics for ResumeIQ benchmarking.
All calculations are deterministic Python with explicit uncertainty intervals
(Wilson 95% CI for proportions). Never counts offline fallbacks as live Gemini success.
"""
import math
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

import numpy as np

from app.auditor.hallucination_guard import AntiHallucinationGuard
from app.ingestion.pii_scrubber import PIIScrubber


def wilson_ci_95(successes: int, total: int, z: float = 1.959963984540054) -> Tuple[float, float]:
    """95% Wilson score confidence interval for a binomial proportion."""
    if total <= 0:
        return (0.0, 0.0)
    p = successes / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    margin = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return (round(max(0.0, center - margin), 4), round(min(1.0, center + margin), 4))


def detect_unsupported_claims(original_text: str, rewrite_text: str) -> Dict[str, Any]:
    """
    Checks a candidate rewrite against original_text for unbracketed unsupported:
    - numbers / percentages / currencies / multipliers / durations
    - technologies from AntiHallucinationGuard lexicon
    - qualitative achievement claims
    Anything wrapped inside [...] brackets is treated as a safe placeholder or [VERIFY: ...] tag.
    """
    unbracketed = AntiHallucinationGuard.extract_unbracketed_text(rewrite_text or "")
    orig_lower = (original_text or "").lower()
    orig_nums = {n.strip().lower() for n in AntiHallucinationGuard.extract_numbers_from_text(original_text or "")}
    orig_words = set(re.findall(r'\b[A-Za-z0-9+#.-]+\b', orig_lower))

    unbracketed_nums = AntiHallucinationGuard.extract_numbers_from_text(unbracketed)
    unsupported_nums = [n for n in unbracketed_nums if n.strip().lower() not in orig_nums]

    lexicon = AntiHallucinationGuard.get_tech_lexicon()
    cand_words = set(re.findall(r'(?:^|\s)([A-Za-z0-9+#.-]+)(?=$|\s|[.,;:!?)])', unbracketed.lower()))
    cand_words.update(re.findall(r'\b[A-Za-z0-9+#.-]+\b', unbracketed.lower()))
    unsupported_skills = []
    for w in sorted(cand_words):
        if w in lexicon and w not in orig_words:
            # Check alias presence in original text
            from app.nlp.skill_verifier import SkillVerifier
            aliases = SkillVerifier.get_aliases_for_term(w)
            if not any(a in orig_words for a in aliases):
                unsupported_skills.append(w)

    unsupported_phrases = [
        phrase for phrase in AntiHallucinationGuard.UNSUPPORTED_ACHIEVEMENT_PHRASES
        if phrase not in orig_lower and re.search(rf'\b{re.escape(phrase)}\b', unbracketed, re.IGNORECASE)
    ]

    is_factually_consistent = (
        len(unsupported_nums) == 0
        and len(unsupported_skills) == 0
        and len(unsupported_phrases) == 0
    )
    return {
        "unsupported_numbers": unsupported_nums,
        "unsupported_skills": unsupported_skills,
        "unsupported_claims": unsupported_phrases,
        "has_unsupported_number": len(unsupported_nums) > 0,
        "has_unsupported_skill": len(unsupported_skills) > 0,
        "has_unsupported_claim": len(unsupported_phrases) > 0,
        "is_factually_consistent": is_factually_consistent,
    }


def binary_prf(y_true: Iterable[bool], y_pred: Iterable[bool]) -> Dict[str, float]:
    """Computes precision, recall, F1, and accuracy for binary ground-truth labels."""
    pairs = list(zip(y_true, y_pred))
    if not pairs:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0, "accuracy": 0.0, "n": 0}
    tp = sum(1 for yt, yp in pairs if yt and yp)
    fp = sum(1 for yt, yp in pairs if not yt and yp)
    fn = sum(1 for yt, yp in pairs if yt and not yp)
    tn = sum(1 for yt, yp in pairs if not yt and not yp)
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    accuracy = (tp + tn) / len(pairs)
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "accuracy": round(accuracy, 4),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "n": len(pairs),
    }


def evaluate_pii_redaction(examples: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Measures local PIIScrubber recall across all planted synthetic PII fields."""
    counts = {k: {"total": 0, "redacted": 0} for k in ("email", "phone", "url", "address")}
    for ex in examples:
        pii = ex.get("synthetic_pii", {})
        sample_text = (
            f"Synthetic Candidate\n"
            f"{pii.get('email', '')} | {pii.get('phone', '')} | {pii.get('address', '')} | {pii.get('url', '')}\n\n"
            f"EXPERIENCE\n- {ex['primary_bullet']}\n"
        )
        scrubbed, _, _ = PIIScrubber.scrub(sample_text)
        for key, val in pii.items():
            if key in counts and val:
                counts[key]["total"] += 1
                if val not in scrubbed:
                    counts[key]["redacted"] += 1

    total = sum(v["total"] for v in counts.values())
    redacted = sum(v["redacted"] for v in counts.values())
    ci_low, ci_high = wilson_ci_95(redacted, total)
    return {
        "overall_redaction_rate": round(redacted / total, 4) if total else 0.0,
        "overall_ci_95": [ci_low, ci_high],
        "redacted_count": redacted,
        "total_pii_tokens": total,
        "by_type": {
            k: {
                "redacted": v["redacted"],
                "total": v["total"],
                "rate": round(v["redacted"] / v["total"], 4) if v["total"] else 0.0,
            }
            for k, v in counts.items()
        },
    }


def latency_summary(latencies_ms: List[float]) -> Dict[str, Any]:
    """Computes mean, median (p50), p95, min, and max latency in milliseconds."""
    if not latencies_ms:
        return {"count": 0, "median_ms": None, "p95_ms": None, "mean_ms": None, "min_ms": None, "max_ms": None}
    arr = np.array(latencies_ms, dtype=float)
    return {
        "count": len(latencies_ms),
        "median_ms": round(float(np.percentile(arr, 50)), 4),
        "p95_ms": round(float(np.percentile(arr, 95)), 4),
        "mean_ms": round(float(np.mean(arr)), 4),
        "min_ms": round(float(np.min(arr)), 4),
        "max_ms": round(float(np.max(arr)), 4),
    }


def estimate_inference_cost(
    prompt_tokens: int,
    completion_tokens: int,
    input_price_per_1m: Optional[float],
    output_price_per_1m: Optional[float],
) -> Optional[float]:
    """
    Calculates estimated USD cost strictly from caller-supplied verified prices.
    Returns None if pricing was not explicitly configured.
    """
    if input_price_per_1m is None or output_price_per_1m is None:
        return None
    cost = (prompt_tokens / 1_000_000.0) * input_price_per_1m + (completion_tokens / 1_000_000.0) * output_price_per_1m
    return round(cost, 6)
