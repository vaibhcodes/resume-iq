"""ResumeIQ evidence-grounded RAG package (no generic chatbot)."""
from app.rag.chunking import SourceDocument, EvidenceChunk, EvidenceChunker
from app.rag.embeddings import EmbeddingProvider
from app.rag.vector_store import LocalVectorStore
from app.rag.retrieval import RetrievalMode, RetrievedEvidence, EvidenceRetriever
from app.rag.citations import Citation, format_citation_tag, extract_citation_ids, validate_citations
from app.rag.evidence_grounding import EvidenceGroundedRecommendation, EvidenceGroundingEngine

__all__ = [
    "SourceDocument",
    "EvidenceChunk",
    "EvidenceChunker",
    "EmbeddingProvider",
    "LocalVectorStore",
    "RetrievalMode",
    "RetrievedEvidence",
    "EvidenceRetriever",
    "Citation",
    "format_citation_tag",
    "extract_citation_ids",
    "validate_citations",
    "EvidenceGroundedRecommendation",
    "EvidenceGroundingEngine",
]
