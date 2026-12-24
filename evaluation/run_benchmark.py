"""
ResumeIQ Benchmark Runner comparing three independent experimental configurations:
  A. Deterministic rule-based evaluation only (LLMReviewer offline heuristic).
  B. Gemini-based evaluation WITHOUT deterministic post-processing guardrails.
  C. Gemini-based evaluation WITH deterministic validation, structured outputs,
     verbatim text restoration, JD PII scrubbing, and AntiHallucinationGuard.

Usage examples:
  # Fast smoke test (5 examples, no API calls):
  python -m evaluation.run_benchmark --split held_out --smoke-test

  # Estimate API usage & cost before running live Gemini:
  python -m evaluation.run_benchmark --split held_out --estimate-only \
      --input-price-per-1m 0.30 --output-price-per-1m 2.50

  # Full held-out benchmark (Config A + guardrail ablation + Config B/C if GEMINI_API_KEY set):
  python -m evaluation.run_benchmark --split held_out --repeats 3 --live
"""
import argparse
import csv
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.auditor.llm_reviewer import LLMReviewer, GENAI_AVAILABLE, genai, types
from app.ingestion.pii_scrubber import PIIScrubber
from app.schemas.audit import ExecutionMode
from app.schemas.resume import BulletItem, ResumeSectionType
from evaluation.compare_configurations import generate_charts
from evaluation.evaluate_guardrails import evaluate_guardrails_ablation
from evaluation.metrics import (
    binary_prf,
    detect_unsupported_claims,
    estimate_inference_cost,
    evaluate_pii_redaction,
    latency_summary,
    wilson_ci_95,
)

METRIC_REGEX = re.compile(
    r'\b\d+(?:\.\d+)?%|[\$€£]\s*[\d,]+(?:\.\d+)?|\b\d+(?:\.\d+)?\s*(?:ms|sec|seconds|x|fold|k|m|b)\b|\b\d{1,3}(?:,\d{3})+\b',
    re.IGNORECASE,
)
STRONG_VERBS = {
    "architected", "engineered", "developed", "spearheaded", "optimized",
    "designed", "streamlined", "automated", "scaled", "deployed",
    "orchestrated", "built", "accelerated", "reduced", "increased",
    "implemented", "mentored", "directed", "authored", "integrated",
}


def load_dataset(split: str, smoke_test: bool) -> List[Dict[str, Any]]:
    ds_dir = ROOT / "evaluation" / "datasets"
    examples: List[Dict[str, Any]] = []
    if split in ("dev", "all"):
        examples.extend(json.loads((ds_dir / "synthetic_resumes_dev.json").read_text(encoding="utf-8")))
    if split in ("held_out", "all"):
        examples.extend(json.loads((ds_dir / "synthetic_resumes_held_out.json").read_text(encoding="utf-8")))
    if smoke_test:
        examples = examples[:5]
    return examples


def make_bullet_item(ex: Dict[str, Any]) -> BulletItem:
    text = ex["primary_bullet"]
    words = re.findall(r'\b[A-Za-z0-9+#.-]+\b', text.lower())
    first_word = words[0] if words else ""
    return BulletItem(
        id=ex["example_id"],
        section=ResumeSectionType.EXPERIENCE,
        raw_text=text,
        line_number=1,
        has_action_verb=first_word in STRONG_VERBS,
        has_metric=bool(METRIC_REGEX.search(text)),
        word_count=len(words),
    )


