# ResumeIQ — RAG Retrieval Evaluation & Baseline Comparison

**Dataset:** [retrieval_dataset.json](file:///d:/resume-iq/evaluation/retrieval_dataset.json) (100% synthetic; 8 candidate evidence documents across 10 chunks for `eval_user_001`, 1 confidential document isolated under `eval_user_002`, and 10 queries including 1 out-of-scope abstention query `Q10`).  
**Evaluation Script:** [evaluate_retrieval.py](file:///d:/resume-iq/evaluation/evaluate_retrieval.py)  
**Raw Summary:** [retrieval_evaluation_summary.json](file:///d:/resume-iq/results/retrieval_evaluation_summary.json)

## Environment Backend Disclosure
- **Embedding backend executed:** `deterministic_hashed_ngram` (`sentence-transformers` not installed in global Python 3.14)
- **Index backend executed:** `numpy_exact_cosine` (`faiss` not installed in global Python 3.14)
- **PII tokens redacted during ingestion:** `8` (from synthetic resume contact page)

## Retrieval Configuration Comparison (`K=3`)

| Configuration | Recall@3 | Precision@3 | MRR | Citation Correctness | Unsupported Claim Rate | Abstention Accuracy | Isolation Violations | Retrieval Median / P95 (ms) | End-to-End Median / P95 (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`keyword` (BM25)** | `1.0000` | `0.3333` | `1.0000` | `1.0000` | `0.0000` | `1.0000` | `0` | `0.195 / 0.498` | `0.503 / 1.243` |
| **`dense` (local vector)** | `0.8889` | `0.3333` | `0.8889` | `1.0000` | `0.0000` | `1.0000` | `0` | `0.367 / 0.528` | `0.577 / 0.747` |
| **`hybrid` (fused)** | **`1.0000`** | **`0.3704`** | **`1.0000`** | **`1.0000`** | **`0.0000`** | **`1.0000`** | **`0`** | `0.436 / 0.729` | `0.765 / 1.250` |

## Key Defect Caught During Evaluation
On the first evaluation run, `keyword` and `hybrid` scored `Abstain=0.0000` on out-of-scope query `Q10` (`"Designed quantum cryptography compiler with 99.99% fidelity"`) because per-query max normalization (`val / max_kw`) inflated a single weak lexical match to `1.0`. Replacing max normalization with query-length-scaled saturation (`min(1.0, val / max(3.5, q_len * 1.4))`) restored `Abstain=1.0000` across all three configurations while preserving `Recall@3=1.0000` and improving `hybrid` `Precision@3` to `0.3704`.

## Why Retrieval Helps vs Non-RAG Baseline

| Capability | Non-RAG Baseline (`LLMReviewer` only) | Evidence-Grounded RAG (`app/rag/` + `LLMReviewer`) |
| :--- | :--- | :--- |
| **Traceability to candidate documents** | None — only sees extracted resume bullets. | Every recommendation carries verifiable `[EV_...]` citations with source document name, page number, and section. |
| **Recovering real metrics omitted from resume** | Must always emit generic `[X%]` placeholders. | Can surface verified metrics documented in the candidate's own internship reports, technical docs, or postmortems (e.g., `42%`, `310ms to 180ms`, `64 endpoints`). |
| **Insufficient evidence behavior** | Generic prompt rewrite with placeholders. | Explicitly **abstains** (`abstained=True`) when top score `< 0.25` and asks the candidate to supply supporting evidence. |
| **Latency overhead** | Median `0.196 ms` (Config A deterministic). | Adds only **`~0.44 ms` median retrieval** (`~0.77 ms` end-to-end local grounding) on small personal evidence vaults. |

## Limitations
- Evaluation uses 10 synthetic queries and the local `deterministic_hashed_ngram` embedding fallback; installing `sentence-transformers` and `faiss-cpu` in a `.venv` will allow benchmarking true neural dense embeddings (`all-MiniLM-L6-v2`) on paraphrased queries where lexical overlap is low.
- Notice `Precision@3` is bounded around `~0.33–0.37` because each query targets 1 relevant document while `top_k=3` always returns up to 3 chunks.
- **Phase 06 Update:** A zero-leakage 6-strategy comparison (`keyword`, `bm25`, `dense`, `hybrid`, `graph_only`, `hybrid_plus_graph`) is documented in [graph_rag_evaluation.md](file:///d:/resume-iq/docs/graph_rag_evaluation.md). Recommendation: keep `hybrid` as the default single-resume retriever and `hybrid_plus_graph` opt-in for multi-document evidence vaults.
