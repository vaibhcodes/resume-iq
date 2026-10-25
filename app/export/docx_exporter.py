import io
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

from app.schemas.audit import AuditReport, BulletCritique
from app.schemas.resume import ParsedResume


class ResumeExporter:
    """
    Renders optimized resumes and audit summary reports into clean DOCX documents.
    """

    @classmethod
    def export_audit_report_docx(
        cls, 
        audit_report: AuditReport, 
        parsed_resume: ParsedResume
    ) -> bytes:
        """
        Exports executive audit breakdown, score ledger, and bullet diff recommendations
        into a polished Word document.
        """
        doc = Document()

        # Title
        title = doc.add_heading("ResumeIQ Audit & Optimization Report", level=0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # Overall Score
        score_para = doc.add_paragraph()
        run_score = score_para.add_run(f"Overall Composite IQ Score: {audit_report.overall_score} / 100")
        run_score.bold = True
        run_score.font.size = Pt(14)
        run_score.font.color.rgb = RGBColor(30, 64, 175)

        # Sub-scores table
        doc.add_heading("Transparent Scoring Breakdown", level=2)
        table = doc.add_table(rows=1, cols=3)
        table.style = 'Light Shading'
        hdr_cells = table.rows[0].cells
        hdr_cells[0].text = "Category"
        hdr_cells[1].text = "Score"
        hdr_cells[2].text = "Deductions & Findings"

        for sub in audit_report.sub_scores:
            row_cells = table.add_row().cells
            row_cells[0].text = sub.category_name
            row_cells[1].text = f"{sub.earned_points} / {sub.max_points} pts"
            row_cells[2].text = "; ".join(sub.deductions_ledger) if sub.deductions_ledger else "Full marks awarded."

        # Bullet Recommendations
        doc.add_heading("Recommended Bullet Rewrites (Bracketed Placeholders)", level=2)
        for idx, critique in enumerate(audit_report.bullet_critiques, 1):
            p = doc.add_paragraph()
            p.add_run(f"Bullet #{idx} [{critique.severity.value} - {critique.issue_category}]\n").bold = True
            
            p_orig = doc.add_paragraph()
            p_orig.add_run("Original: ").italic = True
            p_orig.add_run(critique.original_text)
            
            p_sugg = doc.add_paragraph()
            p_sugg.add_run("Suggested Rewrite: ").bold = True
            p_sugg.add_run(critique.suggested_rewrite_with_placeholders)

            p_q = doc.add_paragraph()
            p_q.add_run("Clarifying Question: ").italic = True
            p_q.add_run(critique.clarifying_question)

            doc.add_paragraph("─" * 40)

        buffer = io.BytesIO()
        doc.save(buffer)
        return buffer.getvalue()
