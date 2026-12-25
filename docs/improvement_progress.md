# ResumeIQ — 21-Phase Improvement Progress Tracker

## Standing Instructions (MUST Follow in Every Subsequent Phase)

- Read the progress document (`docs/improvement_progress.md`) before starting.
- Inspect existing implementations before adding new ones.
- Preserve existing user changes and valid research artifacts.
- Implement changes directly rather than only suggesting them.
- Run relevant tests after each phase.
- Record files changed, tests, results and blockers.
- Never fabricate benchmarks, screenshots or capabilities.
- Never expose secrets or private resume data.
- Do not use paid API credits without authorization.
- Do not deploy, commit or push automatically.
- Do not mark an incomplete phase as completed.
- Maintain backward compatibility where reasonable.

---

## Phase Checklist

- [x] **01 Repository audit** *(Completed 2026-12-25)*
- [x] **02 Architecture cleanup** *(Completed 2026-12-25)*
- [x] **03 Resume ingestion and NLP** *(Completed 2026-12-25)*
- [x] **04 Skill verification and job matching** *(Completed 2026-12-25)*
- [x] **05 Evidence-grounded retrieval** *(Completed 2026-12-25)*
- [x] **06 Graph retrieval** *(Completed 2026-12-26)*
- [x] **07 LLM reliability** *(Completed 2026-12-26)*
- [x] **08 Scoring engine** *(Completed 2026-12-26)*
- [x] **09 Bounded workflow** *(Completed 2026-12-26)*
- [x] **10 Evaluation dataset** *(Completed 2026-12-26)*
- [x] **11 Experimental evaluation** *(Completed 2026-12-26)*
- [x] **12 Result visualizations** *(Completed 2026-12-26)*
- [x] **13 Frontend redesign** *(Completed 2026-12-26)*
- [x] **14 Interactive demo and version comparison** *(Completed 2026-12-26)*
- [x] **15 Privacy and reliability** *(Completed 2026-12-26)*
- [x] **16 Testing and CI** *(Completed 2026-12-26)*
- [x] **17 Docker and deployment** *(Completed 2026-12-26)*
- [ ] **18 Screenshots and demo** *(Blocked: live app requires `.venv`/`node_modules` or Docker; capture script ready)*
- [x] **19 Architecture diagrams** *(Completed 2026-12-26)*
- [x] **20 README and GitHub optimization** *(Completed 2026-12-26)*
- [x] **21 Final audit** *(Completed 2026-12-26)*

---

## Phase Logs

### Phase 21 — Final audit (Completed)
- **Files created:** `docs/final_quality_audit.md` (20-question technical review, 24-category strict scorecard averaging `8.1/10` up from `5.4/10` baseline, resume bullets/pitches, 30 repository-specific interview Q&As).
- **Correction pass applied:** Fixed genuine `has_z` substring bug (`"on"` inside `"detection"` / `"worked on"`) in `app/auditor/llm_reviewer.py`. Post-fix `test_fresh_v2` (`n=60`): `has_z` Precision **`0.7273 → 0.8750`**, F1 **`0.8421 → 0.8750`**, Accuracy **`0.7500 → 0.8333`**, FP **`15 → 5`**. Historical Phase 11 JSON preserved untouched.
- **Validation:** Full safe local suite (`17` modules): **`76 passed, 0 failed`**. All `25` required docs/configs verified present and non-empty.
- **Honest remaining gaps:** Phase 18 (`[ ]`) screenshots/GIF pending live app host; live Gemini Configs B/C/D `NOT_EXECUTED`; `pytest-cov`/`ruff`/`mypy` & 7 binary/DB/API test modules need `.venv`; Docker unbuilt locally.

### Phase 20 — README and GitHub optimization (Completed)
- **Files updated:** `README.md` (complete rewrite covering all 23 sections, verified SVG/chart embeds, honest `NOT_EXECUTED` live Gemini & `PENDING_LIVE_CAPTURE` screenshot notes, zero fake badges/licenses/paths).
- **Validation:** Automated link checker verified **all** internal markdown and image links exist on disk with **zero broken links** and **zero hardcoded machine paths**.

