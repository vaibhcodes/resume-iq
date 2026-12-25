# ResumeIQ — Implementation Status Classification

Classified strictly per the Phase 01 audit criteria (`Implemented and integrated`, `Implemented but optional`, `Experimental`, `Deprecated`, `Incomplete`, `Missing`).

| Capability / Module | Classification | Location | Notes |
| :--- | :--- | :--- | :--- |
| PDF/DOCX/TXT ingestion & layout warnings | **Implemented and integrated** | `app/ingestion/parser.py` | Multi-column bbox detection & DOCX header/table extraction used by `app/main.py`. |
| Section segmentation & bullet extraction | **Implemented and integrated** | `app/ingestion/segmenter.py` | Used by `app/main.py` and `app/workflow/tools.py`. |
| Local regex + header GPE/LOC PII scrubber | **Implemented and integrated** | `app/ingestion/pii_scrubber.py` | Scrubs emails, phones, URLs, US addresses, header locations; misses `PERSON` and body locations. |
| Lexical NLP (verbs, passive voice, metrics) | **Implemented and integrated** | `app/nlp/lexical_analyzer.py` | Uses spaCy POS when installed, regex fallback otherwise. |
| Cross-section skill verification | **Implemented and integrated** | `app/nlp/skill_verifier.py` | Alias-aware `PROVEN_IN_WORK` vs `UNPROVEN_CLAIM`. |
| Two-tier role & JD matching | **Implemented and integrated** | `app/nlp/jd_matcher.py`, `semantic_matcher.py` | Uses `role_benchmarks.json`; `sentence-transformers` optional with token-overlap fallback. |
| Active LLM reviewer + batching + `ExecutionMetadata` | **Implemented and integrated** | `app/auditor/llm_reviewer.py` | Live Gemini `temperature=0.0` (when key set) + explicit offline fallback; token counts not persisted yet. |
| Anti-Hallucination Guard | **Implemented and integrated** | `app/auditor/hallucination_guard.py` | Enforced on `LLMReviewer`, RAG grounding, and workflow validation. |
| 6-pillar scoring calculator | **Implemented and integrated** | `app/scoring/calculator.py` | Primary `composite_score` & `sub_scores` (`0.75` GENERAL / `0.80` JD_MATCH). |
| 5-category rubric calculator | **Implemented and integrated** | `app/scoring/rubric_calculator.py` | Secondary duplicate calculator still called for `deterministic_score` and `breakdown`. |
| SQLite persistence & version diffing | **Implemented and integrated** | `app/db/`, `app/scoring/version_diff.py` | Hardcoded `sqlite:///./resumeiq.db`; ignores `DATABASE_URL`. |
| DOCX audit report & ATS DOCX export | **Implemented and integrated** | `app/export/docx_exporter.py`, `exporter.py` | Duplicate `ResumeExporter` class names; `LOCATION_REDACTED` not ignored. |
| HTML summary export | **Incomplete** | `app/export/exporter.py` | Missing `html.escape()` → XSS vulnerability. |
| Evidence-grounded RAG (`app/rag/`) | **Implemented but optional** | `app/rag/`, `/api/v1/rag/*`, `streamlit_app.py` | Works standalone via API/Streamlit, in-memory only, not wired into main `/api/v1/audit/*` flow. |
| Bounded tool-using workflow (`app/workflow/`) | **Implemented but optional** | `app/workflow/`, `/api/v1/workflow/evaluate`, `streamlit_app.py` | Works standalone with deterministic conditional planner; no live Gemini function-calling planner yet. |
| NetworkX knowledge graph & GraphRAG | **Experimental** | `app/graph/`, `evaluation/evaluate_graph_rag.py` | Tested locally with multi-hop synthetic dataset; **not integrated** into `app/main.py`, workflow, or UI. |
| Streamlit primary workbench | **Implemented and integrated** | `streamlit_app.py` | Includes audit view, execution metadata banner, Evidence Vault (RAG), and workflow history. |
| Alternate Streamlit UI | **Deprecated** | `ui/app.py` | 861-line duplicate UI overlapping `streamlit_app.py`. |
| React/Vite/TS frontend | **Incomplete** | `frontend/` | Built against legacy audit/project endpoints; missing `execution_metadata`, RAG, workflow, and GraphRAG. |
| Legacy LLM auditor (`LLMRubricAuditor`) | **Deprecated** | `app/auditor/rubric_auditor.py` | Not called at runtime; lacks `AntiHallucinationGuard`. |
| Legacy LLM service (`LLMAuditor`) | **Deprecated** | `app/services/llm_auditor.py` | Not called at runtime; violates no-raw-LLM-score rule. |
| Legacy services (`parser`, `pii_redactor`, `deterministic_scorer`) | **Deprecated** | `app/services/` | Kept only for legacy unit tests. |
| Legacy schemas (`audit_schemas.py`) | **Deprecated** | `app/schemas/audit_schemas.py` | Imported only by legacy `app/services/llm_auditor.py`. |
| Unused ingestion orchestrator | **Deprecated** | `app/ingestion/pipeline.py` | Unused at runtime. |
| Synthetic evaluation framework (120 examples) | **Experimental** | `evaluation/`, `results/` | Config A + guardrail ablation executed; live Gemini Configs B & C `NOT_EXECUTED`. |
| Human-judgment calibration & ratings | **Missing** | `evaluation/human_evaluation_template.csv` | Template exists; `0` human ratings collected. |
| Authentication / per-user authorization | **Missing** | — | Caller-supplied `user_id` is trusted without auth. |
| Persistent vector store (across restarts) | **Incomplete** | `app/rag/vector_store.py` | Save/load methods exist on class, not wired into `app/main.py`. |
| GitHub Actions CI/CD | **Missing** | — | No `.github/workflows/`. |
| Docker / Compose deployment | **Missing** | — | No `Dockerfile` or `docker-compose.yml`. |
| README accuracy & modern diagrams | **Incomplete** | `README.md` | Still cites `70%` deterministic and `40` tests; omits RAG, workflow, GraphRAG, and React UI. |
