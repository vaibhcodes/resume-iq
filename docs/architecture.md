# ResumeIQ — System Architecture & Technical Diagrams

All diagrams reflect the **actual runtime implementation**. Vector SVGs are generated deterministically by [generate_diagrams.py](file:///d:/resume-iq/scripts/generate_diagrams.py) into `docs/assets/architecture/`.

> **Recommended Diagrams for README (Phase 20):** `system-architecture.svg` and `scoring-engine.svg` (plus Mermaid Diagram 1 inline).

---

## 1. High-Level System Architecture
SVG: `docs/assets/architecture/system-architecture.svg` | Sources: [main.py](../app/main.py), [config.py](../app/core/config.py), [llm_reviewer.py](../app/auditor/llm_reviewer.py)

```mermaid
flowchart LR
    U[User / Browser] --> FE["Frontend (React or Streamlit)"]
    FE --> API["FastAPI (app/main.py)"]
    subgraph LOCAL["Local Processing Boundary"]
        API --> ING["Ingestion & PII Scrub"]
        API --> NLP["NLP & Evidence RAG"]
        API --> SCR["6-Pillar Scoring"]
        NLP --> VG["AntiHallucinationGuard"]
        VG --> DB["SQLite & DOCX/HTML Export"]
        SCR --> DB
    end
    VG -. "Scrubbed data only (optional)" .-> GEM["Gemini API (temp=0.0)"]
    GEM -. "Boolean JSON" .-> VG
```

## 2. Resume Processing Pipeline
SVG: `docs/assets/architecture/resume-processing.svg` | Sources: [parser.py](../app/ingestion/parser.py), [normalizer.py](../app/ingestion/normalizer.py), [pii_scrubber.py](../app/ingestion/pii_scrubber.py), [segmenter.py](../app/ingestion/segmenter.py)

```mermaid
flowchart LR
    A["PDF / DOCX / TXT (<=10 MB)"] --> B["DocumentParser (bbox & tables)"]
    B --> C["Normalizer (NFKC + dedup)"]
    C --> D["PIIScrubber (local masking)"]
    D --> E["ResumeSegmenter"]
    E --> F["ParsedResume (skills + numbers)"]
```

## 3. Evidence-Grounded Retrieval (RAG)
SVG: `docs/assets/architecture/rag-pipeline.svg` | Sources: [chunking.py](../app/rag/chunking.py), [retrieval.py](../app/rag/retrieval.py), [citations.py](../app/rag/citations.py)

```mermaid
flowchart LR
    A["Resume & Candidate Docs"] --> B["EvidenceChunker (PII scrub + IDs)"]
    B --> C["LocalVectorStore (user_id isolated)"]
    Q["Bullet / JD Req"] --> D["EXACT_ALIAS / BM25 / DENSE / HYBRID / RRF"]
    C --> D
    D --> E["Dedup + Context Budget"]
    E --> F["Grounded Review + [EV_...] Citations"]
```

## 4. LLM Validation & Bounded Corrective Workflow
SVG: `docs/assets/architecture/verification-workflow.svg` | Sources: [llm_reviewer.py](../app/auditor/llm_reviewer.py), [hallucination_guard.py](../app/auditor/hallucination_guard.py), [state_machine.py](../app/workflow/state_machine.py)

```mermaid
flowchart LR
    A["Scrubbed Input (XML tags)"] --> B["LLM / Offline Fallback"]
    B --> C["Boolean Schema Validation"]
    C --> D["AntiHallucinationGuard"]
    D --> E["Bounded Corrective Retry (<=1)"]
    E --> F["Final / review_required"]
```

## 5. Explainable 6-Pillar Scoring Engine
SVG: `docs/assets/architecture/scoring-engine.svg` | Source: [calculator.py](../app/scoring/calculator.py)

```mermaid
flowchart LR
    subgraph DET["Deterministic Pillars (75% GEN / 80% JD)"]
        P1["P1 Parseability (15)"]
        P3["P3 Content (25 GEN / 15 JD)"]
        P4["P4 Skills (15 GEN / 30 JD)"]
        P5["P5 Grammar (10)"]
        P6["P6 Presentation (10)"]
    end
    P2["P2 XYZ Depth (25 GEN / 20 JD)"]
    DET --> AGG["Canonical Score (0-100 + Ledger)"]
    P2 --> AGG
```

## 6. Offline Experimental Evaluation Framework (Not Runtime)
SVG: `docs/assets/architecture/evaluation-framework.svg` | Sources: [build_dataset_v2.py](../evaluation/datasets/build_dataset_v2.py), [validate_dataset.py](../evaluation/validate_dataset.py), [run_phase11_experiments.py](../evaluation/run_phase11_experiments.py), [generate_charts.py](../evaluation/generate_charts.py)

```mermaid
flowchart LR
    A["Datasets v1 / v2 (family-isolated)"] --> B["validate_dataset.py"]
    B --> C["Configs A-G (explicit status)"]
    C --> D["Ablations (guard / rag / graph / retry)"]
    D --> E["Metrics + 95% Wilson CIs"]
    E --> F["PNG & SVG Charts"]
```

---

## Module & Frontend Summary
- **Primary Backend:** `app/main.py` (`RAGServiceContainer`, centralized `app/core/config.py`, safe CORS, `local_only` mode).
- **Primary Frontend Decision:** `frontend/` (React 19 + TypeScript + Vite) is the primary Phase 13 target; `streamlit_app.py` remains the active synced Python UI; `ui/app.py` is deprecated.
- **Experimental (opt-in, not in default audit path):** `app/graph/` (`NetworkX` knowledge graph & `hybrid_plus_graph` retriever).