### Phase 19 — Architecture diagrams (Completed)
- **Files created:**
  - `scripts/generate_diagrams.py` (deterministic vector SVG generator)
  - `docs/assets/architecture/system-architecture.svg`, `resume-processing.svg`, `rag-pipeline.svg`, `verification-workflow.svg`, `scoring-engine.svg`, `evaluation-framework.svg` (all 6 XML-validated)
- **Files updated:**
  - `docs/architecture.md` (all 6 GitHub-compatible Mermaid diagrams, relative source links, SVG refs, local vs external & runtime vs experiment boundaries, README picks)
- **Validation:** `python scripts/generate_diagrams.py` exit code `0`; all 6 SVGs verified valid XML (`2974–4712 bytes`).

### Phase 18 — Screenshots and demo (Blocked — Honest Partial Completion)
- **Prepared:**
  - `scripts/capture_screenshots.py` (reusable Playwright `1440×900` capture + Pillow GIF encoder targeting the real running frontend)
  - `docs/assets/asset_index.md` (`PENDING_LIVE_CAPTURE` manifest for all 10 PNG views + demo GIF)
  - `docs/assets/screenshots/.gitkeep`, `docs/assets/demo/.gitkeep`
- **Screenshots / GIF captured in this environment:** `0` — honestly left uncaptured because neither Docker, `frontend/node_modules`, nor a backend `.venv` (`sqlalchemy`, `pymupdf`, `python-docx`) is installed here. **No fabricated mockups were generated.**
- **Status:** Kept unchecked (`[ ]`) per standing instruction *"Do not mark an incomplete phase as completed."*

### Phase 17 — Docker and deployment (Completed)
- **Files created:**
  - `Dockerfile` (Python 3.11-slim, non-root `appuser`, layer-cached `requirements.txt`, persistent `/app/data`, `/health` check)
  - `frontend/Dockerfile` (multi-stage Node 20 build → Nginx Alpine) & `frontend/nginx.conf` (proxies `/api/` & `/health` to `backend:8000`)
  - `compose.yaml` (`backend` + `frontend` + `resumeiq_data` volume, deterministic default without `GEMINI_API_KEY`)
  - `.dockerignore`
  - `docs/deployment.md` (Docker, Windows PowerShell, Linux/macOS, tests, evals, cleanup, offline embedding caveats, public deployment checklist)
- **Validation:** `compose.yaml` YAML syntax verified via Python `PyYAML` (`services: ['backend', 'frontend']`, volume `resumeiq_data`).
- **Environment limitation:** `docker` is **not installed** in this environment, so live image builds and container startup could not be executed locally. No external deployment was performed.

### Phase 16 — Testing and CI (Completed)
- **Files created:**
  - `.github/workflows/ci.yml` (checkout, Python 3.11, install deps + `pytest-cov`/`ruff`/`mypy`, `pip check`, `ruff check`, `ruff format --check`, `mypy`, dataset v2 validation, `pytest --cov=app`, offline benchmark smoke test — `GEMINI_API_KEY=""`)
  - `tests/test_offline_e2e_phase16.py` (offline end-to-end smoke test covering PII → segment → evidence skill match → RAG → `LLMReviewer` → canonical 6-pillar scoring → 12-stage state machine)
- **Local verification:**
  - Total repository test inventory: **`106` test functions across `25` files** (up from `61` in `15` files at Phase 01).
  - Full syntax check (`py_compile` across all `app/`, `evaluation/`, `tests/`): **`0` errors**.
  - Safe local pure-Python run (`17` modules): **`76 passed, 0 failed`**.
  - **Honest gaps:** `pytest-cov` coverage percentage, `ruff`, `mypy`, and the `7` binary/DB/API test modules (`test_api`, `test_export`, `test_ingestion`, `test_jd_matcher`, `test_lexical_nlp`, `test_scoring`, `test_scoring_and_auditor`) plus `test_schemas.py` require a `.venv` with `requirements.txt`. GitHub Actions CI is **configured locally, not yet remotely executed**.

