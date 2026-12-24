# ResumeIQ — Evidence-Grounded RAG Architecture

## Purpose (No Generic Chatbot)

ResumeIQ's RAG pipeline exists strictly to **ground resume audit recommendations in verifiable evidence supplied by the candidate** (project descriptions, certificates, internship reports, technical documentation, and resumes). When supporting evidence is absent or below the confidence threshold, the system **abstains and asks a clarifying question** instead of fabricating metrics, tools, or achievements.

## End-to-End Pipeline

```mermaid
flowchart LR
    A[Candidate Docs: PDF/DOCX/MD/TXT] -->|permission_confirmed=True| B[EvidenceChunker]
    B -->|PIIScrubber local redaction + metadata| C[EvidenceChunk]
    C --> D[EmbeddingProvider: sentence-transformers / local fallback]
    D --> E[LocalVectorStore: per-user_id FAISS / NumPy cosine]
    Q[Selected Resume Bullet / JD Req] --> F[EvidenceRetriever: keyword / dense / hybrid]
    E --> F
    F -->|Top-K EvidenceChunks| G[EvidenceGroundingEngine]
    G -->|Score < min_evidence_score| H[Abstain + Clarifying Question]
    G -->|Score >= threshold| I[LLMReviewer / AntiHallucinationGuard + Citations]
```

## Module Structure (`app/rag/`)

| Module | Responsibility |
| :--- | :--- |
| `app/rag/chunking.py` | `SourceDocument`, `DocumentType`, `EvidenceChunk`, and `EvidenceChunker`. Enforces `permission_confirmed=True`, normalizes text, runs `PIIScrubber.scrub()` **before** indexing or embedding, preserves `user_id`, `doc_id`, `source_name`, `page_number`, `section`, and deterministic `evidence_id`. |
| `app/rag/embeddings.py` | `EmbeddingProvider`. Uses local `sentence-transformers` (`all-MiniLM-L6-v2`) when installed, with an explicit `deterministic_hashed_ngram` fallback backend reported via `backend_name`. |
| `app/rag/vector_store.py` | `LocalVectorStore`. Uses `faiss.IndexFlatIP` when installed or exact NumPy cosine similarity (`index_backend`). Enforces strict **`user_id` partitioning** on add, search, list, and delete, with optional local save/load. |
| `app/rag/retrieval.py` | `EvidenceRetriever` supporting `keyword` (BM25-style with query-length-scaled normalization), `dense` (cosine similarity), and `hybrid` (weighted score fusion, default `alpha=0.55`). |
| `app/rag/citations.py` | `Citation` formatting, extraction (`[EV_...]`), and validation ensuring every cited ID exists in the retrieved evidence set for that user. |
| `app/rag/evidence_grounding.py` | `EvidenceGroundingEngine`. Checks retrieval score against `min_evidence_score=0.25`, abstains when insufficient, builds structured citation-tagged context, and runs `AntiHallucinationGuard.sanitize_critique()`. |

## Privacy, Permission & Isolation Guardrails

1. **Permission Gate:** `EvidenceChunker.chunk_document()` and `POST /api/v1/rag/documents/ingest` reject documents unless `permission_confirmed=True` (HTTP `403`).
2. **User-Level Document Isolation:** `LocalVectorStore` stores vectors and chunks strictly partitioned by `user_id` and raises `ValueError` on any cross-user ownership mismatch.
3. **Local PII Redaction:** Every page is scrubbed locally via `PIIScrubber.scrub()` before chunking, embedding, indexing, or external LLM calls.

## API & UI Integration

- **LLM Reviewer:** `LLMReviewer.evaluate_bullets_with_evidence()` integrates retrieved evidence chunks, enforces abstention when evidence is missing, attaches `[EV_...]` citations, and sanitizes outputs via `AntiHallucinationGuard`.
- **FastAPI Endpoints (`app/main.py`):**
  - `POST /api/v1/rag/documents/ingest`
  - `GET /api/v1/rag/documents/{user_id}`
  - `DELETE /api/v1/rag/documents/{user_id}/{doc_id}`
  - `POST /api/v1/rag/retrieve`
- **Streamlit UI (`streamlit_app.py`):** Includes the **Evidence Vault (RAG)** expander with permission checkbox, document ingestion, retrieval mode selector (`hybrid`, `dense`, `keyword`), top-K slider, grounded recommendation display, citation snippets, and abstention alerts.
