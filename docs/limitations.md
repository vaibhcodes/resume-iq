# ResumeIQ — Known Limitations

1. **No Empirical Calibration Against Human Judgments:**
   ResumeIQ scores, pillar weights (15/25/25/15/10/10 in `GENERAL`, 15/20/15/30/10/10 in `JD_MATCH`), and thresholds (e.g., ≥60% quantified bullets, ≥75% strong action verbs) are heuristic rules rather than empirically validated predictors of recruiter ratings or interview callbacks.

2. **PII Redaction Coverage Gaps:**
   - Candidate full names (`PERSON` entities) are not currently scrubbed by `PIIScrubber`.
   - spaCy `GPE`/`LOC` NER only inspects the first 600 characters of text; locations mentioned later in experience bullets may remain unredacted.
   - Non-US postal codes and international street address formats may not match `ADDRESS_REGEX`.

3. **Hallucination Guard Is Rule-Based, Not Semantic:**
   `AntiHallucinationGuard` uses regex patterns, a static technology lexicon, and a curated list of unsupported achievement phrases. Paraphrased fabrications, subtle scope exaggerations (e.g., "owned" when the original said "contributed to"), or obscure technologies outside the lexicon can still pass through without `[VERIFY]` tagging.

4. **Dual Scoring Calculators Still Active in `app/main.py`:**
   `app/main.py` executes both `RubricCalculator` (5-category 100-point rubric) and `ScoringCalculator` (6-pillar 100-point rubric). `composite_score` comes from `ScoringCalculator` while `deterministic_score` comes from `RubricCalculator`. Consolidating to a single canonical scoring engine is recommended as a follow-up cleanup.

5. **Legacy Modules Retained for Test Compatibility:**
   `app/auditor/rubric_auditor.py`, `app/services/llm_auditor.py`, `app/services/parser.py`, `app/services/pii_redactor.py`, `app/services/deterministic_scorer.py`, and `app/schemas/audit_schemas.py` remain in the repository because existing tests import them directly. They are not used by the active FastAPI application.

6. **Database Configuration:**
   `app/db/models.py` hardcodes `sqlite:///./resumeiq.db` rather than reading `DATABASE_URL` from the environment, and `app/main.py` uses permissive CORS (`allow_origins=["*"]`).

7. **Environment Dependency Check:**
   No local `.venv` was present in `d:\resume-iq` during this audit; full end-to-end pytest execution across optional heavy dependencies (`spacy`, `pymupdf`, `python-docx`, `sqlalchemy`, `sentence-transformers`, `google-genai`) requires creating a virtual environment and installing `requirements.txt`.

8. **Frontend Type Alignment:**
   `frontend/src/types/audit.ts` should be updated if the React frontend needs to consume the new `execution_metadata` object returned by `ComprehensiveAuditResponse`.