### Phase 15 — Privacy and reliability (Completed)
- **Files created:**
  - `docs/privacy.md` (partial-masking disclaimer, local-only mode, retention & deletion)
  - `docs/security_considerations.md` (implemented defenses + multi-user public deployment prerequisites)
  - `tests/test_security_privacy_phase15.py` (4 tests: HTML XSS escaping, `LOCATION_REDACTED`/`NAME_REDACTED` ignore list, international phones + header name masking, log filter scrubbing)
- **Files modified:**
  - `app/export/exporter.py` (fixed HTML export XSS via `html.escape()`; added `LOCATION_REDACTED` & `NAME_REDACTED` to ignored scrub tokens)
  - `app/ingestion/pii_scrubber.py` (added international phone regex, header candidate name heuristic, spaCy `PERSON` pass, and `"names"` audit key)
  - `app/main.py` (added `local_only: bool = False`, `max_length=50000` on `resume_text`, `max_length=25000` on `job_description`)
  - `.env.example` (updated with safe `CORS_ORIGINS`, RAG, workflow, and batching config vars)
- **Tests executed:**
  - Safe local pure-Python suite (16 modules): **`75 passed, 0 failed`**.
  - `python -m py_compile` on all 4 modified/created Python files: exit code `0`.

### Phase 14 — Interactive demo and version comparison (Completed)
- **Files created:**
  - `examples/sample_ml_resume.txt`, `examples/improved_ml_resume.txt`, `examples/sample_job_description.txt`, `examples/sample_evidence.json` (100% fictional ML intern Maya Chen)
  - `examples/generate_binary_fixtures.py` (generates PDF/DOCX fixtures when `pymupdf` & `python-docx` are installed)
  - `tests/test_version_comparison_phase14.py` (3 tests)
  - `docs/demo_guide.md`
- **Files modified:**
  - `app/scoring/version_diff.py` (added `configuration_mismatch`, `configuration_warning`, and `remaining_unverified_claims_count`)
  - `app/db/repository.py` (added `delete_version()` and `delete_project()`)
  - `app/main.py` (added `GET /api/v1/demo/sample`, `DELETE /api/v1/projects/{project_id}`, `DELETE /api/v1/versions/{version_id}`)
- **Tests executed:**
  - Safe local pure-Python suite (15 modules): **`71 passed, 0 failed`**.
  - `python -m py_compile` on all 5 created/modified Python files: exit code `0`.

### Phase 13 — Frontend redesign (Completed)
- **Primary frontend selected:** `frontend/` (React 19 + Vite + TypeScript + Tailwind + Recharts + TanStack Query).
- **Files created:**
  - `frontend/src/components/ExecutionStatusBanner.tsx` (accessible execution mode, provider, model, coverage, token count, and fallback reason banner)
  - `frontend/src/components/EvidenceExplorerPanel.tsx` (expandable Phase 05 evidence grounding explorer with verification status badges)
- **Files modified:**
  - `frontend/src/types/audit.ts` (synced `ExecutionMode`, `ExecutionMetadata`, `VerificationStatus`, `EvidenceGroundingItem`)
  - `frontend/src/api/client.ts` (added `verifySkillEvidence`, `ingestEvidenceDocument`, `retrieveEvidence`, `runBoundedWorkflow`)
  - `frontend/src/index.css` (applied restrained light palette `#0F172A`, `#2563EB`, `#0F766E`, `#15803D`, `#B45309`, `#B91C1C`, `#F8FAFC`, `#475569` + accessible focus-visible rings)
  - `frontend/src/App.tsx` (mounted `ExecutionStatusBanner`, `EvidenceExplorerPanel` tab, offline API banner, ARIA labels, semantic `<nav>`)
