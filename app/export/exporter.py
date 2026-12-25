import html
import io
import re
from typing import List, Dict, Any, Optional
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

from app.schemas.resume import ParsedResume, ResumeSectionType
from app.db.models import ResumeVersion, UserBulletDecision, DecisionStatus


class UneditedPlaceholderError(Exception):
    """
    Raised when an approved or final resume bullet still contains unedited bracket placeholders.
    """
    def __init__(self, placeholders: List[str], bullet_text: str):
        self.placeholders = placeholders
        self.bullet_text = bullet_text
        super().__init__(
            f"Safety check blocked export: Found unedited placeholder(s) {placeholders} in bullet: '{bullet_text}'"
        )


class ResumeExporter:
    """
    Generates clean, single-column, ATS-safe DOCX documents and HTML summaries.
    Enforces strict safety verification against unedited bracket placeholders.
    """

    BRACKET_PLACEHOLDER_REGEX = re.compile(r'\[([^\]]+)\]')

    @classmethod
    def find_unedited_placeholders(cls, text: str) -> List[str]:
        """
        Detects square-bracketed placeholders like [reduced latency by X%] or [tool/library].
        Ignores PII scrub tokens like [EMAIL_REDACTED], [PHONE_REDACTED], [URL_REDACTED], [ADDRESS_REDACTED].
        """
        matches = cls.BRACKET_PLACEHOLDER_REGEX.findall(text)
        ignored = {
            "EMAIL_REDACTED",
            "PHONE_REDACTED",
            "URL_REDACTED",
            "ADDRESS_REDACTED",
            "LOCATION_REDACTED",
            "NAME_REDACTED",
        }
        return [f"[{m}]" for m in matches if m not in ignored]

    @classmethod
    def validate_bullets_for_export(cls, bullets_text: List[str], strict: bool = True) -> List[str]:
        """
        Validates a list of bullets for unedited bracket placeholders.
        If strict is True, raises UneditedPlaceholderError on first failure.
        Otherwise returns a list of warning strings.
        """
        warnings = []
        for bullet in bullets_text:
            placeholders = cls.find_unedited_placeholders(bullet)
            if placeholders:
                if strict:
                    raise UneditedPlaceholderError(placeholders, bullet)
                warnings.append(f"Unedited placeholder(s) {placeholders} in bullet: {bullet}")
        return warnings

    @classmethod
    def export_ats_resume_docx(
        cls,
        parsed_resume: ParsedResume,
        bullet_overrides: Optional[Dict[str, str]] = None,
        candidate_name: Optional[str] = None,
        strict_placeholder_check: bool = True
    ) -> bytes:
        """
        Generates a clean, single-column, standard 1-inch margin ATS-friendly DOCX resume.
        Substitutes bullet text with approved decisions in bullet_overrides.
        """
        bullet_overrides = bullet_overrides or {}

        # 1. Safety check all bullets
        all_final_bullets = []
        for b in parsed_resume.bullets:
            final_text = bullet_overrides.get(b.bullet_id, b.text)
            all_final_bullets.append(final_text)

        cls.validate_bullets_for_export(all_final_bullets, strict=strict_placeholder_check)

        # 2. Build Document
        doc = Document()

        # Set 1-inch margins
        for section in doc.sections:
            section.top_margin = Inches(1.0)
            section.bottom_margin = Inches(1.0)
            section.left_margin = Inches(1.0)
            section.right_margin = Inches(1.0)

        # Name / Header
        name_p = doc.add_paragraph()
        name_run = name_p.add_run(candidate_name or "CANDIDATE RESUME")
        name_run.bold = True
        name_run.font.size = Pt(16)
        name_run.font.name = "Calibri"
        name_p.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # Sections
        section_order = [
            ResumeSectionType.SUMMARY,
            ResumeSectionType.EXPERIENCE,
            ResumeSectionType.PROJECTS,
            ResumeSectionType.SKILLS,
            ResumeSectionType.EDUCATION,
            ResumeSectionType.ACHIEVEMENTS,
            ResumeSectionType.OTHER
        ]

        # Map bullets by section
        bullets_by_section: Dict[ResumeSectionType, List[str]] = {}
        for b in parsed_resume.bullets:
            text = bullet_overrides.get(b.bullet_id, b.text)
            bullets_by_section.setdefault(b.section_type, []).append(text)

        for sec_type in section_order:
            if sec_type in parsed_resume.sections or sec_type in bullets_by_section:
                # Add Section Heading
                heading_p = doc.add_paragraph()
                heading_p.paragraph_format.space_before = Pt(12)
                heading_p.paragraph_format.space_after = Pt(4)
                h_run = heading_p.add_run(sec_type.value.upper())
                h_run.bold = True
                h_run.font.size = Pt(12)
                h_run.font.name = "Calibri"

                # If Section has raw text and no bullets (e.g. SUMMARY, SKILLS)
                sec_content = parsed_resume.sections.get(sec_type)
                bullets = bullets_by_section.get(sec_type, [])

                if bullets:
                    for b_text in bullets:
                        bp = doc.add_paragraph(style='List Bullet')
                        bp.paragraph_format.space_after = Pt(2)
                        brun = bp.add_run(b_text)
                        brun.font.size = Pt(10.5)
                        brun.font.name = "Calibri"
                elif sec_content:
                    lines = sec_content.splitlines() if isinstance(sec_content, str) else getattr(sec_content, "raw_lines", [str(sec_content)])
                    for line in lines:
                        if line.strip():
                            p = doc.add_paragraph()
                            p.paragraph_format.space_after = Pt(2)
                            lrun = p.add_run(line.strip())
                            lrun.font.size = Pt(10.5)
                            lrun.font.name = "Calibri"

        buffer = io.BytesIO()
        doc.save(buffer)
        buffer.seek(0)
        return buffer.getvalue()

    @classmethod
    def export_html_summary(
        cls,
        version: ResumeVersion,
        candidate_name: Optional[str] = None
    ) -> str:
        """
        Renders a clean, semantic HTML summary of the audit score and optimized resume draft.
        """
        audit = version.audit_report or {}
        score = version.composite_score
        pillars = audit.get("pillars", [])

        pillars_html = "".join([
            f"""
            <div style="margin-bottom: 12px; padding: 10px; background: #f8fafc; border-radius: 6px; border-left: 4px solid #3b82f6;">
                <div style="display: flex; justify-content: space-between; font-weight: bold; color: #1e293b;">
                    <span>{html.escape(str(p.get('category_name', '')))}</span>
                    <span>{html.escape(str(p.get('earned_points', 0)))} / {html.escape(str(p.get('max_points', 0)))} pts</span>
                </div>
                <div style="font-size: 13px; color: #64748b; margin-top: 4px;">
                    {html.escape("; ".join(str(x) for x in p.get('deductions_ledger', []))) if p.get('deductions_ledger') else 'Full points awarded.'}
                </div>
            </div>
            """
            for p in pillars
        ])
        safe_candidate = html.escape(candidate_name or "Candidate")
        safe_resume = html.escape(version.scrubbed_text or "")

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>ResumeIQ Audit Summary - Version {version.version_number}</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; line-height: 1.6; color: #334155; max-width: 800px; margin: 40px auto; padding: 0 20px; }}
        h1, h2, h3 {{ color: #0f172a; }}
        .header {{ border-bottom: 2px solid #e2e8f0; padding-bottom: 20px; margin-bottom: 30px; }}
        .badge {{ display: inline-block; padding: 6px 14px; border-radius: 20px; background: #1e40af; color: white; font-weight: bold; font-size: 18px; }}
        .section {{ margin-bottom: 30px; }}
        pre {{ background: #f1f5f9; padding: 16px; border-radius: 8px; white-space: pre-wrap; word-wrap: break-word; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>ResumeIQ Executive Audit Report</h1>
        <p>Candidate: <b>{safe_candidate}</b> | Draft Version: <b>#{version.version_number}</b></p>
        <div class="badge">Overall Score: {score} / 100</div>
    </div>
    <div class="section">
        <h2>Transparent 6-Pillar Rubric Breakdown</h2>
        {pillars_html}
    </div>
    <div class="section">
        <h2>Optimized Resume Text Preview</h2>
        <pre>{safe_resume}</pre>
    </div>
</body>
</html>
"""