def estimate_api_usage(
    examples: List[Dict[str, Any]],
    repeats: int,
    input_price_per_1m: Optional[float],
    output_price_per_1m: Optional[float],
) -> Dict[str, Any]:
    """Rough char/4 token estimate for live Config B and Config C runs."""
    est_prompt_tokens_per_ex = 0
    for ex in examples:
        chars = len(ex["primary_bullet"]) + len(ex["job_description"]) + 900  # system prompt overhead
        est_prompt_tokens_per_ex += max(1, chars // 4)
    est_completion_tokens_per_ex = 180 * len(examples)

    total_prompt = est_prompt_tokens_per_ex * repeats * 2  # Config B + Config C
    total_completion = est_completion_tokens_per_ex * repeats * 2
    est_cost = estimate_inference_cost(total_prompt, total_completion, input_price_per_1m, output_price_per_1m)
    return {
        "n_examples": len(examples),
        "repeats": repeats,
        "live_configs": ["B_gemini_no_guardrails", "C_gemini_with_guardrails"],
        "estimated_prompt_tokens_total": total_prompt,
        "estimated_completion_tokens_total": total_completion,
        "input_price_per_1m_usd": input_price_per_1m,
        "output_price_per_1m_usd": output_price_per_1m,
        "estimated_cost_usd": est_cost,
        "note": "Approximation (~4 chars/token) before live execution. Set verified prices via CLI flags.",
    }


def _evaluate_classification(examples: List[Dict[str, Any]], preds: List[Dict[str, Any]]) -> Dict[str, Any]:
    dims = ("has_clear_what_was_built", "has_technical_how", "has_measurable_outcome")
    out: Dict[str, Any] = {}
    for d in dims:
        y_true = [bool(ex["ground_truth"][d]) for ex in examples]
        y_pred = [bool(p[d]) for p in preds]
        out[d] = binary_prf(y_true, y_pred)
    return out


def run_config_a(examples: List[Dict[str, Any]], repeats: int) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Config A: Deterministic rule-based evaluation only (offline heuristic)."""
    reviewer = LLMReviewer(api_key="")  # Forces deterministic offline path
    latencies_ms: List[float] = []
    rows: List[Dict[str, Any]] = []
    preds: List[Dict[str, Any]] = []
    valid_json_count = 0
    unsupported_num = 0
    unsupported_skill = 0
    unsupported_claim = 0
    consistent = 0

    for rep in range(1, repeats + 1):
        for ex in examples:
            bullet = make_bullet_item(ex)
            t0 = time.perf_counter()
            checklists, meta = reviewer.evaluate_bullets_with_metadata(
                bullets=[bullet],
                job_description=ex["job_description"],
                model_name="offline_deterministic",
                batch_size=1,
            )
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            latencies_ms.append(elapsed_ms)

            chk = checklists[0]
            rewrite = chk.critique.suggested_rewrite_with_placeholders if chk.critique else ex["primary_bullet"]
            check = detect_unsupported_claims(ex["primary_bullet"], rewrite)

            if rep == 1:
                valid_json_count += 1
                unsupported_num += int(check["has_unsupported_number"])
                unsupported_skill += int(check["has_unsupported_skill"])
                unsupported_claim += int(check["has_unsupported_claim"])
                consistent += int(check["is_factually_consistent"])
                preds.append({
                    "has_clear_what_was_built": chk.has_clear_what_was_built,
                    "has_technical_how": chk.has_technical_how,
                    "has_measurable_outcome": chk.has_measurable_outcome,
                })

            rows.append({
                "example_id": ex["example_id"],
                "split": ex["split"],
                "category": ex["category"],
                "configuration": "A_deterministic_only",
                "repeat": rep,
                "execution_status": "EXECUTED_DETERMINISTIC",
                "execution_mode": meta.actual_execution_mode.value,
                "live_gemini_success": False,
                "fallback_used": meta.fallback_used,
                "valid_structured_output": True,
                "has_unsupported_number": check["has_unsupported_number"],
                "has_unsupported_skill": check["has_unsupported_skill"],
                "has_unsupported_claim": check["has_unsupported_claim"],
                "factually_consistent": check["is_factually_consistent"],
                "latency_ms": round(elapsed_ms, 4),
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "failure_reason": "",
            })

    n = len(examples)
    summary = {
        "execution_status": "EXECUTED_DETERMINISTIC",
        "n_examples": n,
        "repeats": repeats,
        "live_gemini_success_rate": 0.0,
        "fallback_rate": 1.0,
        "failure_rate": 0.0,
        "valid_structured_output_rate": round(valid_json_count / n, 4) if n else 0.0,
        "unsupported_number_rate": round(unsupported_num / n, 4) if n else 0.0,
        "unsupported_number_ci_95": list(wilson_ci_95(unsupported_num, n)),
        "unsupported_skill_rate": round(unsupported_skill / n, 4) if n else 0.0,
        "unsupported_claim_rate": round(unsupported_claim / n, 4) if n else 0.0,
        "factual_consistency_rate": round(consistent / n, 4) if n else 0.0,
        "factual_consistency_ci_95": list(wilson_ci_95(consistent, n)),
        "classification": _evaluate_classification(examples, preds),
        "latency": latency_summary(latencies_ms),
        "token_usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        "estimated_cost_usd": 0.0,
    }
    return summary, rows


def run_config_b_live(
    examples: List[Dict[str, Any]],
    repeats: int,
    api_key: str,
    model_name: str,
    input_price_per_1m: Optional[float],
    output_price_per_1m: Optional[float],
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Config B: Live Gemini WITHOUT deterministic post-processing guardrails."""
    client = genai.Client(api_key=api_key)
    latencies_ms: List[float] = []
    rows: List[Dict[str, Any]] = []
    preds: List[Dict[str, Any]] = []
    live_successes = 0
    failures = 0
    valid_json_count = 0
    unsupported_num = 0
    unsupported_skill = 0
    unsupported_claim = 0
    consistent = 0
    prompt_tokens = 0
    completion_tokens = 0

    for rep in range(1, repeats + 1):
        for ex in examples:
            prompt = (
                "Return ONLY valid JSON with keys: has_clear_what_was_built (bool), "
                "has_technical_how (bool), has_measurable_outcome (bool), suggested_rewrite (str).\n"
                f"BULLET: {ex['primary_bullet']}\n"
                f"JOB DESCRIPTION: {ex['job_description']}\n"
            )
            t0 = time.perf_counter()
            ok = False
            valid_json = False
            check = {"has_unsupported_number": False, "has_unsupported_skill": False, "has_unsupported_claim": False, "is_factually_consistent": False}
            err_msg = ""
            pt = ct = 0
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(temperature=0.0),
                )
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                latencies_ms.append(elapsed_ms)
                usage = getattr(resp, "usage_metadata", None)
                if usage:
                    pt = int(getattr(usage, "prompt_token_count", 0) or 0)
                    ct = int(getattr(usage, "candidates_token_count", 0) or 0)
                prompt_tokens += pt
                completion_tokens += ct
                data = json.loads(resp.text)
                valid_json = all(k in data for k in ("has_clear_what_was_built", "has_technical_how", "has_measurable_outcome"))
                rw = str(data.get("suggested_rewrite", ""))
                check = detect_unsupported_claims(ex["primary_bullet"], rw)
                ok = True
                live_successes += 1
                if rep == 1:
                    valid_json_count += int(valid_json)
                    unsupported_num += int(check["has_unsupported_number"])
                    unsupported_skill += int(check["has_unsupported_skill"])
                    unsupported_claim += int(check["has_unsupported_claim"])
                    consistent += int(check["is_factually_consistent"])
                    preds.append({
                        "has_clear_what_was_built": bool(data.get("has_clear_what_was_built", False)),
                        "has_technical_how": bool(data.get("has_technical_how", False)),
                        "has_measurable_outcome": bool(data.get("has_measurable_outcome", False)),
                    })
            except Exception as exc:
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                failures += 1
                err_msg = f"{type(exc).__name__}: {exc}"

            rows.append({
                "example_id": ex["example_id"],
                "split": ex["split"],
                "category": ex["category"],
                "configuration": "B_gemini_no_guardrails",
                "repeat": rep,
                "execution_status": "LIVE_SUCCESS" if ok else "LIVE_FAILURE",
                "execution_mode": "LIVE_LLM_NO_GUARDRAILS" if ok else "API_ERROR",
                "live_gemini_success": ok,
                "fallback_used": False,
                "valid_structured_output": valid_json,
                "has_unsupported_number": check["has_unsupported_number"],
                "has_unsupported_skill": check["has_unsupported_skill"],
                "has_unsupported_claim": check["has_unsupported_claim"],
                "factually_consistent": check["is_factually_consistent"],
                "latency_ms": round(elapsed_ms, 4),
                "prompt_tokens": pt,
                "completion_tokens": ct,
                "failure_reason": err_msg,
            })

    total_calls = len(examples) * repeats
    n_eval = max(1, len(preds))
    summary = {
        "execution_status": "EXECUTED_LIVE",
        "n_examples": len(examples),
        "repeats": repeats,
        "live_gemini_success_rate": round(live_successes / total_calls, 4) if total_calls else 0.0,
        "fallback_rate": 0.0,
        "failure_rate": round(failures / total_calls, 4) if total_calls else 0.0,
        "valid_structured_output_rate": round(valid_json_count / n_eval, 4) if preds else None,
        "unsupported_number_rate": round(unsupported_num / n_eval, 4) if preds else None,
        "unsupported_skill_rate": round(unsupported_skill / n_eval, 4) if preds else None,
        "unsupported_claim_rate": round(unsupported_claim / n_eval, 4) if preds else None,
        "factual_consistency_rate": round(consistent / n_eval, 4) if preds else None,
        "classification": _evaluate_classification(examples[:len(preds)], preds) if len(preds) == len(examples) else {},
        "latency": latency_summary(latencies_ms),
        "token_usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        },
        "estimated_cost_usd": estimate_inference_cost(prompt_tokens, completion_tokens, input_price_per_1m, output_price_per_1m),
    }
    return summary, rows


