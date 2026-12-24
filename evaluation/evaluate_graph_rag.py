"""
Compares three retrieval strategies on multi-hop resume evidence queries:
  1. Dense vector retrieval
  2. Hybrid keyword + vector retrieval
  3. Graph-assisted retrieval (hybrid + bounded NetworkX multi-hop traversal)

Measures:
  - Recall@K
  - MRR
  - Evidence completeness (all required multi-hop docs recovered)
  - False association rate (forbidden/unrelated docs retrieved)
  - Latency (median & p95 ms)
"""
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.graph.graph_retriever import GraphAssistedRetriever
from app.graph.knowledge_graph import EdgeProvenance, EdgeType, NodeType, ResumeKnowledgeGraph
from app.rag.chunking import DocumentType, EvidenceChunker, SourceDocument
from app.rag.embeddings import EmbeddingProvider
from app.rag.retrieval import EvidenceRetriever, RetrievalMode
from app.rag.vector_store import LocalVectorStore
from evaluation.metrics import latency_summary


def run_graph_rag_evaluation(top_k: int = 3) -> Dict[str, Any]:
    ds = json.loads((ROOT / "evaluation" / "graph_dataset.json").read_text(encoding="utf-8"))
    user_id = ds["user_id"]

    embedder = EmbeddingProvider()
    store = LocalVectorStore(dimension=embedder.dimension)
    chunker = EvidenceChunker(target_words=80, overlap_words=10)
    kg = ResumeKnowledgeGraph()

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
        store.add_chunks(user_id, chunks, embedder.embed_texts([c.text for c in chunks]))

    for ent in ds["graph_entities"]:
        kg.add_entity(
            node_id=ent["id"],
            node_type=NodeType(ent["type"]),
            user_id=user_id,
            label=ent["label"],
            properties=ent.get("properties", {}),
        )
    for rel in ds["graph_relations"]:
        kg.add_relation(
            source_id=rel["src"],
            target_id=rel["tgt"],
            edge_type=EdgeType(rel["type"]),
            provenance=EdgeProvenance(
                user_id=user_id,
                evidence_id=rel["ev"],
                source_name=rel["source"],
            ),
        )

    vec_retriever = EvidenceRetriever(store, embedder)
    graph_retriever = GraphAssistedRetriever(vec_retriever, kg, max_hops=4)

    results: Dict[str, Any] = {}
    for strategy in ("dense", "hybrid", "graph_assisted"):
        recalls: List[float] = []
        rrs: List[float] = []
        complete_count = 0
        false_assoc_queries = 0
        graph_used_count = 0
        latencies: List[float] = []
        per_query: List[Dict[str, Any]] = []

        for q in ds["queries"]:
            req = set(q["required_doc_ids"])
            forbid = set(q["forbidden_doc_ids"])
            t0 = time.perf_counter()
            if strategy == "dense":
                hits = vec_retriever.retrieve(user_id=user_id, query=q["query"], top_k=top_k, mode=RetrievalMode.DENSE)
                doc_ids = [h.chunk.doc_id for h in hits]
                g_used = False
                g_paths = []
            elif strategy == "hybrid":
                hits = vec_retriever.retrieve(user_id=user_id, query=q["query"], top_k=top_k, mode=RetrievalMode.HYBRID)
                doc_ids = [h.chunk.doc_id for h in hits]
                g_used = False
                g_paths = []
            else:
                gres = graph_retriever.retrieve(user_id=user_id, query=q["query"], top_k=top_k)
                doc_ids = gres.retrieved_doc_ids
                g_used = gres.graph_used
                g_paths = [p.human_readable_chain for p in gres.graph_paths[:3]]
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            latencies.append(elapsed_ms)

            doc_set = set(doc_ids)
            hit_count = len(req & doc_set)
            recalls.append(hit_count / len(req) if req else 1.0)
            if req.issubset(doc_set):
                complete_count += 1
            if forbid & doc_set:
                false_assoc_queries += 1
            if g_used:
                graph_used_count += 1

            rr = 0.0
            for idx, did in enumerate(doc_ids, start=1):
                if did in req:
                    rr = 1.0 / idx
                    break
            rrs.append(rr)

            per_query.append({
                "query_id": q["query_id"],
                "retrieved_doc_ids": doc_ids,
                "required_doc_ids": list(req),
                "complete": req.issubset(doc_set),
                "false_associations": sorted(forbid & doc_set),
                "graph_used": g_used,
                "graph_paths": g_paths,
            })

        n = len(ds["queries"])
        results[strategy] = {
            f"recall_at_{top_k}": round(sum(recalls) / n, 4),
            "mrr": round(sum(rrs) / n, 4),
            "evidence_completeness_rate": round(complete_count / n, 4),
            "false_association_rate": round(false_assoc_queries / n, 4),
            "graph_used_rate": round(graph_used_count / n, 4),
            "latency": latency_summary(latencies),
            "per_query": per_query,
        }

    summary = {
        "top_k": top_k,
        "embedding_backend": embedder.backend_name,
        "index_backend": store.index_backend,
        "graph_nodes": kg.graph.number_of_nodes(),
        "graph_edges": kg.graph.number_of_edges(),
        "n_queries": len(ds["queries"]),
        "configurations": results,
    }
    out_path = ROOT / "results" / "graph_rag_evaluation_summary.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    res = run_graph_rag_evaluation(top_k=3)
    print(f"Backends: {res['embedding_backend']} / {res['index_backend']} | Nodes={res['graph_nodes']} Edges={res['graph_edges']}")
    for name, m in res["configurations"].items():
        print(
            f"{name:14s} | Recall@3={m['recall_at_3']:.4f} | MRR={m['mrr']:.4f} | "
            f"Complete={m['evidence_completeness_rate']:.4f} | "
            f"FalseAssoc={m['false_association_rate']:.4f} | "
            f"GraphUsed={m['graph_used_rate']:.2f} | "
            f"MedLat={m['latency']['median_ms']:.3f}ms | P95={m['latency']['p95_ms']:.3f}ms"
        )
