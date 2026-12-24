"""
Lightweight NetworkX-backed Knowledge Graph for multi-hop resume evidence retrieval.
Every relationship preserves explicit source provenance and user_id isolation.
"""
from collections import deque
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple

import networkx as nx
from pydantic import BaseModel, Field


class NodeType(str, Enum):
    CANDIDATE = "CANDIDATE"
    EDUCATION = "EDUCATION"
    INTERNSHIP = "INTERNSHIP"
    PROJECT = "PROJECT"
    TECHNOLOGY = "TECHNOLOGY"
    TECHNICAL_SKILL = "TECHNICAL_SKILL"
    ACHIEVEMENT = "ACHIEVEMENT"
    EVIDENCE_DOCUMENT = "EVIDENCE_DOCUMENT"
    JOB_REQUIREMENT = "JOB_REQUIREMENT"


class EdgeType(str, Enum):
    CANDIDATE_HAS_EDUCATION = "CANDIDATE_HAS_EDUCATION"
    CANDIDATE_COMPLETED_INTERNSHIP = "CANDIDATE_COMPLETED_INTERNSHIP"
    CANDIDATE_OWNS_PROJECT = "CANDIDATE_OWNS_PROJECT"
    PROJECT_USES_SKILL = "PROJECT_USES_SKILL"
    INTERNSHIP_DEMONSTRATES_SKILL = "INTERNSHIP_DEMONSTRATES_SKILL"
    TECHNOLOGY_IMPLEMENTS_SKILL = "TECHNOLOGY_IMPLEMENTS_SKILL"
    DOCUMENT_SUPPORTS_CLAIM = "DOCUMENT_SUPPORTS_CLAIM"
    REQUIREMENT_EXPECTS_SKILL = "REQUIREMENT_EXPECTS_SKILL"
    ACHIEVEMENT_BELONGS_TO_PROJECT = "ACHIEVEMENT_BELONGS_TO_PROJECT"


class EdgeProvenance(BaseModel):
    user_id: str
    evidence_id: str
    source_name: str
    page_number: int = Field(default=1, ge=1)
    snippet: str = ""
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class GraphPathEvidence(BaseModel):
    start_node: str
    end_node: str
    hops: int
    node_sequence: List[str]
    edge_relations: List[str]
    evidence_ids: List[str]
    source_names: List[str]
    human_readable_chain: str