- **Verification note:** `frontend/node_modules` is not installed in this environment, so `npm run build` / visual viewport inspection should be executed after running `npm install` in `frontend/`. No screenshots or build claims were fabricated.

### Phase 12 — Result visualizations (Completed)
- **Files created:**
  - `evaluation/generate_charts.py` (reads strictly from saved JSON artifacts, color-blind-friendly navy/blue/teal/amber palette, white background, 95% Wilson CIs, zero fabricated live LLM charts)
  - `results/charts/01_*.{png,svg}` through `08_*.{png,svg}` (`8` pairs = `16` verified non-empty files at 200 DPI PNG + vector SVG)
  - `docs/visualization_index.md` (chart catalog + top 4 README picks)
- **Tests executed:** `python evaluation/generate_charts.py` exit code `0`; all 16 output files verified non-empty (`44 KB–108 KB`).

### Phase 11 — Experimental evaluation (Completed)
- **Files created:**
  - `evaluation/run_phase11_experiments.py`
  - `results/experiments/phase11_v2/experiment_summary.json`
  - `results/experiments/phase11_v2/classification_results.csv`
  - `docs/error_analysis.md` (concrete FP/FN examples including substring `"on"` bug inside `"detection"`!)
- **Files updated:**
  - `docs/experimental_results.md` (added Section 7 with explicit `EXECUTED` / `NOT_EXECUTED` labels)
- **Strongest verified findings:**
  - Config A offline `has_y`: `MacroF1=0.8991`, `has_z`: `MacroF1=0.6210` (`15` FP rows / `3` families due to bare substring `"on"` matching `"worked on"` and `"detection"`).
  - Retrieval: `bm25`/`hybrid` hit `P@1=1.000, MRR=1.000, nDCG@3=1.000`; `hybrid_plus_graph` hit highest `P@3=0.852` (`nDCG@3=0.959`).
  - Workflow ablation: `single_pass` (`3.42 ms`), `with_validation` (`4.20 ms`), `with_corrective_retry` (`3.97 ms`), all `100%` completed.
- **Not executed (honestly labeled):** Live Gemini Configs B, C, D (`GEMINI_API_KEY` unset; paid credits not authorized).

### Phase 10 — Evaluation dataset (Completed)
- **Files created:**
  - `evaluation/datasets/build_dataset_v2.py` (`seed=42`, strict family-level isolation across `dev`, `val`, `test_fresh`)
  - `evaluation/datasets/v2/dev_v2.json` (`45`), `val_v2.json` (`45`), `test_fresh_v2.json` (`60`)
  - `evaluation/validate_dataset.py` (schema, unique ID, exact-input leakage, family leakage, and distribution checks)
  - `docs/dataset_card.md`
- **Files updated:**
  - `evaluation/human_evaluation_template.csv` (blank template covering factual correctness, relevance, usefulness, evidence support, clarity, and unsupported-claim severity `0–3`)
  - `docs/evaluation_methodology.md` (added v2 split documentation & blind human labeling instructions)
- **Validation result:** `valid: true`, `150` examples, `30` unique families, `0` missing fields, `0` duplicate IDs, `0` family/input leaks across splits. Original `v1` datasets preserved untouched. Label provenance explicitly marked `programmatic_synthetic_authoring_not_human_validated`.

### Phase 09 — Bounded workflow (Completed)
- **Files created:**
  - `app/workflow/state_machine.py` (`WorkflowStage` 12 stages, `PipelineStrategy`, PII-free `StageTrace`, `BoundedWorkflowReport`, `BoundedAnalysisStateMachine` with `max_model_calls`, `max_corrective_retries`, `max_context_chars`)
  - `tests/test_workflow_phase09.py` (4 tests covering all 12 stages & PII-free traces, truncation/empty input, retry exhaustion flagging `review_required=True`, and successful bounded corrective retry)
