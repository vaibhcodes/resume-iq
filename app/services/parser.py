import io
import re
from typing import Dict, List, Optional
import fitz  # PyMuPDF
from docx import Document

class DocumentParser:
    """
    Parses resume documents (PDF, DOCX, TXT) into raw text,
    structured sections, and extracted bullet points.
    """

    KNOWN_SECTION_HEADERS = [
        "SUMMARY", "PROFESSIONAL SUMMARY", "PROFILE", "OBJECTIVE",
        "WORK EXPERIENCE", "EXPERIENCE", "EMPLOYMENT HISTORY", "PROFESSIONAL EXPERIENCE",
        "EDUCATION", "ACADEMIC BACKGROUND",
        "SKILLS", "TECHNICAL SKILLS", "CORE COMPETENCIES", "AREAS OF EXPERTISE",
        "PROJECTS", "KEY PROJECTS", "PERSONAL PROJECTS",
        "CERTIFICATIONS", "CERTIFICATES", "LICENSES",
        "PUBLICATIONS", "AWARDS", "HONORS", "VOLUNTEER"
    ]

    BULLET_PREFIX_PATTERN = re.compile(r'^\s*[\u2022\u2023\u25E6\u2043\u2219\*\-\+]\s*')

    @classmethod
    def extract_text_from_pdf(cls, file_bytes: bytes) -> str:
        """Extract clean text from PDF bytes using PyMuPDF."""
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        text_parts: List[str] = []
        for page in doc:
            text_parts.append(page.get_text())
        return "\n".join(text_parts)

    @classmethod
    def extract_text_from_docx(cls, file_bytes: bytes) -> str:
        """Extract text from DOCX bytes using python-docx."""
        doc = Document(io.BytesIO(file_bytes))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    paragraphs.append(row_text)
        return "\n".join(paragraphs)

    @classmethod
    def segment_sections(cls, text: str) -> Dict[str, str]:
        """
        Segments resume text into distinct functional sections.
        """
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        sections: Dict[str, List[str]] = {"HEADER": []}
        current_section = "HEADER"

        for line in lines:
            normalized_line = re.sub(r'[^A-Za-z\s]', '', line).strip().upper()
            matched_section = None
            for header in cls.KNOWN_SECTION_HEADERS:
                if normalized_line == header or normalized_line.startswith(header + " "):
                    matched_section = header
                    break

            if matched_section:
                current_section = matched_section
                if current_section not in sections:
                    sections[current_section] = []
            else:
                sections[current_section].append(line)

        return {k: "\n".join(v) for k, v in sections.items() if v}

    @classmethod
    def extract_bullets(cls, text: str) -> List[str]:
        """
        Extracts individual bullet points from text.
        Splits by bullet glyphs or standard resume newline formatting.
        """
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        bullets: List[str] = []
        current_bullet: Optional[str] = None

        for line in lines:
            if cls.BULLET_PREFIX_PATTERN.match(line):
                if current_bullet:
                    bullets.append(current_bullet)
                current_bullet = cls.BULLET_PREFIX_PATTERN.sub('', line).strip()
            elif current_bullet and not line.isupper() and len(line.split()) > 2:
                # Continuation of previous bullet
                current_bullet += " " + line
            else:
                if current_bullet:
                    bullets.append(current_bullet)
                    current_bullet = None
                if len(line.split()) >= 4 and not line.isupper():
                    bullets.append(line)

        if current_bullet:
            bullets.append(current_bullet)

        return bullets
