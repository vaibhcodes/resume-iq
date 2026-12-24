# ResumeIQ — System Architecture

## Overview

ResumeIQ is a deterministic-first resume auditing and job-match optimization platform built with FastAPI, Pydantic v2, spaCy, sentence-transformers, Google GenAI (`google-genai`), SQLAlchemy/SQLite, and dual UIs (Streamlit + React/Vite frontend).

## Active Runtime Flow (`app/main.py`)

```mermaid
flowchart TD
    A[Client: Streamlit / React / REST] -->|POST /api/v1/audit/text or /upload| B[FastAPI: app/main.py]
    B --> C[DocumentParser: app/ingestion/parser.py]
    C --> D[PIIScrubber: app/ingestion/pii_scrubber.py]
    D --> E[ResumeSegmenter: app/ingestion/segmenter.py]
    E --> F[JobDescriptionMatcher: app/nlp/jd_matcher.py]
    E --> G[RubricCalculator: app/scoring/rubric_calculator.py]
    E --> H[LLMReviewer: app/auditor/llm_reviewer.py]
    H -->|PII-scrubbed JD + Batched Bullets| I[Google Gemini API / temperature=0.0]
    I -->|Structured JSON Booleans| J[compute_xyz_score + AntiHallucinationGuard]
    H -->|On Missing Client or Error| K[Offline Heuristic Fallback + ExecutionMetadata]
    K --> J
    F --> L[ScoringCalculator: app/scoring/calculator.py]
    J --> L
    G --> M[(SQLite via SQLAlchemy)]
    L --> M
    M --> N[ComprehensiveAuditResponse + ExecutionMetadata]
```

## Module Map

### Active Production Modules
| Layer | Module | Responsibility |
| :--- | :--- | :--- |
| API | `app/main.py` | FastAPI application, audit orchestration, projects, versioning, rescoring, diffing, DOCX/HTML export |
| Ingestion | `app/ingestion/parser.py` | PyMuPDF multi-column bbox layout detection and `python-docx` paragraph/header/table extraction |
| Privacy | `app/ingestion/pii_scrubber.py` | Local regex + spaCy header GPE/LOC PII masking and `ContactCompleteness` ledger |
| Segmentation | `app/ingestion/segmenter.py` | Canonical section partitioning and `BulletItem` extraction |
| NLP | `app/nlp/lexical_analyzer.py` | spaCy POS action verb tagging, passive phrase detection, metric extraction, verb repetition |
| NLP | `app/nlp/skill_verifier.py` | Cross-section skill verification (`PROVEN_IN_WORK` vs `UNPROVEN_CLAIM`) with alias table |
| NLP | `app/nlp/semantic_matcher.py` | `sentence-transformers` (`all-MiniLM-L6-v2`) cosine similarity with token-overlap fallback |
| NLP | `app/nlp/jd_matcher.py` | Two-tier target-role and job-description matching using `app/nlp/role_benchmarks.json` |
| LLM Auditor | `app/auditor/llm_reviewer.py` | Active Gemini reviewer using `google-genai`, configurable batching, PII-scrubbed JD, deterministic `xyz_score`, and explicit `ExecutionMetadata` |
| Guardrail | `app/auditor/hallucination_guard.py` | Deterministic post-processor wrapping unbracketed numbers, currencies, multipliers, tools, and unsupported achievement claims |
| Scoring | `app/scoring/calculator.py` | Active 6-pillar 100-point rubric (`GENERAL`: 75% det / 25% LLM; `JD_MATCH`/`TARGET_ROLE`: 80% det / 20% LLM) |
| Scoring | `app/scoring/rubric_calculator.py` | Secondary 5-category deterministic 100-point rubric (still stored in `AuditRecord.breakdown` and returned as `deterministic_score`) |
| Versioning | `app/scoring/version_diff.py` | Pillar deltas, critique resolution tracking, and word-level diffs between `ResumeVersion` records |
| Schemas | `app/schemas/resume.py`, `app/schemas/audit.py` | Pydantic v2 domain models including `ExecutionMode` and `ExecutionMetadata` |
| Persistence | `app/db/models.py`, `app/db/repository.py` | SQLite (`sqlite:///./resumeiq.db`) via SQLAlchemy 2.x |
| Export | `app/export/docx_exporter.py`, `app/export/exporter.py` | Audit summary DOCX export, ATS DOCX resume export with placeholder check, and HTML summary |
| UI | `streamlit_app.py`, `ui/app.py`, `frontend/` | Streamlit workbench and React/TypeScript frontend |

### Legacy / Overlapping Modules (Not Called by `app/main.py`)
| Legacy Module | Superseded By | Status |
| :--- | :--- | :--- |
| `app/auditor/rubric_auditor.py` (`LLMRubricAuditor`) | `app/auditor/llm_reviewer.py` | Exported in `app/auditor/__init__.py` and tested in `tests/test_scoring_and_auditor.py`; unused at runtime |
| `app/services/llm_auditor.py` (`LLMAuditor`) | `app/auditor/llm_reviewer.py` | Uses `app/schemas/audit_schemas.py`; tested in `tests/test_llm_auditor.py`; unused at runtime |
| `app/services/parser.py` | `app/ingestion/parser.py` + `segmenter.py` | Imported only by legacy `app/services/llm_auditor.py` |
| `app/services/pii_redactor.py` | `app/ingestion/pii_scrubber.py` | Tested in `tests/test_pii_redactor.py`; unused at runtime |
| `app/services/deterministic_scorer.py` | `app/scoring/calculator.py` + `rubric_calculator.py` | Tested in `tests/test_deterministic_scorer.py`; unused at runtime |
| `app/schemas/audit_schemas.py` | `app/schemas/audit.py` | Imported only by legacy `app/services/llm_auditor.py` |
| `app/ingestion/pipeline.py` | `app/main.py` orchestrator | Unused by API; 3-tuple unpacking bug fixed during this audit |

## Scoring Weight Consistency

After this audit, `ScoringCalculator.calculate_6_pillars` computes `deterministic_ratio` directly from the pillar weights rather than hardcoding `0.70`:

| Mode | Deterministic Pillars (1, 3, 4, 5, 6) | LLM XYZ Pillar (2) | `deterministic_weight` | `llm_weight` |
| :--- | :---: | :---: | :---: | :---: |
| `GENERAL` | 15 + 25 + 15 + 10 + 10 = **75 pts** | **25 pts** | `0.75` | `0.25` |
| `JD_MATCH` / `TARGET_ROLE` | 15 + 15 + 30 + 10 + 10 = **80 pts** | **20 pts** | `0.80` | `0.20` |

Note that `Pillar 2` only depends on the Gemini API when `actual_execution_mode` is `LIVE_LLM` or `PARTIAL_FALLBACK`. In `OFFLINE_NO_CLIENT` or `OFFLINE_FALLBACK` modes, 100% of scoring is computed deterministically by local Python rules.
