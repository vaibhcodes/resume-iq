# ResumeIQ — Comprehensive Architecture & Verification

ResumeIQ is an AI-powered resume auditor and job-match optimizer designed with strict non-hallucination guardrails, a deterministic-first scoring architecture (70% weight), and local PII sanitization.

---

## 🛡️ Core Product Guardrails

| Guardrail | Status | Verification & Implementation |
| :--- | :---: | :--- |
| **Audit, Never Fabricate** | ✅ Enforced | [app/auditor/hallucination_guard.py](file:///d:/RESUME%20IQ/app/auditor/hallucination_guard.py): Deterministic Python post-processor intercepts unbracketed numbers, percentages, or unseen tools and wraps them in `[VERIFY: ...]` tags. |
| **Bracketed Placeholders Only** | ✅ Enforced | [app/schemas/audit.py](file:///d:/RESUME%20IQ/app/schemas/audit.py): Pydantic validators reject or sanitize any rewrite missing `[...]` notation, pairing each with a candidate clarifying question. |
| **Deterministic First (70%)** | ✅ Enforced | [app/scoring/rubric_calculator.py](file:///d:/RESUME%20IQ/app/scoring/rubric_calculator.py): 100-point transparent rubric (Impact/Quantification 25 pts, Action Verbs 25 pts, Skill Proof 20 pts, Structure 15 pts, JD Match 15 pts). |
| **Local PII Redaction** | ✅ Enforced | [app/ingestion/pii_scrubber.py](file:///d:/RESUME%20IQ/app/ingestion/pii_scrubber.py): Pre-LLM masking of emails, phones, URLs, and physical addresses, extracting a `ContactCompleteness` ledger. |

---

## 🏗️ Repository Architecture

```
d:/RESUME IQ/
├── app/
│   ├── schemas/              # Pydantic v2 domain schemas (resume.py, audit.py)
│   ├── ingestion/            # PyMuPDF bbox multi-column detection, python-docx table/header extraction, PII scrubber
│   ├── nlp/                  # spaCy POS action verb tagger, passive voice detector, verb repetition, two-tier JD matcher
│   ├── scoring/              # 100-point transparent rubric calculator with deduction ledgers
│   ├── auditor/              # Google XYZ accomplishment formula auditor & AntiHallucinationGuard post-processor
│   ├── export/               # DOCX audit summary report & resume renderer
│   ├── db/                   # SQLAlchemy SQLite models (resumes, audit_records, bullet_revisions)
│   └── main.py               # FastAPI backend with REST endpoints
├── streamlit_app.py          # Interactive workbench with Target-Role selection, diff cards, & DOCX export
├── requirements.txt          # Pinned project dependencies
└── tests/                    # 40 unit & integration tests covering all modules
```

---

## 🚀 Running the Services

### 1. Run Complete Test Suite
```powershell
.\.venv\Scripts\python.exe -m pytest tests/
```

### 2. Launch FastAPI Backend
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
- Interactive API Documentation: `http://127.0.0.1:8000/docs`

### 3. Launch Streamlit Workbench UI
```powershell
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py --server.port 8501
```
- Open in Browser: `http://localhost:8501`
