import pytest

from app.graph.graph_retriever import GraphAssistedRetriever
from app.graph.knowledge_graph import EdgeProvenance, EdgeType, NodeType, ResumeKnowledgeGraph
from app.rag.chunking import DocumentType, EvidenceChunker, SourceDocument
from app.rag.embeddings import EmbeddingProvider
from app.rag.retrieval import EvidenceRetriever
from app.rag.vector_store import LocalVectorStore


def _build_pytorch_retinal_graph():
    kg = ResumeKnowledgeGraph()
    kg.add_entity("req_pt", NodeType.JOB_REQUIREMENT, "u1", "PyTorch")
    kg.add_entity("sk_pt", NodeType.TECHNICAL_SKILL, "u1", "PyTorch")
    kg.add_entity("tech_r18", NodeType.TECHNOLOGY, "u1", "ResNet-18")
    kg.add_entity("proj_ret", NodeType.PROJECT, "u1", "Retinal Disease Detection")
    kg.add_entity("doc_r18", NodeType.EVIDENCE_DOCUMENT, "u1", "resnet18_log.md", {"doc_id": "d_r18"})

    kg.add_relation("req_pt", "sk_pt", EdgeType.REQUIREMENT_EXPECTS_SKILL, EdgeProvenance(user_id="u1", evidence_id="ev1", source_name="jd"))
    kg.add_relation("tech_r18", "sk_pt", EdgeType.TECHNOLOGY_IMPLEMENTS_SKILL, EdgeProvenance(user_id="u1", evidence_id="ev2", source_name="pytorch_readme.md"))
    kg.add_relation("proj_ret", "tech_r18", EdgeType.PROJECT_USES_SKILL, EdgeProvenance(user_id="u1", evidence_id="ev3", source_name="resnet18_log.md"))
    kg.add_relation("doc_r18", "proj_ret", EdgeType.DOCUMENT_SUPPORTS_CLAIM, EdgeProvenance(user_id="u1", evidence_id="ev3", source_name="resnet18_log.md"))
    return kg


def test_multi_hop_pytorch_to_retinal_disease_evidence():
    kg = _build_pytorch_retinal_graph()
    starts = kg.find_matching_start_nodes("u1", "Job requires PyTorch")
    assert "req_pt" in starts
    paths = kg.traverse_multi_hop("u1", starts, max_hops=4)
    assert any("doc_r18" == p.end_node for p in paths)
    best = next(p for p in paths if p.end_node == "doc_r18")
    assert best.hops >= 3
    assert "resnet18_log.md" in best.source_names
    assert "ResNet-18" in best.human_readable_chain
    assert "Retinal Disease Detection" in best.human_readable_chain


def test_graph_user_isolation_blocks_cross_user_edges():
    kg = _build_pytorch_retinal_graph()
    kg.add_entity("other_proj", NodeType.PROJECT, "u2", "Secret Project")
    try:
        kg.add_relation(
            "sk_pt",
            "other_proj",
            EdgeType.PROJECT_USES_SKILL,
            EdgeProvenance(user_id="u1", evidence_id="ev_bad", source_name="leak.md"),
        )
        raise AssertionError("Expected ValueError for cross-user edge")
    except ValueError as exc:
        assert "User isolation violation" in str(exc)


def test_graph_assisted_retriever_marks_graph_used_and_injects_context():
    kg = _build_pytorch_retinal_graph()
    embedder = EmbeddingProvider()
    store = LocalVectorStore(dimension=embedder.dimension)
    chunker = EvidenceChunker()
    doc = SourceDocument(
        doc_id="d_r18",
        user_id="u1",
        source_name="resnet18_log.md",
        doc_type=DocumentType.TECHNICAL_DOC,
        pages={1: "Fine-tuned ResNet-18 on retinal fundus images achieving 0.91 AUC."},
        permission_confirmed=True,
    )
    chunks = chunker.chunk_document(doc)
    store.add_chunks("u1", chunks, embedder.embed_texts([c.text for c in chunks]))

    vec_ret = EvidenceRetriever(store, embedder)
    g_ret = GraphAssistedRetriever(vec_ret, kg, max_hops=4)
    res = g_ret.retrieve("u1", "PyTorch", top_k=2)

    assert res.graph_used is True
    assert "d_r18" in res.retrieved_doc_ids
    assert "GRAPH EVIDENCE CHAINS:" in res.formatted_context
    assert "ResNet-18" in res.formatted_context


def test_build_graph_from_chunks_preserves_provenance_without_invented_edges():
    from app.graph.builder import build_graph_from_chunks

    chunker = EvidenceChunker()
    doc = SourceDocument(
        doc_id="d_auto",
        user_id="u_auto",
        source_name="auto_report.md",
        doc_type=DocumentType.PROJECT_DESCRIPTION,
        pages={1: "CACHING\nOptimized Postgres queries with Redis, reducing latency by 42%."},
        permission_confirmed=True,
    )
    chunks = chunker.chunk_document(doc)
    kg = build_graph_from_chunks(chunks, user_id="u_auto")

    assert kg.graph.number_of_nodes() >= 5
    skill_nodes = [
        d["label"] for _, d in kg.graph.nodes(data=True)
        if d.get("node_type") == NodeType.TECHNICAL_SKILL.value
    ]
    assert "postgresql" in skill_nodes
    assert "redis" in skill_nodes
    assert "kubernetes" not in skill_nodes  # Never invent unmentioned skills!

    for _, _, edata in kg.graph.edges(data=True):
        assert edata.get("user_id") == "u_auto"
        assert edata.get("source_name") == "auto_report.md"
        assert edata.get("evidence_id")


def test_gated_backfill_blocks_low_score_distractors():
    kg = ResumeKnowledgeGraph()
    embedder = EmbeddingProvider()
    store = LocalVectorStore(dimension=embedder.dimension)
    chunker = EvidenceChunker()
    doc = SourceDocument(
        doc_id="d_blog",
        user_id="u1",
        source_name="blog.md",
        doc_type=DocumentType.PROJECT_DESCRIPTION,
        pages={1: "Static HTML blog deployed for hobby recipes."},
        permission_confirmed=True,
    )
    chunks = chunker.chunk_document(doc)
    store.add_chunks("u1", chunks, embedder.embed_texts([c.text for c in chunks]))

    vec_ret = EvidenceRetriever(store, embedder)
    g_ret = GraphAssistedRetriever(vec_ret, kg, max_hops=3, min_backfill_score=0.50)
    res = g_ret.retrieve("u1", "quantum cryptography compiler", top_k=3)
    assert res.graph_used is False
    assert res.retrieved_doc_ids == []
    assert res.false_association_candidates_blocked >= 1
