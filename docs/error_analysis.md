# ResumeIQ — Phase 11 Error Analysis (`test_fresh_v2`, `n=60`)

Source: [experiment_summary.json](file:///d:/resume-iq/results/experiments/phase11_v2/experiment_summary.json) (`12` unique families, `seed=42`).  
*Note: Each family has `5` probe variants, so `5` row errors correspond to `1` underlying bullet failure mode — repeated variants are NOT counted as independent samples.*

## Actual Config A (Deterministic Baseline) Errors (`20` row errors across `4` underlying families)

### 1. `has_z` False Positives (`15` rows / `3` families)
- **Example (`V2_TEST_FRESH_001`):** `"Worked on customer churn machine learning project."`
  - **Root cause:** Offline heuristic checks `any(k in text.lower() for k in ("using", "with", "via", "by", "in", "through", "on"))`. `"on"` matches the passive phrase `"worked on"`.
- **Example (`V2_TEST_FRESH_016`):** `"Created fraud detection prototype for class capstone."`
  - **Root cause:** **Substring bug** — `"on"` matches inside the word `"detecti**on**"`, falsely flagging technical depth when no tool/framework is named!
- **Fix recommendation:** Replace bare substring checks with canonical skill extraction (`extract_canonical_skills`) + word-boundary preposition checks.

### 2. `has_y` False Negatives (`5` rows / `1` family)
- **Example (`V2_TEST_FRESH_026`):** `"Migrated 6 stateless services to k8s deployments with horizontal pod autoscaling."`
  - **Root cause:** `METRIC_RE` checks percentages, currencies, time units, and specific scale nouns, missing bare integer counts like `"6 stateless services"`.
- **Fix recommendation:** Extend metric patterns cautiously to handle `<N> <engineering noun>` (`services`, `deployments`, `pipelines`, `models`, `APIs`) without flagging dates.

### 3. Class-Imbalance Limitation in `has_x`
- On `test_fresh_v2`, all `12` randomly assigned families happened to have `has_x=True` (`TN=0`, `FP=0`), producing `Acc=1.0000` but `MacroF1=0.5000`. Increasing family count (especially `vague_statement` / `has_x=False` families) is required for reliable `has_x` macro-F1 measurement.

## Actual Retrieval Errors (vs `bm25` / `hybrid`)
- **`dense` (`deterministic_hashed_ngram` fallback):** Missed 1/9 queries (`R@1=0.889`, `MRR=0.917`, `nDCG@3=0.889`) where lexical term overlap was decisive.
- **`hybrid_plus_graph`:** Achieved highest `P@3=0.852` (vs `0.333` for `hybrid`), but ranked 1/9 queries below rank 1 (`P@1=0.889`, `MRR=0.944`, `nDCG@3=0.959`) because graph-derived multi-hop chunks were prepended before the exact lexical match.
