"""
Constructs a ResumeKnowledgeGraph strictly from verified source EvidenceChunk objects
(NO evaluation relevance labels, NO ungrounded semantic guesses).
Every edge preserves exact source provenance (user_id, evidence_id, source_name, page_number).
"""
from typing import List

from app.graph.knowledge_graph import (
    EdgeProvenance,
    EdgeType,
    NodeType,
    ResumeKnowledgeGraph,
)
from app.ingestion.normalizer import extract_canonical_skills, extract_numerical_info
from app.rag.chunking import DocumentType, EvidenceChunk


def build_graph_from_chunks(
    chunks: List[EvidenceChunk],
    user_id: str,
) -> ResumeKnowledgeGraph:
    """
    Deterministically extracts ONLY source-verified entities and relations from chunks:
    - EVIDENCE_DOCUMENT node per doc_id
    - PROJECT / INTERNSHIP node when doc_type or section matches
    - TECHNICAL_SKILL node for each canonically matched skill in chunk text
    - ACHIEVEMENT node when concrete numerical metrics appear in chunk text
    All entities and edges stay strictly isolated under `user_id`.
    """
    kg = ResumeKnowledgeGraph()
    cand_id = f"cand:{user_id}"
    kg.add_entity(cand_id, NodeType.CANDIDATE, user_id, f"Candidate ({user_id})")

    for ch in chunks:
        if ch.user_id != user_id:
            raise ValueError(
                f"User isolation violation: chunk {ch.evidence_id} belongs to '{ch.user_id}', not '{user_id}'."
            )

        prov = EdgeProvenance(
            user_id=user_id,
            evidence_id=ch.evidence_id,
            source_name=ch.source_name,
            page_number=ch.page_number,
            snippet=ch.text[:160],
            confidence=1.0,
        )

        doc_node_id = f"doc:{user_id}:{ch.doc_id}"
        kg.add_entity(
            doc_node_id,
            NodeType.EVIDENCE_DOCUMENT,
            user_id,
            ch.source_name,
            properties={"doc_id": ch.doc_id, "doc_type": ch.doc_type.value},
        )

        # Create context anchor node (PROJECT / INTERNSHIP / EDUCATION) from metadata
        anchor_id = f"ctx:{user_id}:{ch.doc_id}:{ch.section.lower()}"
        if ch.doc_type == DocumentType.INTERNSHIP_REPORT or "INTERN" in ch.section.upper():
            anchor_type = NodeType.INTERNSHIP
            skill_edge = EdgeType.INTERNSHIP_DEMONSTRATES_SKILL
            cand_edge = EdgeType.CANDIDATE_COMPLETED_INTERNSHIP
        else:
            anchor_type = NodeType.PROJECT
            skill_edge = EdgeType.PROJECT_USES_SKILL
            cand_edge = EdgeType.CANDIDATE_OWNS_PROJECT

        kg.add_entity(
            anchor_id,
            anchor_type,
            user_id,
            f"{ch.source_name} ({ch.section})",
            properties={"doc_id": ch.doc_id, "section": ch.section},
        )
        kg.add_relation(cand_id, anchor_id, cand_edge, prov)
        kg.add_relation(doc_node_id, anchor_id, EdgeType.DOCUMENT_SUPPORTS_CLAIM, prov)

        # Only add skills literally verified via canonical boundary-safe extraction
        skills = ch.associated_skills if ch.associated_skills else extract_canonical_skills(ch.text)
        for sk in skills:
            sk_norm = sk.strip().lower()
            sk_id = f"skill:{user_id}:{sk_norm}"
            kg.add_entity(sk_id, NodeType.TECHNICAL_SKILL, user_id, sk_norm)
            kg.add_relation(anchor_id, sk_id, skill_edge, prov)

        # Only add ACHIEVEMENT nodes when explicit numerical metrics exist in source text
        metrics = extract_numerical_info(ch.text)
        if metrics:
            ach_id = f"ach:{user_id}:{ch.evidence_id}"
            kg.add_entity(
                ach_id,
                NodeType.ACHIEVEMENT,
                user_id,
                ", ".join(dict.fromkeys(metrics)),
                properties={"doc_id": ch.doc_id, "evidence_id": ch.evidence_id},
            )
            kg.add_relation(ach_id, anchor_id, EdgeType.ACHIEVEMENT_BELONGS_TO_PROJECT, prov)

    return kg
