"""
DEPRECATED compatibility package.

All active production modules live under:
  - app/ingestion/  (replaces app/services/parser.py, app/services/pii_redactor.py)
  - app/scoring/    (replaces app/services/deterministic_scorer.py)
  - app/auditor/    (replaces app/services/llm_auditor.py)
  - app/schemas/audit.py (replaces app/schemas/audit_schemas.py)

Retained strictly so legacy unit tests remain backward compatible.
Do not add new runtime dependencies on app/services/.
"""
