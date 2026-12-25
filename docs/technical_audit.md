# ResumeIQ — Phase 01 Comprehensive Technical Audit

**Audit Date:** 2026-12-25  
**Repository:** `https://github.com/vaibhcodes/resume-iq` (commit `bfeee4f`, branch `main`)  
**Scope:** Full read-only technical audit. **No application functionality was modified in Phase 01.**

---

## 1. Complete Execution Path Trace

1. **Upload / Text Entry** (`streamlit_app.py`, `ui/app.py`, `frontend/src/api/client.ts`)
   → `POST /api/v1/audit/upload` or `POST /api/v1/audit/text` (or project-scoped `/api/v1/projects/{id}/versions/*`) in [main.py](file:///d:/resume-iq/app/main.py).
2. **Document Parsing** (`app/ingestion/parser.py`): PyMuPDF bbox multi-column detection / `python-docx` header + table extraction → `(raw_text, layout_warnings, metadata)`.
3. **Local PII Scrubbing** (`app/ingestion/pii_scrubber.py`): Regex masking (`emails`, `phones`, `urls`, US `addresses`) + optional spaCy header `GPE`/`LOC` masking (first 600 chars) → `(scrubbed_text, pii_audit, ContactCompleteness)`.
4. **Section Segmentation** (`app/ingestion/segmenter.py`): Canonical section mapping + `BulletItem` extraction.
5. **Skill & JD Matching** (`app/nlp/jd_matcher.py`): Tier 1 exact/alias matching + Tier 2 `sentence-transformers` cosine similarity (token-overlap fallback when unavailable).
6. **Dual Scoring Execution**:
   - `RubricCalculator.calculate_rubric(...)` (`app/scoring/rubric_calculator.py`, 5 categories, 100 pts) → returned as `deterministic_score` and stored inside `AuditRecord.breakdown`.
   - `ScoringCalculator.calculate_6_pillars(...)` (`app/scoring/calculator.py`, 6 pillars, 100 pts) → returned as `composite_score` and `sub_scores`.
7. **LLM Evaluation** (`app/auditor/llm_reviewer.py`): `LLMReviewer.evaluate_bullets_with_metadata(...)` with configurable `batch_size`, JD PII scrubbing, boolean-only `BatchAuditResponse` (`temperature=0.0`), deterministic `compute_xyz_score()`, verbatim `original_text` restoration, explicit `ExecutionMetadata`, and `AntiHallucinationGuard.sanitize_critique()`.
8. **Persistence** (`app/db/models.py`, `app/db/repository.py`): SQLite (`sqlite:///./resumeiq.db`) storing legacy tables (`resumes`, `audit_records`, `bullet_revisions`) and v2 tables (`resume_projects`, `resume_versions`, `user_bullet_decisions`).
9. **Export** (`app/export/docx_exporter.py`, `app/export/exporter.py`): Audit report DOCX, ATS DOCX resume (with bracket-placeholder check), and HTML summary.
10. **Optional Sidecar Paths (Not in Main Audit Flow)**:
    - RAG endpoints: `/api/v1/rag/documents/*`, `/api/v1/rag/retrieve` (`app/rag/`).
    - Bounded workflow endpoint: `/api/v1/workflow/evaluate` (`app/workflow/`).
    - Knowledge graph module: `app/graph/` (**not mounted in `app/main.py` or UI**).

---

## 2. Investigation of the 10 Specific Inconsistencies

| # | Potential Inconsistency | Verdict | Evidence |
| :---: | :--- | :---: | :--- |
| 1 | README claims 70% deterministic scoring | **Confirmed** | [README.md](file:///d:/resume-iq/README.md) lines 3, 12 state `70%`. [verify_e2e_flow.py](file:///d:/resume-iq/verify_e2e_flow.py) lines 38–39 also print `(70%)` / `(30%)`. |
| 2 | Docs mention 75% and 80% | **Confirmed** | [architecture.md](file:///d:/resume-iq/docs/architecture.md) and [calculator.py](file:///d:/resume-iq/app/scoring/calculator.py) compute **`0.75`** (`GENERAL`) and **`0.80`** (`JD_MATCH`/`TARGET_ROLE`) because Pillar 2 is 25 pts vs 20 pts. |
| 3 | Two different scoring calculators exist | **Confirmed** | Actually **three** exist: `ScoringCalculator` (6-pillar, active for `composite_score`), `RubricCalculator` (5-category, active for `deterministic_score` and `breakdown`), and legacy `app/services/deterministic_scorer.py`. |
| 4 | Active and legacy LLM services coexist | **Confirmed** | 3 LLM modules: active `app/auditor/llm_reviewer.py`, unused `app/auditor/rubric_auditor.py`, and unused `app/services/llm_auditor.py` (violates no-raw-LLM-score rule). |
| 5 | RAG docs may contradict status | **Confirmed (Partial)** | `app/rag/` is implemented and mounted on `/api/v1/rag/*` and Streamlit, **but** is not invoked by the primary `/api/v1/audit/*` flow, has no persistence across server restarts, and `frontend/` has zero RAG UI/types. |
| 6 | Graph retrieval may only exist in research scripts | **Confirmed** | `app/graph/` is tested in `tests/test_knowledge_graph.py` and evaluated in `evaluation/evaluate_graph_rag.py`, but is **not imported or mounted** in `app/main.py`, `app/workflow/`, or any UI. |
| 7 | Gemini evaluation may have used offline fallback | **Confirmed** | `GEMINI_API_KEY` is unset; `results/evaluation_summary.json` explicitly records Config B & C as `NOT_EXECUTED` (`0.0%` live Gemini success rate) and Config A as `EXECUTED_DETERMINISTIC`. No fallback was counted as live Gemini success. |
| 8 | PII masking may be incomplete | **Confirmed** | `PIIScrubber` masks emails, phones, URLs, US street addresses, and header `GPE`/`LOC` (first 600 chars only). **Missing:** `PERSON` names, body-text locations, and non-US addresses/postal codes. Also `app/export/exporter.py` omits `LOCATION_REDACTED` from its ignored scrub tokens list! |
| 9 | Multiple frontend implementations exist | **Confirmed** | **Three** UIs coexist: `streamlit_app.py` (641 lines), `ui/app.py` (861 lines), and `frontend/` (React 19 + Vite + TypeScript + Tailwind). |
| 10 | Existing test counts may be outdated | **Confirmed** | `README.md` claims **"40 unit & integration tests"**. Actual repository count: **61 test functions across 15 test files**. |

---

## 3. Categorized Technical Findings

### Bugs & Security Issues
- **Stored/Reflected XSS in HTML Export** ([exporter.py](file:///d:/resume-iq/app/export/exporter.py)): `export_html_summary()` interpolates `candidate_name`, `deductions_ledger`, and `version.scrubbed_text` directly into HTML without `html.escape()`.
- **`LOCATION_REDACTED` False-Positive Export Block** ([exporter.py](file:///d:/resume-iq/app/export/exporter.py)): `find_unedited_placeholders()` ignores `EMAIL_REDACTED`, `PHONE_REDACTED`, `URL_REDACTED`, `ADDRESS_REDACTED`, but forgets `LOCATION_REDACTED`.
- **Unsafe CORS Configuration** ([main.py](file:///d:/resume-iq/app/main.py)): `allow_origins=["*"]` combined with `allow_credentials=True`.
- **Missing Authentication / Authorization on `user_id` Endpoints** ([main.py](file:///d:/resume-iq/app/main.py)): Any caller can supply any `user_id` to `/api/v1/rag/*` or `/api/v1/workflow/evaluate` to read/delete another user's in-memory index.
- **Hardcoded DB URL** ([models.py](file:///d:/resume-iq/app/db/models.py)): `sqlite:///./resumeiq.db` ignores `DATABASE_URL` env var.
- **Token Usage Not Persisted in `LLMReviewer`** ([llm_reviewer.py](file:///d:/resume-iq/app/auditor/llm_reviewer.py)): `response.usage_metadata` is discarded, so live Config C token counts & costs are `None`.
- **Double `PIIScrubber.scrub` / `ResumeSegmenter.build_parsed_resume` in Project Audit Routes** ([main.py](file:///d:/resume-iq/app/main.py)): Routes call `run_comprehensive_audit()` and then re-run PII scrubbing and segmentation identically immediately afterward.

### Duplicate Implementations & Dead Code
- **LLM Reviewers (3):** `app/auditor/llm_reviewer.py` (active) vs `app/auditor/rubric_auditor.py` (legacy) vs `app/services/llm_auditor.py` (legacy).
- **Scoring Calculators (3):** `app/scoring/calculator.py`, `app/scoring/rubric_calculator.py`, `app/services/deterministic_scorer.py`.
- **Parsers (3):** `app/ingestion/parser.py` (active), `app/ingestion/pipeline.py` (unused), `app/services/parser.py` (legacy).
- **PII Scrubbers (2):** `app/ingestion/pii_scrubber.py` (active), `app/services/pii_redactor.py` (legacy).
- **Schemas (2):** `app/schemas/audit.py` (active), `app/schemas/audit_schemas.py` (legacy).
- **Exporters (2):** `app/export/docx_exporter.py` and `app/export/exporter.py` (both define a class named `ResumeExporter`).
- **UIs (3):** `streamlit_app.py`, `ui/app.py`, `frontend/`.

### Architecture, Privacy, Metrics & Production Gaps
- **In-memory RAG vector store:** `_rag_vector_store` in `app/main.py` loses all indexed candidate documents on restart.
- **Frontend API/Type Drift:** `frontend/src/types/audit.ts` and `frontend/src/api/client.ts` lack `execution_metadata`, RAG, workflow, and GraphRAG support.
- **Unreliable/Incomplete Benchmarks:**
  - `evaluation/run_benchmark.py` live Gemini Configs B & C have **not** yet been run (no API key).
  - `evaluation/retrieval_dataset.json` (10 queries) and `evaluation/graph_dataset.json` (4 queries) are small synthetic benchmarks using the `deterministic_hashed_ngram` fallback rather than `sentence-transformers` (`all-MiniLM-L6-v2`).
  - `evaluation/human_evaluation_template.csv` has **0** completed human ratings.
  - No empirical calibration exists linking resume scores to recruiter judgments.
- **Dataset Leakage / Overfitting Risk:** Rule thresholds in `app/auditor/hallucination_guard.py` and `evaluation/datasets/build_dataset.py` share similar pattern assumptions; external unseen real/independent adversarial test bullets are needed.
- **Missing Production Infrastructure:** No `.github/workflows/` CI, no `Dockerfile` / `docker-compose.yml`, no `.venv` lockfile or reproducible setup check, no rate limiting, no structured request logging.

---

## 4. Safe Local Test Baseline (Phase 01)

Command executed against global Python 3.14 (stubbing missing optional deps `fitz`, `docx`, `pytest`):
- **Total test functions in repo:** `61` across `15` files.
- **Pure-Python subset executed (8 modules):** **`34` passed, `2` failed** (only `test_schemas.py` using `pytest.raises` which the minimal stub lacked).
- **Blocked (7 modules needing `requirements.txt` in a `.venv`):** `test_api.py`, `test_export.py`, `test_ingestion.py`, `test_jd_matcher.py`, `test_lexical_nlp.py`, `test_scoring.py`, `test_scoring_and_auditor.py`.

---

## 5. Honest Baseline Scorecard (Out of 10)

| Dimension | Score | Rationale |
| :--- | :---: | :--- |
| **Core Architecture & Cleanliness** | **5.0 / 10** | Strong modular intent, but 3 UIs, 3 LLM reviewers, 3 scorers, 3 parsers, and duplicate `ResumeExporter` classes create heavy drift. |
| **Ingestion & NLP Quality** | **6.5 / 10** | Good PyMuPDF bbox multi-column & DOCX header/table handling; lacks real-world OCR/edge-case tests and spaCy is optional. |
| **Scoring Consistency & Transparency** | **5.5 / 10** | Deduction ledgers are great, but dual calculators (`RubricCalculator` + `ScoringCalculator`) and `70%` vs `75%/80%` docs drift confuse readers. |
| **LLM Reliability & Guardrails** | **7.0 / 10** | `ExecutionMetadata`, batching, deterministic `xyz_score`, JD PII scrubbing, and `AntiHallucinationGuard` are solid; lacks live Gemini verification and token persistence. |
| **Privacy & Security** | **5.0 / 10** | Local regex PII scrubbing is good, but `PERSON`/body-location gaps, unescaped HTML XSS, `allow_origins=["*"]` CORS, and missing auth on `user_id` routes hurt. |
| **RAG & Evidence Grounding** | **6.0 / 10** | Clean modular pipeline with abstention & citations; in-memory only, not integrated into main audit flow, fallback embeddings used. |
| **Knowledge Graph / GraphRAG** | **5.0 / 10** | Clean NetworkX implementation with multi-hop provenance & tests, but **not integrated** into API/workflow/UI and `FalseAssoc=0.50`. |
| **Bounded Workflow Orchestration** | **6.5 / 10** | Good Pydantic tool schemas, retries, timeouts, max steps, and UI history; no live Gemini function-calling planner tested yet. |
| **Evaluation Rigor & Honesty** | **7.0 / 10** | Honest `NOT_EXECUTED` reporting, Wilson CIs, dev/held-out split; small retrieval/graph datasets, no live Gemini results, 0 human ratings. |
| **Testing & CI/CD** | **4.0 / 10** | 61 tests exist, but no local `.venv`, no GitHub Actions CI, and 4 legacy tests cover unused modules instead of production paths. |
| **Deployment & Ops Readiness** | **2.5 / 10** | Hardcoded SQLite URL, in-memory vector store, no Dockerfile, no compose, no rate limiting, no auth. |
| **Frontend / UX Cohesion** | **4.5 / 10** | Three competing UIs (`streamlit_app.py`, `ui/app.py`, `frontend/`), React frontend out of sync with new backend APIs. |
| **Documentation & Presentation** | **6.0 / 10** | Thorough technical docs now exist, but `README.md` is stale (`70%`, `40 tests`, omits RAG/workflow/GraphRAG/React). |
| **Overall Baseline** | **5.4 / 10** | **Promising engineering prototype with strong guardrail philosophy, held back by duplication, unintegrated modules, security gaps, missing live benchmarks/CI/Docker, and stale README.** |

---

## 6. Exact Path to Exceptional Quality
See [improvement_progress.md](file:///d:/resume-iq/docs/improvement_progress.md) for the ordered 21-phase execution roadmap. Key priorities: (1) consolidate duplicates into one canonical pipeline (Phase 02), (2) fix XSS, CORS, `LOCATION_REDACTED`, auth, and `DATABASE_URL` (Phase 15), (3) integrate `app/graph/` and persistent RAG into the API/UI (Phases 05–06), (4) persist Gemini token usage and execute live benchmarks when authorized (Phases 07, 11), (5) pick one canonical frontend and sync types (Phase 13), and (6) add `.venv`/CI/Docker, diagrams, screenshots, and a crisp updated README (Phases 16–20).
