"""
Source citation formatting and validation for evidence-grounded recommendations.
"""
from enum import Enum
import re
from typing import Dict, List, Optional, Set

from pydantic import BaseModel

from app.rag.retrieval import RetrievedEvidence

_CITATION_ID_RE = re.compile(r'\[EV_[A-Za-z0-9_]+\]')


class VerificationStatus(str, Enum):
    SUPPORTED = "SUPPORTED"
    MISSING_EVIDENCE = "MISSING_EVIDENCE"
    CANDIDATE_CONFIRMATION_REQUIRED = "CANDIDATE_CONFIRMATION_REQUIRED"
    UNSUPPORTED_CLAIM = "UNSUPPORTED_CLAIM"


class Citation(BaseModel):
    evidence_id: str
    source_name: str
    page_number: int
    section: str
    snippet: str
    score: float


def format_citation_tag(item: RetrievedEvidence) -> str:
    return f"[{item.chunk.evidence_id}]"


def build_citations(retrieved: List[RetrievedEvidence]) -> List[Citation]:
    return [
        Citation(
            evidence_id=r.chunk.evidence_id,
            source_name=r.chunk.source_name,
            page_number=r.chunk.page_number,
            section=r.chunk.section,
            snippet=r.chunk.text[:220],
            score=r.score,
        )
        for r in retrieved
    ]


def extract_citation_ids(text: str) -> List[str]:
    return [m.strip("[]") for m in _CITATION_ID_RE.findall(text or "")]


def validate_citations(
    text: str,
    retrieved: List[RetrievedEvidence],
    expected_version: Optional[str] = None,
) -> Dict[str, object]:
    """
    Verifies every cited evidence ID in `text` exists inside the retrieved evidence set
    and (when `expected_version` is given) belongs to the current resume version.
    """
    if expected_version is not None:
        allowed_ids: Set[str] = {
            r.chunk.evidence_id for r in retrieved
            if r.chunk.document_version == expected_version
        }
    else:
        allowed_ids = {r.chunk.evidence_id for r in retrieved}

    cited_ids = extract_citation_ids(text)
    valid_ids = [cid for cid in cited_ids if cid in allowed_ids]
    invalid_ids = [cid for cid in cited_ids if cid not in allowed_ids]
    correctness = (len(valid_ids) / len(cited_ids)) if cited_ids else (1.0 if not retrieved else 0.0)
    return {
        "cited_ids": cited_ids,
        "valid_ids": valid_ids,
        "invalid_ids": invalid_ids,
        "citation_correctness": round(correctness, 4),
        "all_valid": len(invalid_ids) == 0,
    }