class ResumeKnowledgeGraph:
    """
    Per-user isolated directed multigraph storing candidate entities,
    job requirements, skills, achievements, and supporting evidence documents.
    """

    def __init__(self):
        self.graph = nx.MultiDiGraph()

    def add_entity(
        self,
        node_id: str,
        node_type: NodeType,
        user_id: str,
        label: str,
        properties: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.graph.add_node(
            node_id,
            node_type=node_type.value,
            user_id=user_id,
            label=label,
            properties=properties or {},
        )

    def add_relation(
        self,
        source_id: str,
        target_id: str,
        edge_type: EdgeType,
        provenance: EdgeProvenance,
    ) -> None:
        if source_id not in self.graph or target_id not in self.graph:
            raise ValueError(f"Both nodes must exist before adding edge {source_id} -> {target_id}.")
        src_user = self.graph.nodes[source_id].get("user_id")
        tgt_user = self.graph.nodes[target_id].get("user_id")
        if src_user != provenance.user_id or tgt_user != provenance.user_id:
            raise ValueError(
                f"User isolation violation on edge {source_id} -> {target_id} "
                f"(src={src_user}, tgt={tgt_user}, prov={provenance.user_id})."
            )
        self.graph.add_edge(
            source_id,
            target_id,
            key=f"{edge_type.value}:{provenance.evidence_id}",
            edge_type=edge_type.value,
            user_id=provenance.user_id,
            evidence_id=provenance.evidence_id,
            source_name=provenance.source_name,
            page_number=provenance.page_number,
            snippet=provenance.snippet,
            confidence=provenance.confidence,
        )

    def _undirected_neighbors_for_user(
        self, node_id: str, user_id: str
    ) -> List[Tuple[str, Dict[str, Any]]]:
        """Traverses both outgoing and incoming edges strictly within user_id."""
        neighbors: List[Tuple[str, Dict[str, Any]]] = []
        for _, nbr, data in self.graph.out_edges(node_id, data=True):
            if data.get("user_id") == user_id and self.graph.nodes[nbr].get("user_id") == user_id:
                neighbors.append((nbr, data))
        for nbr, _, data in self.graph.in_edges(node_id, data=True):
            if data.get("user_id") == user_id and self.graph.nodes[nbr].get("user_id") == user_id:
                neighbors.append((nbr, data))
        return neighbors

    def find_matching_start_nodes(self, user_id: str, query: str) -> List[str]:
        """Finds candidate requirement/skill/project/tech nodes matching query terms."""
        q_lower = (query or "").lower()
        matches: List[str] = []
        for node_id, data in self.graph.nodes(data=True):
            if data.get("user_id") != user_id:
                continue
            label = str(data.get("label", "")).lower()
            ntype = data.get("node_type", "")
            if ntype in (
                NodeType.JOB_REQUIREMENT.value,
                NodeType.TECHNICAL_SKILL.value,
                NodeType.TECHNOLOGY.value,
                NodeType.PROJECT.value,
            ) and label and label in q_lower:
                matches.append(node_id)
        return matches

    def traverse_multi_hop(
        self,
        user_id: str,
        start_nodes: List[str],
        max_hops: int = 4,
        target_types: Optional[Set[str]] = None,
    ) -> List[GraphPathEvidence]:
        """
        Bounded BFS multi-hop traversal from start_nodes to evidence-bearing nodes
        (EVIDENCE_DOCUMENT, ACHIEVEMENT, PROJECT, INTERNSHIP) within user_id.
        """
        allowed_targets = target_types or {
            NodeType.EVIDENCE_DOCUMENT.value,
            NodeType.ACHIEVEMENT.value,
            NodeType.PROJECT.value,
            NodeType.INTERNSHIP.value,
        }
        paths: List[GraphPathEvidence] = []
        seen_signatures: Set[Tuple[str, ...]] = set()

        for start in start_nodes:
            if start not in self.graph or self.graph.nodes[start].get("user_id") != user_id:
                continue
            queue = deque([(start, [start], [], [], [])])
            while queue:
                curr, node_seq, rel_seq, ev_seq, src_seq = queue.popleft()
                hops = len(rel_seq)
                curr_type = self.graph.nodes[curr].get("node_type")

                if hops >= 1 and curr_type in allowed_targets:
                    sig = tuple(node_seq)
                    if sig not in seen_signatures:
                        seen_signatures.add(sig)
                        chain_parts = []
                        for i, nid in enumerate(node_seq):
                            lbl = self.graph.nodes[nid].get("label", nid)
                            chain_parts.append(lbl)
                            if i < len(rel_seq):
                                chain_parts.append(f"--[{rel_seq[i]}]-->")
                        paths.append(
                            GraphPathEvidence(
                                start_node=start,
                                end_node=curr,
                                hops=hops,
                                node_sequence=list(node_seq),
                                edge_relations=list(rel_seq),
                                evidence_ids=list(dict.fromkeys(ev_seq)),
                                source_names=list(dict.fromkeys(src_seq)),
                                human_readable_chain=" ".join(chain_parts),
                            )
                        )

                if hops >= max_hops:
                    continue

                for nbr, edge_data in self._undirected_neighbors_for_user(curr, user_id):
                    if nbr in node_seq:
                        continue
                    # Do not walk through another JOB_REQUIREMENT to avoid false cross-requirement hops
                    nbr_type = self.graph.nodes[nbr].get("node_type")
                    if nbr_type == NodeType.JOB_REQUIREMENT.value and nbr != start:
                        continue
                    queue.append((
                        nbr,
                        node_seq + [nbr],
                        rel_seq + [edge_data.get("edge_type", "")],
                        ev_seq + [edge_data.get("evidence_id", "")],
                        src_seq + [edge_data.get("source_name", "")],
                    ))

        paths.sort(key=lambda p: (-(p.hops >= 2), p.hops, p.end_node))
        return paths