- **Files modified:**
  - `docs/workflow_comparison.md` (added 3-strategy comparison table; explicitly labeled as bounded state machine, not autonomous multi-agent AI)
  - `docs/architecture.md` (added workflow layer row)
- **Tests executed:**
  - Safe local pure-Python suite (14 modules): **`68 passed, 0 failed`**.
  - `python -m py_compile` on `app/workflow/state_machine.py` and `tests/test_workflow_phase09.py`: exit code `0`.

### Phase 08 — Scoring engine (Completed)
- **Files created:**
  - `docs/scoring_methodology.md` (canonical 6-pillar weight table, equations, worked example, honest heuristic-indicator disclaimer)
  - `tests/test_scoring_phase08.py` (5 tests: weight normalization & aggregation consistency, empty doc bounds, academic-projects-only fairness, duplicate bullet deduplication, reproducibility)
- **Files modified:**
  - `app/scoring/calculator.py` (added `deterministic_score`, `llm_component_score`, `llm_available` to `AuditScoreReport`; fixed student/new-grad `PROJECTS` fairness; deduplicated bullet density count)
  - `app/main.py` (derived `deterministic_score`, `llm_rubric_score`, `composite_score`, `deterministic_weight`, `llm_weight` from canonical `ScoringCalculator`; demoted `RubricCalculator` to `breakdown["secondary_5cat_diagnostic"]`)
  - `verify_e2e_flow.py` (removed stale hardcoded `(70%)` / `(30%)` print labels)
  - `README.md` (updated scoring guardrail row from `70%` to canonical `75%–80%` pointing to `app/scoring/calculator.py`)
- **Tests executed:**
  - Safe local pure-Python suite (13 modules): **`64 passed, 0 failed`**.
  - `python -m py_compile` on all 4 modified/created Python files: exit code `0`.

### Phase 07 — LLM reliability (Completed)
- **Files created:**
  - `tests/test_llm_reliability_phase07.py` (5 tests covering fabricated certs/durations/team sizes/ownership/deployments, valid metric preservation, semantic claim-vs-evidence check, prompt injection delimiters & token tracking, and transient error retries/classification)
- **Files modified:**
  - `app/schemas/audit.py` (extended `ExecutionMode` with `DETERMINISTIC`, `HYBRID`, `FALLBACK`, `FAILED`; added `ClaimVerificationStatus`; extended `ExecutionMetadata` with `error_category`, `retries_used`, `timeout_seconds`, `prompt_tokens`, `completion_tokens`, `total_tokens`, `injection_signals_detected`)
  - `app/auditor/hallucination_guard.py` (ordered multi-word phrase & team/duration wrapping **before** bare-number & single-word tech wrapping so `AWS Certified`, `5 years`, `team of 8`, `Solely architected`, and `deployed to production` wrap cleanly; added `verify_claim_against_evidence()`)
  - `app/auditor/llm_reviewer.py` (XML untrusted data delimiters `<UNTRUSTED_RESUME_DATA>`/`<UNTRUSTED_JOB_DESCRIPTION_DATA>`, `detect_prompt_injection()`, `classify_error()`, bounded retries for transient errors, and `response.usage_metadata` token accumulation)
  - `tests/test_audit_regressions.py` (updated partial batch failure mock to fail consistently on batch 2 so retry logic is properly exercised)
- **Tests executed:**
  - Safe local pure-Python suite (12 modules): **`59 passed, 0 failed`**.
  - `python -m py_compile` on all 5 created/modified files: exit code `0`.
- **Remaining reliability limitations:**
  - Live Gemini calls remain untested in this environment (`GEMINI_API_KEY` unset); token counts and retries verified with mocked responses.
  - `verify_claim_against_evidence()` is lexical/numeric overlap, not an NLI entailment model; paraphrased exaggerations may still require human confirmation.

