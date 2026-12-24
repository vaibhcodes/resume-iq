import io
import re
import uuid
from typing import List, Dict, Optional, Tuple
import fitz  # PyMuPDF
from docx import Document

from app.schemas.resume import ResumeSectionType, BulletItem, ParsedResume
from app.ingestion.pii_scrubber import PIIScrubber


class ResumeIngestionPipeline:
    """
    Ingests PDF, DOCX, and TXT resumes, sanitizes PII locally,
    identifies sections, and builds structured ParsedResume models.
    """

    SECTION_MAP: Dict[str, ResumeSectionType] = {
        "SUMMARY": ResumeSectionType.SUMMARY,
        "PROFESSIONAL SUMMARY": ResumeSectionType.SUMMARY,
        "PROFILE": ResumeSectionType.SUMMARY,
        "OBJECTIVE": ResumeSectionType.SUMMARY,
        "WORK EXPERIENCE": ResumeSectionType.EXPERIENCE,
        "EXPERIENCE": ResumeSectionType.EXPERIENCE,
        "PROFESSIONAL EXPERIENCE": ResumeSectionType.EXPERIENCE,
        "EMPLOYMENT HISTORY": ResumeSectionType.EXPERIENCE,
        "EDUCATION": ResumeSectionType.EDUCATION,
        "ACADEMIC BACKGROUND": ResumeSectionType.EDUCATION,
        "PROJECTS": ResumeSectionType.PROJECTS,
        "KEY PROJECTS": ResumeSectionType.PROJECTS,
        "TECHNICAL PROJECTS": ResumeSectionType.PROJECTS,
        "SKILLS": ResumeSectionType.SKILLS,
        "TECHNICAL SKILLS": ResumeSectionType.SKILLS,
        "CORE COMPETENCIES": ResumeSectionType.SKILLS,
        "ACHIEVEMENTS": ResumeSectionType.ACHIEVEMENTS,
        "AWARDS": ResumeSectionType.ACHIEVEMENTS,
        "HONORS": ResumeSectionType.ACHIEVEMENTS,
        "PUBLICATIONS": ResumeSectionType.ACHIEVEMENTS,
    }

    BULLET_PREFIX_PATTERN = re.compile(r'^\s*[\u2022\u2023\u25E6\u2043\u2219\*\-\+]\s*')
    
    METRIC_PATTERN = re.compile(
        r'\b\d+(?:\.\d+)?%|[\$€£]\s*\d+|\b\d+\+?\s*(?:users|rps|qps|ms|sec|seconds|clients|records|engineers|k|m|million|billion)\b',
        re.IGNORECASE
    )

    STRONG_VERBS = {
        "architected", "engineered", "developed", "spearheaded", "optimized",
        "designed", "streamlined", "automated", "scaled", "deployed",
        "orchestrated", "built", "accelerated", "reduced", "increased"
    }

    @classmethod
    def extract_text_from_pdf(cls, file_bytes: bytes) -> Tuple[str, List[str]]:
        """Extract text from PDF with layout anomaly warnings."""
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        pages_text: List[str] = []
        warnings: List[str] = []

        if len(doc) > 3:
            warnings.append("Document length exceeds recommended 1-2 pages for technical resumes.")

        for idx, page in enumerate(doc):
            text = page.get_text()
            pages_text.append(text)
            # Layout heuristics: check for multi-column or text overflow
            blocks = page.get_text("blocks")
            if len(blocks) > 15:
                # Potential multi-column or complex floating text boxes
                pass

        return "\n".join(pages_text), warnings

    @classmethod
    def extract_text_from_docx(cls, file_bytes: bytes) -> Tuple[str, List[str]]:
        """Extract text from DOCX document."""
        doc = Document(io.BytesIO(file_bytes))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_str = " | ".join(c.text.strip() for c in row.cells if c.text.strip())
                if row_str:
                    paragraphs.append(row_str)
        return "\n".join(paragraphs), []

    @classmethod
    def segment_sections(cls, text: str) -> Dict[ResumeSectionType, str]:
        """Classify lines into standardized ResumeSectionType segments."""
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        sections: Dict[ResumeSectionType, List[str]] = {ResumeSectionType.CONTACT: []}
        current_type = ResumeSectionType.CONTACT

        for line in lines:
            normalized = re.sub(r'[^A-Za-z\s]', '', line).strip().upper()
            matched_type = None
            for header_str, sec_type in cls.SECTION_MAP.items():
                if normalized == header_str or normalized.startswith(header_str + " "):
                    matched_type = sec_type
                    break

            if matched_type:
                current_type = matched_type
                if current_type not in sections:
                    sections[current_type] = []
            else:
                sections[current_type].append(line)

        return {k: "\n".join(v) for k, v in sections.items() if v}

    @classmethod
    def extract_bullets_from_section(
        cls, 
        section_text: str, 
        section_type: ResumeSectionType
    ) -> List[BulletItem]:
        """Extract individual structured BulletItems from section text."""
        lines = [l.strip() for l in section_text.split("\n") if l.strip()]
        items: List[BulletItem] = []
        current_bullet_text: Optional[str] = None
        line_num = 1

        for idx, line in enumerate(lines, start=1):
            # Ignore role / company headers (e.g. 'Role | Company', 'Company Inc - Present')
            if "|" in line or " - Present" in line or "20" in line and len(line.split()) <= 6 and not cls.BULLET_PREFIX_PATTERN.match(line):
                if current_bullet_text:
                    items.append(cls._create_bullet_item(current_bullet_text, section_type, line_num))
                    current_bullet_text = None
                continue

            if cls.BULLET_PREFIX_PATTERN.match(line):
                if current_bullet_text:
                    items.append(cls._create_bullet_item(current_bullet_text, section_type, line_num))
                current_bullet_text = cls.BULLET_PREFIX_PATTERN.sub('', line).strip()
                line_num = idx
            elif current_bullet_text and not line.isupper() and len(line.split()) > 2:
                current_bullet_text += " " + line
            else:
                if current_bullet_text:
                    items.append(cls._create_bullet_item(current_bullet_text, section_type, line_num))
                    current_bullet_text = None
                if len(line.split()) >= 4 and not line.isupper():
                    items.append(cls._create_bullet_item(line, section_type, idx))

        if current_bullet_text:
            items.append(cls._create_bullet_item(current_bullet_text, section_type, line_num))

        return items

    @classmethod
    def _create_bullet_item(cls, text: str, section: ResumeSectionType, line_number: int) -> BulletItem:
        words = re.findall(r'\b[A-Za-z0-9+#.-]+\b', text.lower())
        first_word = words[0] if words else ""
        has_verb = first_word in cls.STRONG_VERBS
        has_metric = bool(cls.METRIC_PATTERN.search(text))

        return BulletItem(
            id=f"bullet_{uuid.uuid4().hex[:8]}",
            section=section,
            raw_text=text,
            line_number=line_number,
            has_action_verb=has_verb,
            has_metric=has_metric,
            word_count=len(words)
        )

    @classmethod
    def ingest_document(
        cls, 
        raw_text: str, 
        filename: Optional[str] = None,
        layout_warnings: Optional[List[str]] = None
    ) -> Tuple[ParsedResume, Dict[str, List[str]]]:
        """
        Orchestrates full ingestion:
        1. Local PII Scrubbing
        2. Section segmentation
        3. Structured bullet extraction
        4. Skill token recognition
        """
        redacted_text, pii_audit, _ = PIIScrubber.scrub(raw_text)
        sections = cls.segment_sections(redacted_text)
        
        all_bullets: List[BulletItem] = []
        for sec_type, sec_text in sections.items():
            if sec_type in [ResumeSectionType.EXPERIENCE, ResumeSectionType.PROJECTS]:
                all_bullets.extend(cls.extract_bullets_from_section(sec_text, sec_type))

        # Skill tokens extraction from SKILLS section
        skills_text = sections.get(ResumeSectionType.SKILLS, "")
        skill_tokens = [s.strip() for s in re.split(r'[,|•\n/]', skills_text) if len(s.strip()) > 1]

        parsed = ParsedResume(
            version_id=f"v_{uuid.uuid4().hex[:12]}",
            filename=filename,
            layout_warnings=layout_warnings or [],
            redacted_text=redacted_text,
            sections=sections,
            bullets=all_bullets,
            extracted_skills=list(dict.fromkeys(skill_tokens))[:30]
        )

        return parsed, pii_audit
