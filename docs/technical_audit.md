# ResumeIQ — Comprehensive Technical Audit Report

This document records the exact findings across all 10 audit areas inspected in the ResumeIQ repository, along with the severity, concrete code evidence, and remediation applied.

## Audit Findings Matrix

| # | Concern | Finding | Severity | Status |
| :---: | :--- | :--- | :---: | :---: |
| 1 | Multiple overlapping LLM implementations | **Confirmed** — 3 LLM reviewers (`llm_reviewer.py`, `rubric_auditor.py`, `services/llm_auditor.py`) plus overlapping parser, PII, scorer, and schema modules | High | Documented (preserved for test compatibility) |
| 2 | Active LLM reviewer called by app | **`app/auditor/llm_reviewer.py` (`LLMReviewer`)** is the sole reviewer called by `app/main.py` | Info | Documented |
| 3 | Silent Gemini fallback without user visibility | **Confirmed** — `except Exception:` and missing client silently returned offline heuristics with no metadata | Critical | **Fixed** (`ExecutionMetadata` + UI banner) |
| 4 | Hardcoded 10-bullet truncation | **Confirmed** — `bullets[:10]` in both live and offline paths of `LLMReviewer` (plus `[:10]`/`[:8]`/`[:6]` in legacy modules) | Critical | **Fixed** (configurable batching, full coverage) |
| 5 | Deterministic vs LLM weight consistency | **Confirmed** — `README.md`, `app/main.py`, and `calculator.py` hardcoded `0.70/0.30` while 6-pillar weights are `75/25` (`GENERAL`) and `80/20` (`JD_MATCH`); `profile_mode` bug | High | **Fixed** in `calculator.py`, `main.py`, `streamlit_app.py` |
| 6 | Structured output validation | **Partial** — `model_validate_json` used, but LLM was asked to output raw `xyz_score`, bullet IDs were not checked for completeness, and verbatim `original_text` was not restored | High | **Fixed** in `llm_reviewer.py` |
| 7 | Hallucination guard coverage | **Partial** — regex missed currency/parenthesized numbers (`$40,000`, `(45%)`), multipliers (`10x`), durations (`50ms`), symbol tech (`C++`), and unsupported achievement claims (`zero downtime`, `doubled`, etc.) | High | **Fixed** in `hallucination_guard.py` |
| 8 | PII removal before external LLM calls | **Mostly enforced, 2 gaps** — resume text was scrubbed, but `job_description` was sent raw to Gemini; candidate `PERSON` names and non-header locations remain unredacted | High | **Partially Fixed** (`job_description` now scrubbed before Gemini; NER gaps documented) |
| 9 | Test suite coverage of critical paths | **Partial** — no tests for mocked Gemini failures, fallback metadata, >10 bullets, deterministic `xyz_score`, or `job_description` PII scrubbing; several tests only hit legacy modules | High | **Fixed** (regression suite added) |
| 10 | Human-judgment calibration of scores | **None** — no human-labeled dataset, correlation metrics, or empirical calibration script exists | Medium | Documented in `docs/limitations.md` |

## Detailed Findings & Evidence

