# ResumeIQ — Privacy & Data Handling

## Important Notice
ResumeIQ's local PII scrubber performs **partial masking**, **NOT guaranteed complete anonymization**. Free-form resume prose can still contain identifying details (unusual names, rare employer/project titles, body-text locations, or non-US street addresses).

## What Is Scrubbed Locally Before Any External Call
`PIIScrubber.scrub()` ([pii_scrubber.py](file:///d:/resume-iq/app/ingestion/pii_scrubber.py)) masks locally:
- Email addresses → `[EMAIL_REDACTED]`
- US & international phone numbers → `[PHONE_REDACTED]`
- LinkedIn/GitHub/generic URLs → `[URL_REDACTED]`
- US street addresses & PO boxes → `[ADDRESS_REDACTED]`
- Header candidate name heuristic (plus spaCy `PERSON` when `en_core_web_sm` is loaded) → `[NAME_REDACTED]`
- Header locations (when spaCy `en_core_web_sm` is loaded, first 600 chars) → `[LOCATION_REDACTED]`
- Job descriptions are also scrubbed before Gemini prompts.

## Local-Only Processing Mode
Pass `"local_only": true` to `POST /api/v1/audit/text` (or leave `GEMINI_API_KEY` blank in `.env`) to guarantee **zero outbound LLM API calls**.

## Logs, Storage & Deletion
- `PIISafeFilter` ([logging_config.py](file:///d:/resume-iq/app/core/logging_config.py)) masks email/phone tokens from log output; raw resumes and JDs are excluded from normal workflow traces.
- Local SQLite persistence (`DATABASE_URL`, default `sqlite:///./resumeiq.db`) stores uploaded resumes, scrubbed previews, audit reports, and version history locally.
- Users can delete stored records via `DELETE /api/v1/versions/{version_id}`, `DELETE /api/v1/projects/{project_id}`, and `DELETE /api/v1/rag/documents/{user_id}/{doc_id}`.
