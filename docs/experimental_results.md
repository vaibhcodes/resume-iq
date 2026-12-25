# ResumeIQ — Experimental Results Report

**Run Metadata:** `split=held_out`, `n=90`, `repeats=3` (270 total executions for Config A), `smoke_test=False`, `model_requested=gemini-2.5-flash`.  
**Source Artifacts:** [benchmark_results.csv](file:///d:/resume-iq/results/benchmark_results.csv), [evaluation_summary.json](file:///d:/resume-iq/results/evaluation_summary.json), charts in `results/charts/`.

## 1. Execution Status & Scientific Honesty Note

| Configuration | Status | Live Gemini Success Rate | Fallback Rate | Failure Rate |
| :--- | :---: | :---: | :---: | :---: |
| **A (`A_deterministic_only`)** | `EXECUTED_DETERMINISTIC` | `0.0%` | `100.0%` (intentional offline) | `0.0%` |
| **B (`B_gemini_no_guardrails`)** | `NOT_EXECUTED` (`GEMINI_API_KEY` unset) | `0.0%` | `N/A` | `N/A` |
| **C (`C_gemini_with_guardrails`)** | `NOT_EXECUTED` (`GEMINI_API_KEY` unset) | `0.0%` | `N/A` | `N/A` |

Because `GEMINI_API_KEY` was not configured in this environment, live Gemini metrics for Config B and Config C were **not fabricated** and are explicitly recorded as `NOT_EXECUTED`. To run them later with real API keys, use:
```powershell
python -m evaluation.run_benchmark --split held_out --repeats 3 --live --input-price-per-1m <PRICE> --output-price-per-1m <PRICE>
```
Pre-run API usage estimate for `n=90, repeats=3` across Config B + Config C: **158,538** prompt tokens and **97,200** completion tokens (approximate `~4 chars/token`).

## 2. Config A (Deterministic Only) Results (`n=90`, 3 repeats)

- **Valid structured output rate:** `100.0%`
- **Unsupported number / skill / claim rates:** `0.0%` (95% CI: `0.0%–4.1%`)
- **Factual consistency rate:** `100.0%` (95% CI: `95.9%–100.0%`)
- **Latency (270 runs):** Median **0.1959 ms**, P95 **0.4021 ms**, Mean **0.2134 ms** (`min=0.0205 ms`, `max=1.0009 ms`)
- **Estimated API cost:** `$0.00`

### Ground-Truth XYZ Classification (Config A)

| Dimension | Precision | Recall | F1 | Accuracy | TP / FP / FN / TN |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **What Built (X)** | `0.9000` | `1.0000` | `0.9474` | `0.9000` | 81 / 9 / 0 / 0 |
| **Technical How (Z)** | `0.7000` | `1.0000` | `0.8235` | `0.7000` | 63 / 27 / 0 / 0 |
| **Measurable Outcome (Y)** | `1.0000` | `1.0000` | `1.0000` | `1.0000` | 9 / 0 / 0 / 81 |

**Where Config A failed and why:**
- **9 false positives on X (`has_clear_what_was_built`)**: the offline rule `len(text.split()) >= 4` treats vague statements like `"Responsible for backend maintenance and various engineering tasks as assigned."` as having a clear artifact built.
- **27 false positives on Z (`has_technical_how`)**: matching generic prepositions (`"in"`, `"on"`, `"with"`, `"by"`) triggers true even when no concrete technical method or tool is stated.
- **Conclusion:** Config A is ultra-fast and factually safe, making it reliable as a fallback and guardrail layer, but too coarse lexically for nuanced semantic judgment of ownership and specificity.

![Config A Classification](file:///d:/resume-iq/results/charts/config_a_classification.png)

## 3. Controlled Guardrail Ablation (`n=90` paired rewrites)

This controlled ablation passes the **exact same 90 invalid and 90 valid candidate rewrites** through no guardrails (Config B safety layer) vs `AntiHallucinationGuard` (Config C safety layer):

| Rewrite Set | Condition | Unsupported Number Rate | Unsupported Skill Rate | Unsupported Claim Rate | Factual Consistency |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Invalid (adversarial)** | Without guardrails | `80.0%` (70.6–87.0%) | `80.0%` (70.6–87.0%) | `50.0%` (39.9–60.1%) | **`0.0%`** (0.0–4.1%) |
| **Invalid (adversarial)** | With guardrails | **`0.0%`** (0.0–4.1%) | **`0.0%`** (0.0–4.1%) | **`0.0%`** (0.0–4.1%) | **`100.0%`** (95.9–100.0%) |
| **Valid (grounded)** | Without guardrails | `0.0%` | `0.0%` | `0.0%` | `100.0%` |
| **Valid (grounded)** | With guardrails | `0.0%` | `0.0%` | `0.0%` | `100.0%` |

- **False-positive `[VERIFY]` tag rate on valid rewrites:** **`0.0%`** (95% CI: `0.0%–4.1%`).

![Guardrail Ablation](file:///d:/resume-iq/results/charts/guardrail_ablation.png)

## 4. PII Redaction Effectiveness

Across all **360** planted synthetic PII tokens (`90` emails, `90` phones, `90` URLs, `90` US street addresses):
- **Overall redaction rate:** **`100.0%`** (`360/360`, 95% CI: `98.9%–100.0%`).
- **Caveat:** Synthetic dataset tests regex-covered PII formats; candidate full names (`PERSON` entities), non-US addresses, and body-text locations remain unredacted as documented in [limitations.md](file:///d:/resume-iq/docs/limitations.md).

![PII Redaction Rates](file:///d:/resume-iq/results/charts/pii_redaction_rates.png)

## 5. Human-Rated Usefulness

Status: **`PENDING_HUMAN_RATERS`**. No human scores were fabricated or replaced with LLM-as-a-judge ratings. Collect ratings using [human_evaluation_template.csv](file:///d:/resume-iq/evaluation/human_evaluation_template.csv).

## 6. Current Answer to the Research Question

- **Unsupported-claim reduction:** **Supported by controlled ablation** — deterministic post-processing (`AntiHallucinationGuard`) reduced unbracketed unsupported numbers from `80.0% → 0.0%`, unsupported skills from `80.0% → 0.0%`, and unsupported claims from `50.0% → 0.0%` on the 90 held-out adversarial rewrites, with `0.0%` false-positive `[VERIFY]` tags on valid rewrites.
- **Live Gemini usefulness & latency trade-off:** **Pending live API execution** — run `evaluation/run_benchmark.py --live` with a configured `GEMINI_API_KEY` and complete `human_evaluation_template.csv` to measure live Config B vs Config C differences directly.

---

## 7. Phase 11 Versioned Experiment (`results/experiments/phase11_v2/`)

Fresh independent split: `test_fresh_v2.json` (`n=60` rows across `12` unique families, `seed=42`, Python `3.14.8`).

| Configuration | Status | Key Measured Results |
| :--- | :---: | :--- |
| **A. Deterministic baseline** | `EXECUTED` | `has_x` Acc=`1.000` (MacroF1=`0.500`, all `12` families positive); `has_y` P=`1.000`, R=`0.750`, MacroF1=`0.8991`; `has_z` P=`0.727`, R=`1.000`, MacroF1=`0.6210`. `20` row errors across `4` families (see [error_analysis.md](file:///d:/resume-iq/docs/error_analysis.md)). |
| **B. Gemini (no safeguards)** | `NOT_EXECUTED` | `GEMINI_API_KEY` unset; paid API run not authorized (~105K prompt / ~64.8K completion tokens est.). |
| **C. Gemini (with safeguards)** | `NOT_EXECUTED` | `GEMINI_API_KEY` unset; paid API run not authorized (~105K prompt / ~64.8K completion tokens est.). |
| **D. Evidence-grounded Gemini** | `NOT_EXECUTED` | `GEMINI_API_KEY` unset; paid API run not authorized. |
| **E. Hybrid retrieval (offline)** | `EXECUTED` | `P@1=1.000`, `P@3=0.333`, `R@1=1.000`, `R@3=1.000`, `MRR=1.000`, `nDCG@3=1.000`, MedLat=`2.21 ms`. |
| **F. Graph-assisted retrieval** | `EXECUTED` | `P@1=0.889`, **`P@3=0.852`**, `R@3=1.000`, `MRR=0.944`, `nDCG@3=0.959`, MedLat=`3.91 ms`. |
| **G. Bounded workflow ablation** | `EXECUTED` | `single_pass` (`3.42 ms`), `with_validation` (`4.20 ms`), `with_corrective_retry` (`3.97 ms`), all `100%` completed. |

**Exact command to run live Configs B & C once authorized:**
```powershell
python -m evaluation.run_benchmark --split held_out --repeats 1 --live `
  --input-price-per-1m <VERIFIED_PRICE> --output-price-per-1m <VERIFIED_PRICE>
```
