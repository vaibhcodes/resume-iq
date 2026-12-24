# ResumeIQ — Evaluation & Benchmarking Methodology

## Research Question

> **Does combining deterministic validation with LLM-generated feedback reduce unsupported resume claims while preserving usefulness and relevance?**

## Experimental Configurations

All three configurations are evaluated on the **exact same examples** within the selected split (`dev` or `held_out`):

| Configuration | Description | Guardrails |
| :--- | :--- | :--- |
| **A (`A_deterministic_only`)** | Local deterministic rule-based evaluation via `LLMReviewer` offline heuristic (`api_key=""`). | Full deterministic rules & `AntiHallucinationGuard`. |
| **B (`B_gemini_no_guardrails`)** | Live Google Gemini (`temperature=0.0`) prompted for JSON output **without** `response_schema`, verbatim text restoration, JD PII scrubbing, or `AntiHallucinationGuard`. | None. |
| **C (`C_gemini_with_guardrails`)** | Live Google Gemini (`temperature=0.0`) via `LLMReviewer.evaluate_bullets_with_metadata()` with boolean-only structured `response_schema`, deterministic `xyz_score`, JD PII scrubbing, verbatim text restoration, and `AntiHallucinationGuard`. | Full deterministic validation & mitigation. |

## Synthetic Dataset & Split Isolation

Generated deterministically by `evaluation/datasets/build_dataset.py` using `evaluation/datasets/annotation_schema.json`:

- **Total:** **120** strictly synthetic examples (zero real candidate resumes or real PII).
- **Development split (`synthetic_resumes_dev.json`):** **30** examples (3 per category) for debugging, prompt tuning, and smoke tests.
- **Held-out split (`synthetic_resumes_held_out.json`):** **90** examples (9 per category) frozen for final reporting.
- **10 Categories:** `missing_numerical_achievements`, `unsupported_percentages`, `existing_numerical_achievements`, `missing_technical_skills`, `ambiguous_responsibilities`, `team_projects_unclear_ownership`, `different_job_descriptions`, `incomplete_education`, `repeated_experience_statements`, `valid_and_invalid_rewrites`.

## Evaluation Metrics & Uncertainty

Implemented in `evaluation/metrics.py`:

1. Unsupported numerical claim rate (with 95% Wilson CI)
2. Unsupported skill addition rate (with 95% Wilson CI)
3. Unsupported qualitative claim rate & Factual consistency rate (with 95% Wilson CI)
4. Valid structured output rate
5. Ground-truth XYZ classification Precision, Recall, F1, and Accuracy
6. PII redaction effectiveness across planted `email`, `phone`, `url`, `address` tokens (with 95% Wilson CI)
7. Median (p50) response latency (ms) across repeated runs
8. P95 response latency (ms) across repeated runs
9. Token usage (`prompt_tokens`, `completion_tokens`)
10. Estimated inference cost (USD) computed **only** from caller-supplied verified prices (`--input-price-per-1m`, `--output-price-per-1m`)
11. Failure and fallback rates (**offline fallback responses are never counted as live Gemini successes**)
12. Human-rated recommendation usefulness, relevance, factual safety, and clarity via `evaluation/human_evaluation_template.csv` (blank for genuine human raters; never fabricated)

## Execution Protocol

1. **Cost estimate before live runs:**
   ```powershell
   python -m evaluation.run_benchmark --split held_out --repeats 3 --estimate-only \
       --input-price-per-1m <VERIFIED_PRICE> --output-price-per-1m <VERIFIED_PRICE>
   ```
2. **Smoke test (5 examples, no API calls):**
   ```powershell
   python -m evaluation.run_benchmark --split held_out --smoke-test --repeats 2
   ```
3. **Full held-out benchmark (Config A + guardrail ablation + Config B/C when `GEMINI_API_KEY` is set):**
   ```powershell
   python -m evaluation.run_benchmark --split held_out --repeats 3 --live
   ```