### 1. Overlapping LLM & Service Implementations
Three separate LLM auditing classes exist in the repository:
- **`app/auditor/llm_reviewer.py` (`LLMReviewer`)**: Active production reviewer. Uses `google-genai`, `temperature=0.0`, and `AntiHallucinationGuard`.
- **`app/auditor/rubric_auditor.py` (`LLMRubricAuditor`)**: Legacy class. Only exported in `app/auditor/__init__.py` and tested in `tests/test_scoring_and_auditor.py`. Does **not** call `AntiHallucinationGuard`.
- **`app/services/llm_auditor.py` (`LLMAuditor`)**: Legacy service class. Uses `app/schemas/audit_schemas.py` (`ResumeAuditReport`), asks the LLM for a raw `llm_rubric_score: int` (violating `GEMINI.md` constraint #1), and slices `bullets[:6]` offline.

Additionally, `app/ingestion/pipeline.py` contained a runtime defect on line 181 where it unpacked `PIIScrubber.scrub(raw_text)` into 2 variables instead of the 3-tuple `(scrubbed, audit, completeness)`. **Fixed during this audit.**

### 2. Active Reviewer Trace
`app/main.py` line 13 imports `from app.auditor.llm_reviewer import LLMReviewer, XYZChecklist`. `run_comprehensive_audit()` instantiates `LLMReviewer()` and evaluates `parsed_resume.bullets`. Neither `LLMRubricAuditor` nor `LLMAuditor` is called by FastAPI or Streamlit.

### 3. Silent Fallback Behavior (Fixed)
Previously, `LLMReviewer.__init__()` swallowed client initialization exceptions and set `self.client = None`, and `LLMReviewer.evaluate_bullets()` caught `Exception` silently and returned `_generate_offline_checklists(bullets)`. Callers could not distinguish live Gemini results from local heuristic fallbacks.

**Fix:** Added `ExecutionMode` (`LIVE_LLM`, `PARTIAL_FALLBACK`, `OFFLINE_FALLBACK`, `OFFLINE_NO_CLIENT`) and `ExecutionMetadata` in `app/schemas/audit.py`. `LLMReviewer.evaluate_bullets_with_metadata()` returns explicit metadata containing `provider`, `requested_model`, `actual_execution_mode`, `fallback_used`, `failure_reason`, `batch_size`, `batches_processed`, `failed_batches`, `bullets_total`, `bullets_evaluated`, and `complete_coverage`. Exposed in `ComprehensiveAuditResponse`, persisted in `AuditRecord.breakdown`, and rendered in `streamlit_app.py`.

### 4. Hardcoded 10-Bullet Truncation (Fixed)
Previously, `LLMReviewer` sliced `bullets[:10]` in both live and offline paths, silently dropping bullets 11+.

**Fix:** Added configurable `batch_size` (default `10`, overridable via constructor, call parameter, or `LLM_BATCH_SIZE` env var). `_chunk_bullets()` partitions all supplied bullets into batches so 100% of bullets are evaluated and returned in original order.

### 5. Scoring Weight & `profile_mode` Inconsistency (Fixed)
- `ScoringCalculator.calculate_6_pillars()` allocates 25 pts to LLM-backed Pillar 2 in `GENERAL` mode (75% deterministic / 25% LLM) and 20 pts in `JD_MATCH`/`TARGET_ROLE` mode (80% deterministic / 20% LLM), yet returned hardcoded `deterministic_ratio=0.70`.
- `ScoringCalculator.calculate_6_pillars()` also returned `profile_mode=mode` instead of `effective_mode`, so calls passing `profile="JD_MATCH"` reported `profile_mode="GENERAL"`.
- `app/main.py` returned hardcoded `deterministic_weight=0.70, llm_weight=0.30` and still computed both `RubricCalculator` (5 categories) and `ScoringCalculator` (6 pillars).

**Fix:** `ScoringCalculator` now computes `deterministic_ratio = round((100.0 - p2_max) / 100.0, 2)` and returns `profile_mode=effective_mode`. `app/main.py` and `streamlit_app.py` derive and display the true weights from `six_pillar_report.deterministic_ratio`.

### 6. Structured Output Validation & Guardrail Enforcement (Fixed)
- `LLMReviewer` previously sent `xyz_score` in its Gemini `response_schema`, allowing the LLM to directly output a 0–100 integer score (contrary to `GEMINI.md` constraint #1).
- Returned checklists were not verified against the input bullet IDs or verbatim `original_text`.

**Fix:** Introduced `XYZChecklistLLMItem` (boolean fields only, no numeric score) for `BatchAuditResponse`. Python computes `xyz_score` via `compute_xyz_score()` (`50 + 15*what + 15*how + 20*outcome`). Missing bullet IDs are filled via offline fallback and flagged as `PARTIAL_FALLBACK`. Verbatim `original_text` is restored from source `BulletItem` prior to `AntiHallucinationGuard.sanitize_critique()`.

### 7. Anti-Hallucination Guard Improvements (Fixed)
- Replaced fragile lookbehind/boundary regex with `_replace_outside_brackets()` and `_build_number_boundary_pattern()` so currencies (`$40,000`), parenthesized percentages (`(45%)`), multipliers (`10x`), and durations (`50ms`) are wrapped cleanly without mangling punctuation or double-wrapping bracketed text.
- Added symbol-safe matching for technologies such as `C++` and `C#`.
- Added detection for unsupported qualitative achievement phrases (`zero downtime`, `award-winning`, `industry-leading`, `best-in-class`, `first-ever`, `patent-pending`, `doubled`, `tripled`, `quadrupled`, `tenfold`) wrapped as `[VERIFY claim: ...]`.

### 8. PII Scrubbing Before External Requests
- Resume text is scrubbed locally by `PIIScrubber.scrub()` before segmentation and before `LLMReviewer` runs.
- **Defect found & fixed:** `job_description` was passed unredacted into the Gemini prompt. `LLMReviewer.evaluate_bullets_with_metadata()` now scrubs `job_description` with `PIIScrubber.scrub()` before constructing the prompt.
- **Remaining gap:** Candidate names (`PERSON` entities) and locations beyond the first 600 characters are not currently redacted.

### 9. Test Suite Coverage
Regression tests were added in `tests/test_audit_regressions.py` covering:
- Explicit `ExecutionMetadata` for missing client, live mocked Gemini, partial batch failure, full API failure, and empty bullet input.
- Configurable batch processing across >10 bullets (e.g., 15 bullets with `batch_size=4` -> 4 batches, 15/15 coverage, preserved order).
- Deterministic `xyz_score` computation independent of any raw score in JSON.
- Missing bullet ID backfill marking `PARTIAL_FALLBACK`.
- Verbatim `original_text` restoration before `AntiHallucinationGuard`.
- `job_description` PII redaction prior to calling the Gemini client.
- Enhanced `AntiHallucinationGuard` checks for currencies, parenthesized percentages, multipliers, durations, `C++`, and unsupported achievement phrases.
- `ScoringCalculator` true `deterministic_ratio` and `profile_mode` consistency.
- `ExecutionMetadata` presence on `AuditReport`.

### 10. Human-Judgment Validity
No empirical validation against human recruiter scores exists in this repository. All scoring thresholds and weights are heuristic.