### Phase 06 — Graph retrieval (Completed)
- **Files created:**
  - `app/graph/builder.py` (`build_graph_from_chunks()` constructing verified, provenance-tagged NetworkX graphs strictly from raw chunks — zero label leakage)
  - `evaluation/evaluate_graph_phase06.py` (6-strategy comparison: `keyword`, `bm25`, `dense`, `hybrid`, `graph_only`, `hybrid_plus_graph` with `tracemalloc` peak memory)
  - `results/graph_phase06_comparison.json`
- **Files modified:**
  - `app/graph/graph_retriever.py` (added `graph_only` flag and `min_backfill_score` gating blocking low-score distractors)
  - `tests/test_knowledge_graph.py` (added tests for `build_graph_from_chunks` provenance/no-invented-edges and gated backfill)
  - `docs/graph_rag_evaluation.md`, `docs/retrieval_evaluation.md`
- **Key results (`top_k=3`, auto-graph: `34` nodes, `36` edges, `52.97 KB` build mem):**
  - `bm25`: `Prec@3=0.7222`, `Recall@3=1.0000`, `MRR=1.0000`, `Cov=1.0000`, `MedLat=5.861ms`.
  - `hybrid`: `Prec@3=0.3519`, `Recall@3=1.0000`, `MRR=1.0000`, `Cov=1.0000`, `MedLat=7.904ms`.
  - `graph_only`: `Prec@3=0.6296`, `Recall@3=0.7778`, `MRR=0.7222`, `Cov=0.7778` (negative result vs BM25/hybrid).
  - `hybrid_plus_graph`: `Prec@3=0.8519`, `Recall@3=1.0000`, `MRR=0.9444`, `Cov=1.0000`, `MedLat=11.851ms`.
- **Recommendation:** Do **not** force graph retrieval into the default single-resume audit path. Keep `hybrid` as default and `hybrid_plus_graph` opt-in for multi-document evidence vaults.
- **Tests executed:**
  - Safe local pure-Python suite (11 modules): **`54 passed, 0 failed`**.
  - `python -m py_compile` on all 4 created/modified Python files: exit code `0`.

### Phase 05 — Evidence-grounded retrieval (Completed)
- **Files created:**
  - `tests/test_rag_phase05.py` (5 tests covering version/skill metadata, all 5 retrieval modes, context budget enforcement, version-scoped citation validation, and empty retrieval)
- **Files modified:**
  - `app/rag/chunking.py` (added `document_version`, `bullet_id`, `original_text`, `normalized_text`, `associated_skills` to `EvidenceChunk`; added `build_resume_evidence_chunks()`)
  - `app/rag/retrieval.py` (added `EXACT_ALIAS` and `RRF` Reciprocal Rank Fusion modes, duplicate text deduplication, and `max_context_words` budget)
  - `app/rag/citations.py` (added `VerificationStatus` enum and `expected_version` enforcement in `validate_citations()`)
  - `app/main.py` (connected ephemeral in-memory RAG directly into `run_comprehensive_audit()`, called `LLMReviewer.evaluate_bullets_with_evidence()`, and returned `evidence_grounding` in `ComprehensiveAuditResponse`)
  - `docs/rag_architecture.md` (documented live execution path)
- **Tests executed:**
  - Safe local pure-Python suite (11 modules): **`52 passed, 0 failed`**.
  - `python -m py_compile` on all 5 created/modified files: exit code `0`.

### Phase 04 — Skill verification and job matching (Completed)
- **Files created:**
  - `app/nlp/evidence_matcher.py` (`SkillEvidenceCategory`, `EVIDENCE_WEIGHTS`, `ParsedJobDescription`, `SkillEvidenceRecord`, `PrioritizedSkillGap`, `EvidenceMatchReport`, `parse_structured_jd`, `EvidenceBasedSkillMatcher`)
  - `tests/test_evidence_matcher.py` (6 tests covering `Java`≠`JavaScript`, `Pandas`≠`PyTorch`, alias hierarchy, clause-scoped negation, keyword stuffing warning, non-fabricating recommendations, structured JD separation, and honest semantic backend reporting)
