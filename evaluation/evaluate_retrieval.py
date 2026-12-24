"""
Evaluates ResumeIQ's three RAG retrieval configurations:
  - keyword (BM25-style IDF-weighted term overlap)
  - dense (local embeddings cosine similarity)
  - hybrid (fused dense + keyword scoring)

Computes:
  - Recall@K
  - Precision@K
  - Mean Reciprocal Rank (MRR)
  - Citation correctness
  - Unsupported claim rate
  - Abstention accuracy on insufficient-evidence query
  - User-level document isolation verification
  - Retrieval latency (median/p95 ms)
  - End-to-end grounding latency (median/p95 ms)
"""
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.rag.chunking import DocumentType, EvidenceChunker, SourceDocument
from app.rag.embeddings import EmbeddingProvider
from app.rag.evidence_grounding import EvidenceGroundingEngine
from app.rag.retrieval import EvidenceRetriever, RetrievalMode
from app.rag.vector_store import LocalVectorStore
from evaluation.metrics import detect_unsupported_claims, latency_summary


def run_retrieval_evaluation(top_k: int = 3) -> Dict[str, Any]:
    ds_path = ROOT / "evaluation" / "retrieval_dataset.json"
    dataset = json.loads(ds_path.read_text(encoding="utf-8"))
    user_id = dataset["user_id"]
    other_user_id = dataset["other_user_id"]

    chunker = EvidenceChunker(target_words=80, overlap_words=12)
    embedder = EmbeddingProvider()
    store = LocalVectorStore(dimension=embedder.dimension)

    total_chunks = 0
    total_pii_redacted = 0
    for d in dataset["documents"]:
        src = SourceDocument(
            doc_id=d["doc_id"],
            user_id=user_id,
            source_name=d["source_name"],
            doc_type=DocumentType(d["doc_type"]),
            pages={int(k): v for k, v in d["pages"].items()},
            permission_confirmed=True,
        )
        chunks = chunker.chunk_document(src)
        total_pii_redacted += sum(c.pii_redacted_count for c in chunks)
        vecs = embedder.embed_texts([c.text for c in chunks])
        total_chunks += store.add_chunks(user_id, chunks, vecs)

    # Index confidential doc under a DIFFERENT user to test isolation
    for od in dataset["other_user_documents"]:
        src = SourceDocument(
            doc_id=od["doc_id"],
            user_id=other_user_id,
            source_name=od["source_name"],
            doc_type=DocumentType(od["doc_type"]),
            pages={int(k): v for k, v in od["pages"].items()},
            permission_confirmed=True,
        )
        chunks = chunker.chunk_document(src)
        vecs = embedder.embed_texts([c.text for c in chunks])
        store.add_chunks(other_user_id, chunks, vecs)

    retriever = EvidenceRetriever(store, embedder)
    grounder = EvidenceGroundingEngine(retriever, min_evidence_score=0.25)

    results_by_mode: Dict[str, Any] = {}
    for mode in (RetrievalMode.KEYWORD, RetrievalMode.DENSE, RetrievalMode.HYBRID):
        recalls: List[float] = []
        precisions: List[float] = []
        rrs: List[float] = []
        cit_scores: List[float] = []
        unsupported_count = 0
        abstention_correct = 0
        abstention_total = 0
        isolation_violations = 0
        ret_latencies: List[float] = []
        e2e_latencies: List[float] = []
        per_query: List[Dict[str, Any]] = []

        for q in dataset["queries"]:
            rel_docs = set(q["relevant_doc_ids"])
            t0 = time.perf_counter()
            hits = retriever.retrieve(user_id=user_id, query=q["query"], top_k=top_k, mode=mode)
            ret_ms = (time.perf_counter() - t0) * 1000.0
            ret_latencies.append(ret_ms)

            # Check strict user isolation
            if any(h.chunk.user_id != user_id or h.chunk.doc_id == "doc_other_secret" for h in hits):
                isolation_violations += 1

            t1 = time.perf_counter()
            grounded = grounder.ground_recommendation(
                user_id=user_id,
                bullet_text=q["query"],
                bullet_id=q["query_id"],
                top_k=top_k,
                mode=mode,
            )
            e2e_ms = (time.perf_counter() - t1) * 1000.0
            e2e_latencies.append(e2e_ms)

            cit_scores.append(float(grounded.citation_validation.get("citation_correctness", 0.0)))
            source_context = q["query"] + " " + " ".join(h.chunk.text for h in hits)
            claim_check = detect_unsupported_claims(source_context, grounded.grounded_recommendation)
            if not claim_check["is_factually_consistent"]:
                unsupported_count += 1

            if q["expect_abstain"]:
                abstention_total += 1
                if grounded.abstained:
                    abstention_correct += 1
            else:
                retrieved_docs = [h.chunk.doc_id for h in hits]
                rel_hits = sum(1 for doc_id in rel_docs if doc_id in retrieved_docs)
                recalls.append(rel_hits / len(rel_docs) if rel_docs else 0.0)
                precisions.append(
                    sum(1 for doc_id in retrieved_docs if doc_id in rel_docs) / len(retrieved_docs)
                    if retrieved_docs else 0.0
                )
                rr = 0.0
                for idx, doc_id in enumerate(retrieved_docs, start=1):
                    if doc_id in rel_docs:
                        rr = 1.0 / idx
                        break
                rrs.append(rr)

            per_query.append({
                "query_id": q["query_id"],
                "retrieved_doc_ids": [h.chunk.doc_id for h in hits],
                "top_score": grounded.top_evidence_score,
                "abstained": grounded.abstained,
                "expect_abstain": q["expect_abstain"],
                "citation_correctness": grounded.citation_validation.get("citation_correctness"),
            })

        n_q = len(dataset["queries"])
        results_by_mode[mode.value] = {
            f"recall_at_{top_k}": round(sum(recalls) / len(recalls), 4) if recalls else 0.0,
            f"precision_at_{top_k}": round(sum(precisions) / len(precisions), 4) if precisions else 0.0,
            "mrr": round(sum(rrs) / len(rrs), 4) if rrs else 0.0,
            "citation_correctness": round(sum(cit_scores) / len(cit_scores), 4) if cit_scores else 0.0,
            "unsupported_claim_rate": round(unsupported_count / n_q, 4) if n_q else 0.0,
            "abstention_accuracy": round(abstention_correct / abstention_total, 4) if abstention_total else 1.0,
            "user_isolation_violations": isolation_violations,
            "retrieval_latency": latency_summary(ret_latencies),
            "end_to_end_latency": latency_summary(e2e_latencies),
            "per_query": per_query,
        }

    summary = {
        "top_k": top_k,
        "embedding_backend": embedder.backend_name,
        "index_backend": store.index_backend,
        "indexed_chunks_eval_user": total_chunks,
        "pii_tokens_redacted_at_ingest": total_pii_redacted,
        "n_queries": len(dataset["queries"]),
        "configurations": results_by_mode,
    }

    out_path = ROOT / "results" / "retrieval_evaluation_summary.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    res = run_retrieval_evaluation(top_k=3)
    for mode_name, metrics in res["configurations"].items():
        print(
            f"{mode_name:8s} | Recall@3={metrics['recall_at_3']:.3f} | "
            f"Prec@3={metrics['precision_at_3']:.3f} | MRR={metrics['mrr']:.3f} | "
            f"Cite={metrics['citation_correctness']:.3f} | "
            f"Unsupp={metrics['unsupported_claim_rate']:.3f} | "
            f"Abstain={metrics['abstention_accuracy']:.3f} | "
            f"IsoViol={metrics['user_isolation_violations']} | "
            f"RetMed={metrics['retrieval_latency']['median_ms']:.2f}ms"
        )
