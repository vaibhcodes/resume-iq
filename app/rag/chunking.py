"""
Semantic document chunking with provenance tracking and local PII redaction.
Supports resumes, project descriptions, certificates, internship reports,
and technical documentation while preserving user_id isolation.
"""
import hashlib
import re
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from app.ingestion.pii_scrubber import PIIScrubber


class DocumentType(str, Enum):
    RESUME = "RESUME"
    PROJECT_DESCRIPTION = "PROJECT_DESCRIPTION"
    CERTIFICATE = "CERTIFICATE"
    INTERNSHIP_REPORT = "INTERNSHIP_REPORT"
    TECHNICAL_DOC = "TECHNICAL_DOC"
    OTHER = "OTHER"


class SourceDocument(BaseModel):
    """Candidate-provided source document with explicit ownership and permission."""
    doc_id: str
    user_id: str = Field(..., min_length=1, description="Owner identifier for strict isolation")
    source_name: str = Field(..., description="Filename or human-readable source title")
    doc_type: DocumentType = DocumentType.PROJECT_DESCRIPTION
    pages: Dict[int, str] = Field(
        default_factory=dict,
        description="Mapping of 1-indexed page number -> raw extracted text",
    )
    permission_confirmed: bool = Field(
        default=False,
        description="Candidate confirms permission to process this document locally",
    )


class EvidenceChunk(BaseModel):
    """Normalized, PII-redacted semantic chunk with full citation provenance."""
    evidence_id: str
    user_id: str
    doc_id: str
    source_name: str
    doc_type: DocumentType
    page_number: int = Field(..., ge=1)
    section: str = "GENERAL"
    text: str = Field(..., min_length=1, description="Locally PII-redacted normalized text")
    pii_redacted_count: int = 0
    token_count: int = 0


_HEADER_RE = re.compile(r'^(?:#{1,4}\s*)?([A-Z][A-Za-z0-9 &/\-]{2,48}):?\s*$')
_SENTENCE_SPLIT_RE = re.compile(r'(?<=[.!?])\s+')


def _normalize_whitespace(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def _is_section_header(line: str) -> bool:
    stripped = line.strip()
    if not stripped or len(stripped.split()) > 6:
        return False
    if stripped.startswith("#"):
        return True
    if stripped.isupper() and len(stripped) >= 3:
        return True
    return bool(_HEADER_RE.match(stripped) and stripped.endswith(":"))


class EvidenceChunker:
    """Splits normalized documents into semantic chunks preserving source metadata."""

    def __init__(self, target_words: int = 80, overlap_words: int = 16):
        self.target_words = max(20, target_words)
        self.overlap_words = max(0, min(overlap_words, self.target_words // 2))

    def chunk_document(self, doc: SourceDocument) -> List[EvidenceChunk]:
        if not doc.permission_confirmed:
            raise ValueError(
                f"Document '{doc.source_name}' cannot be processed without user permission_confirmed=True."
            )

        chunks: List[EvidenceChunk] = []
        chunk_counter = 0

        for page_num in sorted(doc.pages.keys()):
            raw_page = _normalize_whitespace(doc.pages[page_num])
            if not raw_page:
                continue

            # Local PII redaction BEFORE chunk storage or embedding generation
            scrubbed_page, pii_audit, _ = PIIScrubber.scrub(raw_page)
            pii_count = sum(len(v) for v in pii_audit.values())

            current_section = "GENERAL"
            paragraphs = [p.strip() for p in scrubbed_page.split("\n\n") if p.strip()]
            buffer_units: List[str] = []
            buffer_words = 0

            def _flush() -> None:
                nonlocal chunk_counter, buffer_units, buffer_words
                if not buffer_units:
                    return
                chunk_text = " ".join(buffer_units).strip()
                if not chunk_text:
                    buffer_units = []
                    buffer_words = 0
                    return
                chunk_counter += 1
                digest = hashlib.sha1(
                    f"{doc.user_id}:{doc.doc_id}:{page_num}:{chunk_counter}:{chunk_text[:80]}".encode("utf-8")
                ).hexdigest()[:8]
                evidence_id = f"EV_{doc.doc_id}_{page_num}_{chunk_counter}_{digest}"
                chunks.append(
                    EvidenceChunk(
                        evidence_id=evidence_id,
                        user_id=doc.user_id,
                        doc_id=doc.doc_id,
                        source_name=doc.source_name,
                        doc_type=doc.doc_type,
                        page_number=page_num,
                        section=current_section,
                        text=chunk_text,
                        pii_redacted_count=pii_count,
                        token_count=len(chunk_text.split()),
                    )
                )
                if self.overlap_words > 0:
                    tail_words = chunk_text.split()[-self.overlap_words:]
                    buffer_units = [" ".join(tail_words)]
                    buffer_words = len(tail_words)
                else:
                    buffer_units = []
                    buffer_words = 0

            for para in paragraphs:
                lines = [ln.strip() for ln in para.splitlines() if ln.strip()]
                if lines and _is_section_header(lines[0]):
                    _flush()
                    current_section = re.sub(r'^[#\s]+|[:\s]+$', '', lines[0]).upper()
                    body = " ".join(lines[1:]).strip()
                    if not body:
                        continue
                else:
                    body = " ".join(lines).strip()

                sentences = _SENTENCE_SPLIT_RE.split(body)
                for sent in sentences:
                    sent = sent.strip()
                    if not sent:
                        continue
                    wc = len(sent.split())
                    if buffer_words > 0 and (buffer_words + wc) > self.target_words:
                        _flush()
                    buffer_units.append(sent)
                    buffer_words += wc

            _flush()
            # Clear overlap buffer between pages so provenance page_number stays exact
            buffer_units = []
            buffer_words = 0

        return chunks