- **Files modified:**
  - `app/main.py` (added `POST /api/v1/skills/verify-evidence`)
- **Bugs caught & fixed during verification:**
  - Expanded clause-scoped negation window (`[^.;]{0,60}` with 64-char lookback) so coordinated negations like `"no experience with Kubernetes or PyTorch"` block both negated skills.
  - Skipped trailing-colon JD section headers (`Responsibilities:`, `Preferred:`, `Education:`) so they are not counted as requirement lines.
- **Tests executed:**
  - Safe local pure-Python suite (10 modules): **`47 passed, 0 failed`**.
  - `python -m py_compile` on `app/nlp/evidence_matcher.py`, `app/main.py`, `tests/test_evidence_matcher.py`: exit code `0`.

### Phase 03 — Resume ingestion and NLP (Completed)
- **Files created:**
  - `app/ingestion/normalizer.py` (`ExtractionStatus`, `CANONICAL_SKILL_ALIASES`, `normalize_text`, `deduplicate_lines`, `extract_canonical_skills`, `extract_numerical_info`)
  - `tests/test_ingestion_nlp_phase03.py` (6 tests covering normalization, deduplication, alias matching, false-positive guard, parser error codes, and structured segmenter output)
- **Files modified:**
  - `app/ingestion/parser.py` (10 MB size guard, explicit `DocumentProcessingError` for `EMPTY`, `FILE_TOO_LARGE`, `UNSUPPORTED_FORMAT`, `CORRUPTED`, `PASSWORD_PROTECTED`, `IMAGE_ONLY_SCANNED`; PDF/DOCX hyperlink extraction; Unicode normalization & duplicate line removal)
  - `app/schemas/resume.py` (added `normalized_text`, `extracted_skills`, `numerical_info`, `extraction_warnings` to `BulletItem`; `education_entries` and `certifications` to `ParsedResume`)
  - `app/ingestion/segmenter.py` (populates structured fields, deduplicates bullets, extracts education & certification entries)
  - `app/nlp/skill_verifier.py` (added `machine learning`/`ml`, `natural language processing`/`nlp`, `deep learning`/`dl`, separated `.net`, boundary-safe regex avoiding substring collisions)
- **Measured verification:**
  - Alias fixture check: `10/10` target aliases matched (`ML`, `NLP`, `Postgres`, `JS`, `AWS`, `sklearn`, `C++`, `C#`, `.NET`, `Node.js`); `0` false-positive hits for `go` (`"good"`) or `javascript` (`"projects"`).
  - Safe local pure-Python suite (9 modules): **`41 passed, 0 failed`**.
  - `python -m py_compile` on all 6 created/modified files: exit code `0`.
- **Known limitations / blockers:**
  - No OCR engine (e.g. Tesseract) is installed; image-only scanned PDFs raise `IMAGE_ONLY_SCANNED` (HTTP `422`) instead of receiving a low resume score.
  - Binary PDF/DOCX execution paths require installing `pymupdf` and `python-docx` in a `.venv` (Phase 16).

### Phase 02 — Architecture cleanup (Completed)
- **Files created:**
  - `app/core/__init__.py`
  - `app/core/config.py` (`Settings`, `get_settings`, `reset_settings`)
  - `app/core/exceptions.py` (`ResumeIQError`, `DocumentProcessingError`, `PermissionDeniedError`, `ResourceNotFoundError`, `ValidationGuardError`)
  - `app/core/logging_config.py` (`configure_logging`, `PIISafeFilter`)
  - `app/services/__init__.py` (explicit deprecation notice pointing to canonical replacements)
  - `pyproject.toml` (project metadata, split runtime/optional/dev dependencies, Ruff, mypy, pytest config)
  - `tests/test_core_config.py` (4 new tests)
