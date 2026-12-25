# ResumeIQ — Evidence-Grounded AI Resume Intelligence

Explainable resume scoring, evidence-backed job matching, and verifiable AI-assisted feedback.

![Python](https://img.shields.io/badge/Python-3.11%2B-0F172A)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-2563EB)
![React](https://img.shields.io/badge/React-19-0F766E)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-15803D)
![Local--First](https://img.shields.io/badge/Mode-Deterministic%20%2F%20Local--Only-475569)

[Architecture](docs/architecture.md) · [Scoring](docs/scoring_methodology.md) · [RAG](docs/rag_architecture.md) · [Results](docs/experimental_results.md) · [Deployment](docs/deployment.md) · [Privacy](docs/privacy.md)

---

## Overview

Many AI resume tools invent metrics, fabricate technologies, or return opaque scores. ResumeIQ addresses this by treating the candidate's resume and uploaded supporting documents as the **sole source of truth**:

- **Problem:** Unverified LLM rewrites introduce fabricated percentages, tools, and ownership claims.
- **Intended user:** Students, interns, and engineers auditing resumes against real role descriptions.
- **Approach:** Deterministic NLP and canonical 6-pillar scoring (`75%–80%` weight) combined with local PII masking, evidence-grounded retrieval, boolean-only structured LLM evaluation, and post-generation claim verification.
- **Output:** Explainable 100-point rubric ledger, skill-to-evidence mapping, citation-backed bullet suggestions with `[bracketed placeholders]`, clarifying questions, version diffs, and DOCX/HTML exports.

> **Application preview status:** Genuine `1440×900` UI screenshots and walkthrough GIF are pending live capture (`PENDING_LIVE_CAPTURE`) on a host with Docker or full `.venv` + `node_modules`. See [docs/assets/asset_index.md](docs/assets/asset_index.md) and [scripts/capture_screenshots.py](scripts/capture_screenshots.py). No mockups or fabricated screenshots are shown.

---

## Key Features

| Feature | Implementation | Status |
| :--- | :--- | :--- |
| **Resume Parsing** | PyMuPDF multi-column bbox detection, DOCX headers/tables/hyperlinks, Unicode normalization, deduplication, typed error codes (`EMPTY`, `CORRUPTED`, `PASSWORD_PROTECTED`, `IMAGE_ONLY_SCANNED`, `FILE_TOO_LARGE`) | Integrated |
| **Skill Evidence Verification** | 6-tier classification (`DEMONSTRATED_IN_EXPERIENCE` → `NO_EVIDENCE`), alias normalization (`ML`, `NLP`, `Postgres`, `JS`, `AWS`, `sklearn`, `C++`, `C#`, `.NET`, `Node.js`), clause-scoped negation, keyword-stuffing warning | Integrated |
| **Job Matching** | Structured JD parsing (required, preferred, responsibilities, experience, education) + exact/alias/lexical/optional semantic matching | Integrated |
| **Explainable Scoring** | Canonical 6-pillar 100-point rubric with deduction ledgers (`75%` det. in `GENERAL`, `80%` det. in `JD_MATCH`/`TARGET_ROLE`) | Integrated |
| **Evidence-Grounded Retrieval** | Per-version in-memory RAG (`exact_alias`, `bm25`, `dense`, `hybrid`, `rrf`), deduplication, context budgets, `[EV_...]` citations, abstention | Integrated |
| **LLM Feedback** | Optional Gemini (`google-genai`, `temperature=0.0`), configurable batching, prompt-injection delimiters, bounded retries, token tracking | Integrated (optional key) |
| **Unsupported Claim Detection** | Wraps unbracketed numbers, currencies, multipliers, tools, certifications, durations, team sizes, ownership & deployment claims as `[VERIFY ...]` | Integrated |
| **Offline / Local-Only Mode** | `local_only=true` or unset `GEMINI_API_KEY` guarantees zero outbound API calls with explicit `ExecutionMetadata` | Integrated |
| **Version Comparison** | Tracks overall/pillar deltas, resolved critiques, remaining `[VERIFY]` claims, and `configuration_mismatch` warnings | Integrated |
| **Report Export** | Audit DOCX report, ATS-safe DOCX resume (blocks unedited placeholders in strict mode), XSS-escaped HTML summary | Integrated |
| **Bounded Workflow** | 12-stage state machine & single-orchestrator tool runner with `max_steps`, timeouts, retries, PII-free traces | Optional API |
| **Knowledge Graph (GraphRAG)** | User-isolated NetworkX multi-hop retrieval with provenance | Experimental (opt-in) |

---

## Example Analysis (Illustrative Fictional Demo Data)

From the fictional third-year CS student profile in [examples/sample_ml_resume.txt](examples/sample_ml_resume.txt):

- **Original statement:** `Worked on a machine learning project for retinal disease classification using PyTorch.`
- **Detected weakness:** Weak leading phrasing (`Worked on`) and missing measurable outcome under Google's X-Y-Z formula.
- **Supporting evidence (`examples/sample_evidence.json`):** `retinal_resnet18_experiment_log.md` (p.1) — *"Fine-tuned ResNet-18 in PyTorch on 3,200 labeled retinal fundus images... Validation AUC reached 0.91."*
- **Suggested grounded rewrite:** `Fine-tuned ResNet-18 classifier in PyTorch across 3,200 labeled fundus images, achieving 0.91 validation AUC [EV_...].`
- **Verification question:** *"Does the cited experiment log accurately reflect your personal contribution and validation split?"*

*(When supporting evidence is absent, ResumeIQ abstains and emits `[INSUFFICIENT EVIDENCE — provide supporting document or verified metric]` rather than inventing numbers.)*

---

## System Architecture

![ResumeIQ High-Level System Architecture](docs/assets/architecture/system-architecture.svg)

Full Mermaid and SVG diagrams for ingestion, RAG, verification workflow, scoring, and evaluation are documented in [docs/architecture.md](docs/architecture.md).

### How It Works
1. **Ingest & Validate** — Parse PDF/DOCX/TXT (`<=10 MB`), reject encrypted/corrupted/scanned files cleanly, normalize Unicode, deduplicate lines.
2. **Sanitize PII Locally** — Mask emails, US/international phones, URLs, US addresses, header names, and header locations before any external call.
3. **Segment & Match** — Extract canonical sections, typed bullets, education, certifications, and evidence-weighted skill matches.
4. **Retrieve Evidence** — Index resume bullets (and optional permission-confirmed candidate docs) locally and retrieve top-K chunks within a word budget.
5. **Audit & Verify** — Run `LLMReviewer` (live Gemini at `temperature=0.0` or explicit offline heuristic), compute `xyz_score` from booleans, and pass every critique through `AntiHallucinationGuard`.
6. **Score & Export** — Aggregate canonical 6-pillar scores with deduction ledgers, persist versions in SQLite, and export DOCX/HTML safely.

---

## Evidence-Grounded Retrieval

![Evidence-Grounded Retrieval Pipeline](docs/assets/architecture/rag-pipeline.svg)

- **Integrated runtime retrieval (`app/rag/`):** Supports `exact_alias`, `keyword` (BM25), `dense` (local `sentence-transformers` with explicit `deterministic_hashed_ngram` fallback), `hybrid`, and `rrf` (Reciprocal Rank Fusion). The live `/api/v1/audit/*` path uses ephemeral in-memory `hybrid` retrieval (`top_k=2`, `max_context_words=200`).
- **Experimental graph retrieval (`app/graph/`):** NetworkX `MultiDiGraph` with source provenance and bounded BFS multi-hop traversal. Kept **opt-in / separate** from the default single-resume audit path per Phase 06 evaluation. See [docs/graph_rag_evaluation.md](docs/graph_rag_evaluation.md).

---

## Explainable Scoring

![Canonical 6-Pillar Explainable Scoring Engine](docs/assets/architecture/scoring-engine.svg)

Canonical engine: [app/scoring/calculator.py](app/scoring/calculator.py) (equations & worked example in [docs/scoring_methodology.md](docs/scoring_methodology.md)).

| Pillar | Source | `GENERAL` | `JD_MATCH` / `TARGET_ROLE` |
| :--- | :--- | :---: | :---: |
| 1. Parseability & ATS Hygiene | Deterministic | `15` | `15` |
| 2. Project & Experience Depth (XYZ) | LLM / Offline Booleans | `25` | `20` |
| 3. Content Quality & Impact | Deterministic | `25` | `15` |
| 4. Skill & Role Alignment | Deterministic | `15` | `30` |
| 5. Grammar & Readability | Deterministic | `10` | `10` |
| 6. Professional Presentation | Deterministic | `10` | `10` |
| **Total (Det. / XYZ split)** | — | **`100` (`75% / 25%`)** | **`100` (`80% / 20%`)** |

> **Disclaimer:** ResumeIQ scores are **heuristic indicators** for actionable resume review. They do **not** replicate proprietary employer ATS algorithms and do **not** predict interview callbacks.

---

## LLM Reliability

ResumeIQ does **not** claim hallucination-free generation. It enforces defense-in-depth:

- **Boolean-only structured schema:** Gemini returns XYZ booleans (`has_clear_what_was_built`, `has_technical_how`, `has_measurable_outcome`), never raw 0–100 scores.
- **Data/instruction separation:** Untrusted resume and JD text wrapped in `<UNTRUSTED_RESUME_DATA>` / `<UNTRUSTED_JOB_DESCRIPTION_DATA>` with injection-pattern detection.
- **Post-generation verification:** `AntiHallucinationGuard` wraps unsupported numbers, currencies, multipliers, tools, certifications, durations, team sizes, leadership, and deployment claims as `[VERIFY ...]`.
- **No silent fallbacks:** Every response includes `ExecutionMetadata` (`provider`, `requested_model`, `actual_execution_mode`, `fallback_used`, `failure_reason`, `error_category`, `retries_used`, `prompt_tokens`, `completion_tokens`, batch coverage).

---

## Experimental Results

All saved results are generated strictly from synthetic datasets with fixed seeds. **Live Gemini benchmarks (Configs B, C, D) are `NOT_EXECUTED`** because `GEMINI_API_KEY` is unset and paid API credits were not authorized.

### 1. Guardrail Ablation (`held_out v1`, `n=90` paired rewrites)
| Rewrite Set | Condition | Unsupported Numbers | Unsupported Skills | Unsupported Claims | Factual Consistency |
| :--- | :--- | :---: | :---: | :---: | :---: |
| Invalid (adversarial) | Without guardrails | `80.0%` | `80.0%` | `50.0%` | `0.0%` |
| Invalid (adversarial) | With guardrails | **`0.0%`** | **`0.0%`** | **`0.0%`** | **`100.0%`** |
| Valid (grounded) | With guardrails | `0.0%` | `0.0%` | `0.0%` | `100.0%` |

![Guardrail Effectiveness](results/charts/03_guardrail_effectiveness.png)

### 2. Zero-Leakage 6-Strategy Retrieval Comparison (`n=9` queries, auto-built graph)
| Strategy | Precision@3 | Recall@3 | MRR | Coverage | Median / P95 (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `keyword` (exact/alias) | `0.6667` | `0.7778` | `0.7222` | `0.7778` | `3.335 / 4.359` |
| `bm25` | `0.7222` | **`1.0000`** | **`1.0000`** | **`1.0000`** | `5.861 / 7.135` |
| `dense` (local fallback) | `0.3333` | `0.8889` | `0.8889` | `0.8889` | `8.952 / 18.148` |
| `hybrid` | `0.3519` | **`1.0000`** | **`1.0000`** | **`1.0000`** | `7.904 / 13.604` |
| `graph_only` | `0.6296` | `0.7778` | `0.7222` | `0.7778` | **`1.402 / 3.851`** |
| `hybrid_plus_graph` (gated) | **`0.8519`** | **`1.0000`** | `0.9444` | **`1.0000`** | `11.851 / 24.404` |

![Retrieval Strategy Comparison](results/charts/01_retrieval_strategy_comparison.png)

### 3. Config A Offline Baseline & Failure Cases (`test_fresh_v2`, `n=60`, `12` families)
- `has_y` (measurable outcome): Precision `1.000`, Recall `0.750`, **Macro-F1 `0.8991`** (`5` FN rows: bare integer counts like `"6 stateless services"` missed regex unit list).
- `has_z` (technical how): Precision `0.727`, Recall `1.000`, **Macro-F1 `0.6210`** (`15` FP rows: substring `"on"` matched `"worked on"` and `"detecti**on**"`).
- `has_x` (what built): Accuracy `1.000`, Macro-F1 `0.500` (all `12` randomly assigned families were positive).
- Full details: [docs/experimental_results.md](docs/experimental_results.md), [docs/error_analysis.md](docs/error_analysis.md), [docs/visualization_index.md](docs/visualization_index.md).

![Hybrid vs Graph Tradeoff](results/charts/06_graph_vs_hybrid_tradeoff.png)

---

## Technology Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| Backend API | FastAPI, Uvicorn, Pydantic v2 | Typed REST API, validation, OpenAPI docs |
| Document Parsing | PyMuPDF (`fitz`), `python-docx` | PDF bbox reading order, DOCX tables/headers/hyperlinks |
| NLP & Retrieval | spaCy (optional), `sentence-transformers` (optional), NumPy, FAISS (optional), NetworkX | Local PII NER, embeddings, vector search, multi-hop graph |
| LLM Integration | `google-genai` (optional) | Structured Gemini calls at `temperature=0.0` |
| Persistence | SQLAlchemy, SQLite | Projects, versions, decisions, legacy audit records |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS, Recharts, TanStack Query | Primary web interface (`frontend/`) |
| Quality & Ops | pytest, Ruff, mypy, GitHub Actions, Docker Compose | Testing, linting, CI, reproducible containers |

---

## Quick Start (Docker)

Runs immediately in deterministic local-only mode without `GEMINI_API_KEY`:
```bash
cp .env.example .env
docker compose up --build
```
- Frontend: `http://localhost:3000`
- Backend Swagger Docs: `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/health`

*(Note: Docker was unavailable on the audit host, so live image builds should be verified on a Docker-enabled machine.)*

---

## Local Installation

Requires **Python 3.11+** (and Node 20+ for the React frontend).

<details>
<summary>Windows PowerShell</summary>

```powershell
git clone https://github.com/vaibhcodes/resume-iq.git
cd resume-iq
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
</details>

<details>
<summary>Linux / macOS</summary>

```bash
git clone https://github.com/vaibhcodes/resume-iq.git
cd resume-iq
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
</details>

Start the primary React frontend (in a second terminal):
```bash
cd frontend
npm install
npm run dev
```
Alternative active Python UI: `streamlit run streamlit_app.py --server.port 8501`.

---

## Configuration

| Variable | Purpose | Required | Default |
| :--- | :--- | :---: | :--- |
| `GEMINI_API_KEY` | Enables live Gemini calls (blank = local-only) | No | `""` |
| `GEMINI_MODEL` | Gemini model identifier | No | `gemini-2.5-flash` |
| `LLM_BATCH_SIZE` | Bullets processed per LLM batch | No | `10` |
| `DATABASE_URL` | SQLAlchemy connection string | No | `sqlite:///./resumeiq.db` |
| `CORS_ORIGINS` | Allowed browser origins (comma-separated) | No | `localhost:5173,8501` |
| `RAG_STORAGE_DIR` | Local RAG persistence directory | No | `./data/rag_index` |
| `RAG_MIN_EVIDENCE_SCORE` | Abstention score threshold | No | `0.25` |
| `WORKFLOW_MAX_STEPS` | Hard tool-call budget for orchestrator | No | `12` |
| `WORKFLOW_TOOL_TIMEOUT_S` | Per-tool execution timeout (seconds) | No | `5.0` |
| `WORKFLOW_MAX_RETRIES` | Bounded transient retry count | No | `1` |

---

## API Documentation

Interactive Swagger UI: `http://127.0.0.1:8000/docs`. Key endpoints:
- `GET /health`
- `GET /api/v1/demo/sample`
- `POST /api/v1/audit/text`, `POST /api/v1/audit/upload`
- `POST /api/v1/skills/verify-evidence`
- `POST /api/v1/rag/documents/ingest`, `GET /api/v1/rag/documents/{user_id}`, `DELETE /api/v1/rag/documents/{user_id}/{doc_id}`, `POST /api/v1/rag/retrieve`
- `POST /api/v1/workflow/evaluate`
- `POST /api/v1/projects`, `GET /api/v1/versions/diff`, `DELETE /api/v1/projects/{project_id}`, `DELETE /api/v1/versions/{version_id}`

Example request:
```bash
curl -X POST http://127.0.0.1:8000/api/v1/audit/text \
  -H "Content-Type: application/json" \
  -d '{"resume_text":"EXPERIENCE\n- Built Python API.","mode":"GENERAL","local_only":true}'
```

---

## Testing & Reproducing Experiments

- **Repository test inventory:** `106` test functions across `25` files.
- **Local verification:** `76` pure-Python tests passed with `0` failures and `0` syntax errors across `app/`, `evaluation/`, and `tests/`. Full `pytest --cov=app`, `ruff`, and `mypy` require installing dev tools into a `.venv`. GitHub Actions CI is configured in [.github/workflows/ci.yml](.github/workflows/ci.yml) (not yet remotely executed).

```bash
pytest tests/ --cov=app
python evaluation/validate_dataset.py
python -m evaluation.run_benchmark --split held_out --smoke-test --repeats 1
python -m evaluation.run_phase11_experiments
python -m evaluation.evaluate_retrieval
python -m evaluation.evaluate_graph_phase06
python evaluation/generate_charts.py
```

---

## Repository Structure

```text
resume-iq/
├── app/
│   ├── core/        # Centralized Settings, domain exceptions, PII-safe logging
│   ├── ingestion/   # PDF/DOCX parser, normalizer, PIIScrubber, segmenter
│   ├── nlp/         # Lexical analyzer, skill verifier, evidence & JD matcher
│   ├── rag/         # Chunker, embeddings, vector store, 5-mode retrieval, citations
│   ├── graph/       # Experimental NetworkX knowledge graph & gated retriever
│   ├── auditor/     # Active LLMReviewer & AntiHallucinationGuard
│   ├── scoring/     # Canonical 6-pillar calculator & version diff engine
│   ├── workflow/    # Bounded tool orchestrator & 12-stage state machine
│   ├── export/      # DOCX & XSS-escaped HTML exporters
│   ├── db/          # SQLAlchemy models & repository
│   └── main.py      # FastAPI application entrypoint
├── frontend/        # Primary React 19 + TypeScript + Vite UI
├── streamlit_app.py # Secondary active Python UI
├── examples/        # 100% fictional ML intern demo fixtures
├── evaluation/      # Datasets v1/v2, validator, benchmark & chart scripts
├── results/         # Saved JSON/CSV summaries & generated PNG/SVG charts
├── scripts/         # Diagram & Playwright screenshot generators
├── docs/            # Architecture, audit, methodology, privacy & deployment docs
└── tests/           # 25 test modules (106 test functions)
```

---

## Privacy, Limitations & Documentation

Local PII masking is **partial**, not complete anonymization (see [docs/privacy.md](docs/privacy.md) and [docs/security_considerations.md](docs/security_considerations.md)).

| Document | Contents |
| :--- | :--- |
| [docs/architecture.md](docs/architecture.md) | 6 Mermaid + SVG diagrams |
| [docs/technical_audit.md](docs/technical_audit.md) | Phase 01 findings & baseline scorecard |
| [docs/scoring_methodology.md](docs/scoring_methodology.md) | Weights, equations, worked example |
| [docs/rag_architecture.md](docs/rag_architecture.md) | Live RAG wiring & citation validation |
| [docs/graph_rag_evaluation.md](docs/graph_rag_evaluation.md) | 6-strategy zero-leakage comparison |
| [docs/experimental_results.md](docs/experimental_results.md) | Verified metrics & execution status |
| [docs/error_analysis.md](docs/error_analysis.md) | Concrete FP/FN failure analysis |
| [docs/dataset_card.md](docs/dataset_card.md) | v2 dataset provenance & splits |
| [docs/deployment.md](docs/deployment.md) | Docker, local setup & public checklist |
| [docs/improvement_progress.md](docs/improvement_progress.md) | 21-phase execution tracker |

### Future Improvements
- Execute live Gemini Configs B, C, and D with verified pricing and collect human ratings via `evaluation/human_evaluation_template.csv`.
- Fix the `has_z` substring bug (`"on"` inside `"detection"`) and bare-integer `has_y` counts identified in [docs/error_analysis.md](docs/error_analysis.md).
- Add authentication, managed PostgreSQL, TLS, and rate limiting before any multi-user public deployment.
- Capture live `1440×900` screenshots using `scripts/capture_screenshots.py`.

## Contributing and License
No `CONTRIBUTING.md` or `LICENSE` file is currently present in this repository. Please contact the repository owner before redistributing or deploying externally.
