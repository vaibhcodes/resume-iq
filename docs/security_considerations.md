# ResumeIQ — Security Considerations

## Defenses Implemented (Local Single-User Deployment)
- **HTML Export XSS Fixed:** `ResumeExporter.export_html_summary()` ([exporter.py](file:///d:/resume-iq/app/export/exporter.py)) escapes all dynamic fields (`candidate_name`, `category_name`, `deductions_ledger`, `scrubbed_text`) with `html.escape()`.
- **Export Placeholder Ignore List Fixed:** `LOCATION_REDACTED` and `NAME_REDACTED` are ignored alongside other PII tokens so masked resumes are not falsely blocked.
- **Restricted CORS:** `Settings.cors_origins_list` defaults to localhost dev origins only; `allow_credentials` is automatically forced to `False` if wildcard `*` is ever configured.
- **Document & Input Limits:** `10 MB` upload cap (`DocumentParser.MAX_FILE_SIZE_BYTES`), `50,000` char resume limit, `25,000` char JD limit, strict format validation (`PDF`, `DOCX`, `TXT`, `MD`), encrypted/corrupted/scanned PDF rejection.
- **Prompt Injection Defense:** Untrusted resume & JD text wrapped in `<UNTRUSTED_RESUME_DATA>` / `<UNTRUSTED_JOB_DESCRIPTION_DATA>` delimiters; injection signatures counted in `ExecutionMetadata.injection_signals_detected`.
- **User Isolation:** `LocalVectorStore` and `ResumeKnowledgeGraph` enforce `user_id` partitioning on insert, search, and edge creation.

## Controls Required Before Any Multi-User Public Deployment
1. **Authentication & Authorization:** Replace caller-supplied `user_id` with verified session/JWT identity on all `/api/v1/*` routes.
2. **Rate Limiting & Abuse Protection:** Add per-IP/per-user rate limits on upload and LLM endpoints.
3. **Transport & Storage Encryption:** Terminate TLS (HTTPS) and encrypt databases/object storage at rest.
4. **File Malware Scanning & Sandboxed Parsing:** Scan uploaded PDFs/DOCX files and isolate parsing workers in resource-capped containers.
5. **Audit Retention Policy:** Add automatic TTL expiration and hard deletion of raw uploaded text.