- **Files modified:**
  - `app/db/models.py` (reads `DATABASE_URL` via `get_settings().database_url` instead of hardcoding SQLite path)
  - `app/main.py` (wired `get_settings()`, `configure_logging()`, safe CORS blocking `*` with credentials, `ResumeIQError` handler, and `RAGServiceContainer` DI replacing bare RAG globals)
  - `docs/architecture.md` (updated module map and frontend decision)
- **Duplicate functionality addressed:**
  - Marked `app/services/` explicitly as deprecated compatibility layer without deleting any code required by legacy tests.
  - Replaced scattered `os.getenv` calls in `app/main.py` and `app/db/models.py` with centralized `app/core/config.py`.
  - Frontend decision recorded: **`streamlit_app.py`** is currently the only synced interactive UI; **`frontend/`** (React 19 + Vite + TypeScript + Tailwind + Recharts) is the **recommended primary frontend for Phase 13**; `ui/app.py` is deprecated.
- **Tests executed:**
  - Safe local pure-Python suite (8 modules including `test_core_config.py`): **`35 passed, 0 failed`**.
  - `python -m py_compile` on all 8 created/modified Python files: exit code `0`.
- **Remaining technical debt:**
  - Consolidate dual scoring calculators (`RubricCalculator` + `ScoringCalculator`) in Phase 08.
  - Fix unescaped HTML XSS and `LOCATION_REDACTED` ignore list in `app/export/exporter.py` in Phase 15.
  - Add auth/authorization on `user_id`-scoped endpoints and persist `_rag_services.vector_store` across restarts in Phases 05 & 15.
  - Sync `frontend/src/types/audit.ts` and `client.ts` with new endpoints in Phase 13.
  - `ruff`, `mypy`, and full `pytest` suite require installing `.[dev]` into a `.venv`.

### Phase 01 — Repository audit (Completed)
- **Files created/updated:**
  - `docs/technical_audit.md`
  - `docs/implementation_status.md`
  - `docs/improvement_progress.md`
- **Application code modified:** None (strictly read-only audit).
- **Tests run:**
  - Counted all tests across repository: `61` test functions in `15` files.
  - Safe local pure-Python baseline run (8 modules, stubbing missing `fitz`/`docx`/`pytest`): `34 passed, 2 failed` (failures solely due to `pytest.raises` missing on minimal stub in `test_schemas.py`).
- **Key findings:**
  - Scoring drift: `README.md` and `verify_e2e_flow.py` say `70%` deterministic, while `ScoringCalculator` uses `75%` (`GENERAL`) and `80%` (`JD_MATCH`); dual calculators (`RubricCalculator` + `ScoringCalculator`) run simultaneously.
  - Heavy duplication: 3 LLM reviewers, 3 scorers, 3 parsers, 2 PII scrubbers, 2 `ResumeExporter` classes, and 3 UIs (`streamlit_app.py`, `ui/app.py`, `frontend/`).
  - Security/privacy gaps: unescaped HTML XSS in `app/export/exporter.py`, `LOCATION_REDACTED` omitted from placeholder ignore list, `allow_origins=["*"]` with `allow_credentials=True`, no auth on `user_id` routes, hardcoded SQLite URL, incomplete `PERSON`/body-location PII scrubbing.
  - `app/graph/` is tested & evaluated but **not** integrated into `app/main.py`, workflow, or UI.
  - In-memory RAG vector store resets on restart; `LLMReviewer` does not persist `response.usage_metadata` token counts.
  - Live Gemini benchmarks (Configs B & C) remain `NOT_EXECUTED` because `GEMINI_API_KEY` is unset; `0` human ratings collected.
- **Blockers for later phases:**
  - No local `.venv` installed with `requirements.txt` (`spacy`, `pymupdf`, `python-docx`, `sqlalchemy`, `sentence-transformers`, `faiss-cpu`, `google-genai`, `pytest`).
  - `GEMINI_API_KEY` unset (required only for authorized live Gemini benchmarks in Phase 11).
