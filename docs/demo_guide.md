# ResumeIQ — Interactive Demo & Version Comparison Guide

All demo files inside `examples/` represent a **100% fictional third-year Computer Science student ("Maya Chen")** applying for a Machine Learning Internship. Zero real candidate data is included, and the demo runs the **actual ResumeIQ analysis pipeline** (no hardcoded scores or mock responses).

## Demo Files (`examples/`)
- `sample_ml_resume.txt` — initial draft with mix of weak/strong bullets, unproven skills (`TensorFlow`, `Docker`), and verified skills.
- `improved_ml_resume.txt` — revised draft backed by verified metrics from `sample_evidence.json`.
- `sample_job_description.txt` — fictional ML Engineering Intern JD.
- `sample_evidence.json` — fictional experiment log and TA semester summary.
- `generate_binary_fixtures.py` — reproducible generator for `sample_ml_resume.pdf`, `sample_ml_resume.docx`, `weak_resume.docx`, and `improved_resume.docx` (run once `pymupdf` and `python-docx` are installed).

## API Demo Workflow (Fully Local Deterministic)
1. **Load fictional sample:** `GET /api/v1/demo/sample`
2. **Create demo project:** `POST /api/v1/projects`
3. **Audit v1 (`sample_ml_resume.txt`):** `POST /api/v1/projects/{project_id}/versions/audit`
4. **Audit v2 (`improved_ml_resume.txt`):** `POST /api/v1/projects/{project_id}/versions/audit`
5. **Compare versions:** `GET /api/v1/versions/diff?base_id={v1}&target_id={v2}`
   - Displays `overall_score_delta`, `pillar_deltas`, `resolved_critiques_count`, `remaining_unverified_claims_count`, and `configuration_mismatch` warnings whenever `deterministic_weight` differs between versions.
6. **Delete stored demo records:**
   - `DELETE /api/v1/versions/{version_id}`
   - `DELETE /api/v1/projects/{project_id}`
