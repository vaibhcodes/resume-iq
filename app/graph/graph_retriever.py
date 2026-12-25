"""
Graph-assisted evidence retrieval combining hybrid RAG with NetworkX multi-hop traversal.
Explicitly reports `graph_used=True` ONLY when graph-derived evidence paths are retrieved
and injected into the generation context.
"""
from typing import Dict, List, Optional, Set

from pydantic import BaseModel, Field

from app.graph.knowledge_graph import GraphPathEvidence, NodeType, ResumeKnowledgeGraph
from app.rag.chunking import EvidenceChunk
from app.rag.retrieval import EvidenceRetriever, RetrievalMode, RetrievedEvidence


class GraphAssistedResult(BaseModel):
    query: str
    graph_used: bool = False
    retrieved_chunks: List[EvidenceChunk] = Field(default_factory=list)
    retrieved_doc_ids: List[str] = Field(default_factory=list)
    evidence_ids: List[str] = Field(default_factory=list)
    graph_paths: List[GraphPathEvidence] = Field(default_factory=list)
    formatted_context: str = ""
    false_association_candidates_blocked: int = 0


class GraphAssistedRetriever:
    """
    Combines hybrid keyword+vector retrieval with bounded multi-hop NetworkX traversal
    to recover indirect evidence chains (e.g., PyTorch -> ResNet-18 -> Retinal Disease Project -> Doc).
    """

    def __init__(
        self,
        vector_retriever: EvidenceRetriever,
        knowledge_graph: ResumeKnowledgeGraph,
        max_hops: int = 4,
        min_backfill_score: float = 0.0,
    ):
        self.vector_retriever = vector_retriever
        self.knowledge_graph = knowledge_graph
        self.max_hops = max_hops
        self.min_backfill_score = min_backfill_score

    def retrieve(
        self,
        user_id: str,
        query: str,
        top_k: int = 3,
        hybrid_alpha: float = 0.55,
        graph_only: bool = False,
    ) -> GraphAssistedResult:
        # 1. Start with hybrid retrieval results (unless graph_only)
        hybrid_hits: List[RetrievedEvidence] = []
        if not graph_only:
            hybrid_hits = self.vector_retriever.retrieve(
                user_id=user_id,
                query=query,
                top_k=top_k,
                mode=RetrievalMode.HYBRID,
            )

        # 2. Run bounded multi-hop traversal inside the user's isolated knowledge graph
        start_nodes = self.knowledge_graph.find_matching_start_nodes(user_id=user_id, query=query)
        graph_paths = self.knowledge_graph.traverse_multi_hop(
            user_id=user_id,
            start_nodes=start_nodes,
            max_hops=self.max_hops,
            target_types={NodeType.EVIDENCE_DOCUMENT.value, NodeType.ACHIEVEMENT.value},
        )

        # 3. Map graph-derived evidence IDs back to actual indexed EvidenceChunk objects
        user_chunks_by_doc: Dict[str, List[EvidenceChunk]] = {}
        user_chunks_by_ev: Dict[str, EvidenceChunk] = {}
        for ch in self.vector_retriever.vector_store.get_user_chunks(user_id):
            user_chunks_by_ev[ch.evidence_id] = ch
            user_chunks_by_doc.setdefault(ch.doc_id, []).append(ch)

        merged_chunks: List[EvidenceChunk] = []
        seen_ev: Set[str] = set()
        graph_ev_ids: List[str] = []

        # Graph-derived evidence docs first so multi-hop supporting docs are prioritized
        for gp in graph_paths:
            end_data = self.knowledge_graph.graph.nodes.get(gp.end_node, {})
            doc_id = end_data.get("properties", {}).get("doc_id")
            if doc_id and doc_id in user_chunks_by_doc:
                for ch in user_chunks_by_doc[doc_id]:
                    if ch.evidence_id not in seen_ev:
                        seen_ev.add(ch.evidence_id)
                        merged_chunks.append(ch)
                        graph_ev_ids.append(ch.evidence_id)
            for eid in gp.evidence_ids:
                if eid in user_chunks_by_ev and eid not in seen_ev:
                    seen_ev.add(eid)
                    merged_chunks.append(user_chunks_by_ev[eid])
                    graph_ev_ids.append(eid)

        # Fill remaining slots up to top_k from hybrid retrieval (gated by min_backfill_score)
        blocked_count = 0
        for hit in hybrid_hits:
            if len(merged_chunks) >= top_k:
                break
            if hit.score < self.min_backfill_score:
                blocked_count += 1
                continue
            if hit.chunk.evidence_id not in seen_ev:
                seen_ev.add(hit.chunk.evidence_id)
                merged_chunks.append(hit.chunk)

        final_chunks = merged_chunks[:top_k]
        graph_used = bool(graph_paths and len(graph_ev_ids) > 0)

        context_lines = []
        for ch in final_chunks:
            context_lines.append(f"[{ch.evidence_id}] ({ch.source_name}, p.{ch.page_number}): {ch.text}")
        if graph_used:
            context_lines.append("\nGRAPH EVIDENCE CHAINS:")
            for gp in graph_paths[:4]:
                context_lines.append(f"- ({gp.hops} hops) {gp.human_readable_chain} [sources: {', '.join(gp.source_names)}]")

        return GraphAssistedResult(
            query=query,
            graph_used=graph_used,
            retrieved_chunks=final_chunks,
            retrieved_doc_ids=list(dict.fromkeys(c.doc_id for c in final_chunks)),
            evidence_ids=[c.evidence_id for c in final_chunks],
            graph_paths=graph_paths[:6],
            formatted_context="\n".join(context_lines),
            false_association_candidates_blocked=blocked_count,
        )
