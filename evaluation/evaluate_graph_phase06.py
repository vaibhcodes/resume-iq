"""
Phase 06: 6-Strategy Retrieval Comparison Framework (Zero Label Leakage).
Constructs the knowledge graph STRICTLY from raw EvidenceChunk objects via
build_graph_from_chunks() — NO evaluation relevance labels are used as graph inputs.

Strategies compared under identical protocol:
  1. keyword           (exact/alias canonical skill match)
  2. bm25              (BM25 lexical ranking)
  3. dense             (local embedding cosine similarity)
  4. hybrid            (dense + BM25 score fusion)
  5. graph_only        (bounded NetworkX traversal over auto-built graph)
  6. hybrid_plus_graph (hybrid + graph expansion with gated backfill)
"""
import json
import sys
import time
import tracemalloc
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.graph.builder import build_graph_from_chunks
from app.graph.graph_retriever import GraphAssistedRetriever
from app.rag.chunking import DocumentType, EvidenceChunk, EvidenceChunker, SourceDocument
from app.rag.embeddings import EmbeddingProvider
from app.rag.retrieval import EvidenceRetriever, RetrievalMode
from app.rag.vector_store import LocalVectorStore
from evaluation.metrics import latency_summary


def run_six_strategy_comparison(top_k: int = 3) -> Dict[str, Any]:
    ds = json.loads((ROOT / "evaluation" / "retrieval_dataset.json").read_text(encoding="utf-8"))
    user_id = ds["user_id"]

    embedder = EmbeddingProvider()
    store = LocalVectorStore(dimension=embedder.dimension)
    chunker = EvidenceChunker(target_words=80, overlap_words=12)

    all_chunks: List[EvidenceChunk] = []
    for d in ds["documents"]:
        src = SourceDocument(
            doc_id=d["doc_id"],
            user_id=user_id,
            source_name=d["source_name"],
            doc_type=DocumentType(d["doc_type"]),
            pages={int(k): v for k, v in d["pages"].items()},
            permission_confirmed=True,
        )
        chunks = chunker.chunk_document(src)
        all_chunks.extend(chunks)
        store.add_chunks(user_id, chunks, embedder.embed_texts([c.text for c in chunks]))

    # Build graph PURELY from chunks (zero relevance label leakage!)
    tracemalloc.start()
    kg = build_graph_from_chunks(all_chunks, user_id=user_id)
    _, graph_peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    vec_retriever = EvidenceRetriever(store, embedder)
    graph_retriever = GraphAssistedRetriever(
        vec_retriever,
        kg,
        max_hops=3,
        min_backfill_score=0.25,
    )

    eval_queries = [q for q in ds["queries"] if not q.get("expect_abstain", False)]
    strategies = ("keyword", "bm25", "dense", "hybrid", "graph_only", "hybrid_plus_graph")
    out_configs: Dict[str, Any] = {}

    for strat in strategies:
        precisions: List[float] = []
        recalls: List[float] = []
        rrs: List[float] = []
        coverage_hits = 0
        latencies: List[float] = []
        tracemalloc.start()

        for q in eval_queries:
            rel_docs = set(q["relevant_doc_ids"])
            t0 = time.perf_counter()
            if strat == "keyword":
                hits = vec_retriever.retrieve(user_id, q["query"], top_k=top_k, mode=RetrievalMode.EXACT_ALIAS)
                doc_ids = list(dict.fromkeys(h.chunk.doc_id for h in hits if h.score > 0))
            elif strat == "bm25":
                hits = vec_retriever.retrieve(user_id, q["query"], top_k=top_k, mode=RetrievalMode.KEYWORD)
                doc_ids = list(dict.fromkeys(h.chunk.doc_id for h in hits if h.score > 0))
            elif strat == "dense":
                hits = vec_retriever.retrieve(user_id, q["query"], top_k=top_k, mode=RetrievalMode.DENSE)
                doc_ids = list(dict.fromkeys(h.chunk.doc_id for h in hits))
            elif strat == "hybrid":
                hits = vec_retriever.retrieve(user_id, q["query"], top_k=top_k, mode=RetrievalMode.HYBRID)
                doc_ids = list(dict.fromkeys(h.chunk.doc_id for h in hits))
            elif strat == "graph_only":
                gres = graph_retriever.retrieve(user_id, q["query"], top_k=top_k, graph_only=True)
                doc_ids = gres.retrieved_doc_ids
            else:
                gres = graph_retriever.retrieve(user_id, q["query"], top_k=top_k, graph_only=False)
                doc_ids = gres.retrieved_doc_ids
            latencies.append((time.perf_counter() - t0) * 1000.0)

            doc_set = set(doc_ids)
            hits_rel = len(rel_docs & doc_set)
            recalls.append(hits_rel / len(rel_docs) if rel_docs else 1.0)
            precisions.append(hits_rel / len(doc_ids) if doc_ids else 0.0)
            if hits_rel == len(rel_docs):
                coverage_hits += 1

            rr = 0.0
            for idx, did in enumerate(doc_ids, start=1):
                if did in rel_docs:
                    rr = 1.0 / idx
                    break
            rrs.append(rr)

        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        n = len(eval_queries)
        out_configs[strat] = {
            f"precision_at_{top_k}": round(sum(precisions) / n, 4),
            f"recall_at_{top_k}": round(sum(recalls) / n, 4),
            "mrr": round(sum(rrs) / n, 4),
            "evidence_coverage": round(coverage_hits / n, 4),
            "latency": latency_summary(latencies),
            "peak_memory_kb": round(peak_bytes / 1024.0, 2),
        }

    summary = {
        "top_k": top_k,
        "label_leakage_prevention": "Graph built strictly from raw EvidenceChunk objects via build_graph_from_chunks()",
        "embedding_backend": embedder.backend_name,
        "index_backend": store.index_backend,
        "auto_graph_nodes": kg.graph.number_of_nodes(),
        "auto_graph_edges": kg.graph.number_of_edges(),
        "graph_build_peak_memory_kb": round(graph_peak_bytes / 1024.0, 2),
        "n_queries": len(eval_queries),
        "configurations": out_configs,
    }
    out_path = ROOT / "results" / "graph_phase06_comparison.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    res = run_six_strategy_comparison(top_k=3)
    print(f"Auto-graph: {res['auto_graph_nodes']} nodes, {res['auto_graph_edges']} edges, build_mem={res['graph_build_peak_memory_kb']} KB")
    for strat, m in res["configurations"].items():
        print(
            f"{strat:18s} | Prec@3={m['precision_at_3']:.4f} | Recall@3={m['recall_at_3']:.4f} | "
            f"MRR={m['mrr']:.4f} | Cov={m['evidence_coverage']:.4f} | "
            f"MedLat={m['latency']['median_ms']:.3f}ms | P95={m['latency']['p95_ms']:.3f}ms | "
            f"Mem={m['peak_memory_kb']:.1f}KB"
        )