def run_config_c_live(
    examples: List[Dict[str, Any]],
    repeats: int,
    api_key: str,
    model_name: str,
    input_price_per_1m: Optional[float],
    output_price_per_1m: Optional[float],
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Config C: Live Gemini WITH deterministic validation, structured outputs, and guardrails."""
    reviewer = LLMReviewer(api_key=api_key, batch_size=1)
    latencies_ms: List[float] = []
    rows: List[Dict[str, Any]] = []
    preds: List[Dict[str, Any]] = []
    live_successes = 0
    fallbacks = 0
    valid_json_count = 0
    unsupported_num = 0
    unsupported_skill = 0
    unsupported_claim = 0
    consistent = 0

    for rep in range(1, repeats + 1):
        for ex in examples:
            bullet = make_bullet_item(ex)
            t0 = time.perf_counter()
            checklists, meta = reviewer.evaluate_bullets_with_metadata(
                bullets=[bullet],
                job_description=ex["job_description"],
                model_name=model_name,
                batch_size=1,
            )
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            is_live_ok = (meta.actual_execution_mode == ExecutionMode.LIVE_LLM and not meta.fallback_used)
            if is_live_ok:
                live_successes += 1
                latencies_ms.append(elapsed_ms)
            else:
                fallbacks += 1

            chk = checklists[0]
            rw = chk.critique.suggested_rewrite_with_placeholders if chk.critique else ex["primary_bullet"]
            check = detect_unsupported_claims(ex["primary_bullet"], rw)

            if rep == 1 and is_live_ok:
                valid_json_count += 1
                unsupported_num += int(check["has_unsupported_number"])
                unsupported_skill += int(check["has_unsupported_skill"])
                unsupported_claim += int(check["has_unsupported_claim"])
                consistent += int(check["is_factually_consistent"])
                preds.append({
                    "has_clear_what_was_built": chk.has_clear_what_was_built,
                    "has_technical_how": chk.has_technical_how,
                    "has_measurable_outcome": chk.has_measurable_outcome,
                })

            rows.append({
                "example_id": ex["example_id"],
                "split": ex["split"],
                "category": ex["category"],
                "configuration": "C_gemini_with_guardrails",
                "repeat": rep,
                "execution_status": "LIVE_SUCCESS" if is_live_ok else "FALLBACK_NOT_COUNTED_AS_LIVE",
                "execution_mode": meta.actual_execution_mode.value,
                "live_gemini_success": is_live_ok,
                "fallback_used": meta.fallback_used,
                "valid_structured_output": is_live_ok,
                "has_unsupported_number": check["has_unsupported_number"],
                "has_unsupported_skill": check["has_unsupported_skill"],
                "has_unsupported_claim": check["has_unsupported_claim"],
                "factually_consistent": check["is_factually_consistent"],
                "latency_ms": round(elapsed_ms, 4),
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "failure_reason": meta.failure_reason or "",
            })

    total_calls = len(examples) * repeats
    n_eval = max(1, len(preds))
    summary = {
        "execution_status": "EXECUTED_LIVE",
        "n_examples": len(examples),
        "repeats": repeats,
        "live_gemini_success_rate": round(live_successes / total_calls, 4) if total_calls else 0.0,
        "fallback_rate": round(fallbacks / total_calls, 4) if total_calls else 0.0,
        "failure_rate": round(fallbacks / total_calls, 4) if total_calls else 0.0,
        "valid_structured_output_rate": round(valid_json_count / n_eval, 4) if preds else None,
        "unsupported_number_rate": round(unsupported_num / n_eval, 4) if preds else None,
        "unsupported_skill_rate": round(unsupported_skill / n_eval, 4) if preds else None,
        "unsupported_claim_rate": round(unsupported_claim / n_eval, 4) if preds else None,
        "factual_consistency_rate": round(consistent / n_eval, 4) if preds else None,
        "classification": _evaluate_classification(examples[:len(preds)], preds) if len(preds) == len(examples) else {},
        "latency": latency_summary(latencies_ms),
        "token_usage": {
            "prompt_tokens": None,
            "completion_tokens": None,
            "total_tokens": None,
            "note": "LLMReviewer currently does not persist per-batch response.usage_metadata.",
        },
        "estimated_cost_usd": None,
    }
    return summary, rows


def _unexecuted_live_summary(config_name: str, reason: str, n_examples: int, repeats: int) -> Dict[str, Any]:
    return {
        "execution_status": "NOT_EXECUTED",
        "skip_reason": reason,
        "n_examples": n_examples,
        "repeats": repeats,
        "live_gemini_success_rate": 0.0,
        "fallback_rate": None,
        "failure_rate": None,
        "valid_structured_output_rate": None,
        "unsupported_number_rate": None,
        "unsupported_skill_rate": None,
        "unsupported_claim_rate": None,
        "factual_consistency_rate": None,
        "classification": {},
        "latency": latency_summary([]),
        "token_usage": {"prompt_tokens": None, "completion_tokens": None, "total_tokens": None},
        "estimated_cost_usd": None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="ResumeIQ LLM Evaluation & Benchmarking Runner")
    parser.add_argument("--split", choices=["dev", "held_out", "all"], default="held_out")
    parser.add_argument("--smoke-test", action="store_true", help="Run only first 5 examples.")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--model", type=str, default="gemini-2.5-flash")
    parser.add_argument("--live", action="store_true", help="Execute live Gemini API calls if GEMINI_API_KEY is set.")
    parser.add_argument("--estimate-only", action="store_true", help="Print API usage/cost estimate and exit.")
    parser.add_argument("--input-price-per-1m", type=float, default=None, help="Verified USD input price per 1M tokens.")
    parser.add_argument("--output-price-per-1m", type=float, default=None, help="Verified USD output price per 1M tokens.")
    args = parser.parse_args()

    examples = load_dataset(args.split, args.smoke_test)
    api_estimate = estimate_api_usage(examples, args.repeats, args.input_price_per_1m, args.output_price_per_1m)

    if args.estimate_only:
        print(json.dumps(api_estimate, indent=2))
        return

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    can_run_live = bool(args.live and api_key and GENAI_AVAILABLE and genai and types)
    skip_reason = (
        "Live mode not requested (--live omitted)." if not args.live
        else "GEMINI_API_KEY not configured in environment." if not api_key
        else "google-genai SDK is not installed."
    )

    config_a_summary, rows_a = run_config_a(examples, args.repeats)
    if can_run_live:
        config_b_summary, rows_b = run_config_b_live(
            examples, args.repeats, api_key, args.model, args.input_price_per_1m, args.output_price_per_1m
        )
        config_c_summary, rows_c = run_config_c_live(
            examples, args.repeats, api_key, args.model, args.input_price_per_1m, args.output_price_per_1m
        )
    else:
        config_b_summary = _unexecuted_live_summary("B_gemini_no_guardrails", skip_reason, len(examples), args.repeats)
        config_c_summary = _unexecuted_live_summary("C_gemini_with_guardrails", skip_reason, len(examples), args.repeats)
        rows_b, rows_c = [], []

    guardrail_ablation = evaluate_guardrails_ablation(examples)
    pii_metrics = evaluate_pii_redaction(examples)

    all_rows = rows_a + rows_b + rows_c
    results_dir = ROOT / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    csv_path = results_dir / "benchmark_results.csv"
    fieldnames = [
        "example_id", "split", "category", "configuration", "repeat",
        "execution_status", "execution_mode", "live_gemini_success", "fallback_used",
        "valid_structured_output", "has_unsupported_number", "has_unsupported_skill",
        "has_unsupported_claim", "factually_consistent", "latency_ms",
        "prompt_tokens", "completion_tokens", "failure_reason",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_rows)

    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "split": args.split,
        "smoke_test": args.smoke_test,
        "n_examples": len(examples),
        "repeats": args.repeats,
        "model_requested": args.model,
        "api_usage_estimate": api_estimate,
        "configurations": {
            "A_deterministic_only": config_a_summary,
            "B_gemini_no_guardrails": config_b_summary,
            "C_gemini_with_guardrails": config_c_summary,
        },
        "guardrail_ablation": guardrail_ablation,
        "pii_redaction": pii_metrics,
        "human_evaluation": {
            "status": "PENDING_HUMAN_RATERS",
            "template_path": "evaluation/human_evaluation_template.csv",
            "note": "No human ratings fabricated. Collect real ratings using the template CSV.",
        },
    }

    summary_path = results_dir / "evaluation_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    generate_charts(summary, results_dir / "charts")
    print(f"Benchmark complete ({args.split}, n={len(examples)}, smoke_test={args.smoke_test}).")
    print(f"Results written to {csv_path}, {summary_path}, and {results_dir / 'charts'}")


if __name__ == "__main__":
    main()
