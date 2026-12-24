# ResumeIQ — Implementation Status

| Component / Capability | Status | Notes |
| :--- | :---: | :--- |
| PDF/DOCX Parsing (`app/ingestion/parser.py`) | Implemented | Multi-column bbox detection and DOCX header/table extraction |
| Local PII Scrubbing (`app/ingestion/pii_scrubber.py`) | Implemented (Partial) | Masks emails, phones, URLs, US addresses, and header GPE/LOC; does not mask `PERSON` names or body locations |
| JD PII Scrubbing before Gemini (`app/auditor/llm_reviewer.py`) | **Implemented (New)** | Scrubs `job_description` via `PIIScrubber.scrub()` before calling Gemini |
| Section Segmentation (`app/ingestion/segmenter.py`) | Implemented | Canonical sections and typed `BulletItem` list |
| Lexical NLP (`app/nlp/lexical_analyzer.py`) | Implemented | spaCy POS tagging with regex fallback when `en_core_web_sm` is absent |
| Cross-Section Skill Verification (`app/nlp/skill_verifier.py`) | Implemented | Alias-aware `PROVEN_IN_WORK` vs `UNPROVEN_CLAIM` |
| Two-Tier JD & Role Matching (`app/nlp/jd_matcher.py`) | Implemented | Exact/alias matching + `sentence-transformers` cosine similarity with token-overlap fallback |
| Active LLM Reviewer (`app/auditor/llm_reviewer.py`) | **Updated** | Configurable batch processing, full bullet coverage, deterministic `xyz_score`, verbatim text restoration, `temperature=0.0` |
| Explicit Execution Metadata (`app/schemas/audit.py`) | **Implemented (New)** | Replaces silent fallback with `ExecutionMode` and `ExecutionMetadata` |
| Anti-Hallucination Guard (`app/auditor/hallucination_guard.py`) | **Updated** | Handles currencies, parenthesized `%`, multipliers, durations, `C++`/`C#`, and unsupported achievement claims |
| 6-Pillar Scoring (`app/scoring/calculator.py`) | **Updated** | Reports true `deterministic_ratio` (`0.75` GENERAL, `0.80` JD_MATCH) and fixes `profile_mode` |
| Secondary 5-Category Rubric (`app/scoring/rubric_calculator.py`) | Implemented | Still called alongside `ScoringCalculator` in `app/main.py` for `deterministic_score` |
| SQLite Persistence & Versioning (`app/db/`) | Implemented | Projects, versions, bullet decisions, legacy audit tables |
| DOCX & HTML Export (`app/export/`) | Implemented | Audit report DOCX, ATS DOCX with placeholder check, HTML summary |
| Streamlit UI (`streamlit_app.py`) | **Updated** | Displays explicit execution metadata banner and actual deterministic/LLM weights |
| Legacy `app/services/*` & `app/auditor/rubric_auditor.py` | Retained (Deprecated) | Left in place to avoid breaking existing tests; not called by runtime API |
| Empirical Human-Judgment Calibration | Not Implemented | No labeled dataset or correlation benchmark |
| RAG / Autonomous Agents | Out of Scope | Explicitly excluded from this phase |
