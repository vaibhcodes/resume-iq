import io
import fitz  # PyMuPDF
import pytest
from docx import Document

from app.ingestion.parser import DocumentParser
from app.ingestion.pii_scrubber import PIIScrubber, ContactCompleteness
from app.ingestion.segmenter import ResumeSegmenter
from app.schemas.resume import ResumeSectionType, ParsedResume


def create_synthetic_single_column_pdf() -> bytes:
    """Helper creating a standard linear single-column PDF in memory."""
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)  # Letter size
    
    rect1 = fitz.Rect(50, 50, 560, 100)
    page.insert_textbox(rect1, "Alex Morgan\nalex.morgan@example.com | (555) 123-4567 | San Francisco, CA", fontsize=12)
    
    rect2 = fitz.Rect(50, 120, 560, 180)
    page.insert_textbox(rect2, "PROFESSIONAL SUMMARY\nExperienced Infrastructure Engineer with focus on high availability.", fontsize=11)
    
    rect3 = fitz.Rect(50, 200, 560, 360)
    exp_text = (
        "WORK EXPERIENCE\n"
        "Lead DevOps Engineer | CloudCore Systems (2021 - Present)\n"
        "- Architected Kubernetes clusters across 4 regions with 99.99% uptime.\n"
        "- Automated deployment pipelines, cutting release time from 4 hours to 12 minutes.\n"
        "- Reduced AWS cloud expenditure by $65,000 annually through right-sizing."
    )
    page.insert_textbox(rect3, exp_text, fontsize=10)

    rect4 = fitz.Rect(50, 380, 560, 440)
    page.insert_textbox(rect4, "SKILLS\nKubernetes, Terraform, AWS, Docker, Python, Go, CI/CD", fontsize=10)

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def create_synthetic_multi_column_pdf() -> bytes:
    """Helper creating a 2-column side-by-side resume PDF in memory."""
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    
    # Top Full-Width Header
    header_rect = fitz.Rect(50, 40, 560, 90)
    page.insert_textbox(header_rect, "Elena Rostova\nelena.r@fintech.io | https://linkedin.com/in/erostova", fontsize=12)

    # Left Column (x: 50 to 220)
    left_rect1 = fitz.Rect(50, 110, 220, 250)
    page.insert_textbox(left_rect1, "SKILLS\n- Python\n- PyTorch\n- C++\n- SQL\n- Docker\n- Linux", fontsize=10)

    left_rect2 = fitz.Rect(50, 270, 220, 400)
    page.insert_textbox(left_rect2, "EDUCATION\nB.S. in Computer Science\nStanford University (2018 - 2022)", fontsize=10)

    # Right Column (x: 250 to 560)
    right_rect1 = fitz.Rect(250, 110, 560, 320)
    right_exp = (
        "WORK EXPERIENCE\n"
        "Machine Learning Engineer | QuantTech Corp (2022 - Present)\n"
        "- Engineered distributed training pipeline processing 20M tokens per second.\n"
        "- Optimized transformer inference latency by 35% on NVIDIA GPUs.\n"
        "- Built feature store serving 50,000 QPS with sub-10ms response times."
    )
    page.insert_textbox(right_rect1, right_exp, fontsize=10)

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def create_synthetic_docx_with_table_and_header() -> bytes:
    """Helper creating DOCX file with tables and headers."""
    doc = Document()
    
    # Add Header Text
    section = doc.sections[0]
    header = section.header
    header.paragraphs[0].text = "CONFIDENTIAL RESUME: David Kim | david.kim@clouddev.org"

    doc.add_heading("David Kim", level=1)
    doc.add_paragraph("Summary: Senior Backend Engineer specializing in Python and distributed databases.")

    # Add Table
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Work Experience"
    table.cell(0, 1).text = "Lead Developer at DataHive"
    table.cell(1, 0).text = "Achievements"
    table.cell(1, 1).text = "Scaled database to 2,000,000 queries daily with zero downtime."

    doc.add_heading("Skills", level=2)
    doc.add_paragraph("Python, Django, FastAPI, PostgreSQL, Redis")

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


# ----------------- TESTS ----------------- #

def test_single_column_pdf_parsing():
    pdf_bytes = create_synthetic_single_column_pdf()
    text, warnings, meta = DocumentParser.parse_pdf(pdf_bytes)

    assert "Alex Morgan" in text
    assert "CloudCore Systems" in text
    assert meta["is_multi_column"] is False
    assert len(warnings) == 0


def test_multi_column_pdf_detection_and_reading_order():
    pdf_bytes = create_synthetic_multi_column_pdf()
    text, warnings, meta = DocumentParser.parse_pdf(pdf_bytes)

    assert meta["is_multi_column"] is True
    assert any("Multi-column layout detected" in w for w in warnings)
    
    # Verify reading order does not interleave words from left and right columns
    assert "Elena Rostova" in text
    assert "QuantTech Corp" in text
    assert "Stanford University" in text


def test_docx_parsing_with_header_and_table():
    docx_bytes = create_synthetic_docx_with_table_and_header()
    text, warnings, meta = DocumentParser.parse_docx(docx_bytes)

    assert "David Kim" in text
    assert "david.kim@clouddev.org" in text
    assert "2,000,000 queries" in text
    assert meta["has_trapped_header_text"] is True
    assert meta["has_trapped_table_text"] is True
    assert any("Header/Footer" in w for w in warnings)
    assert any("table(s)" in w for w in warnings)


def test_pii_scrubber_with_contact_completeness():
    sample_text = """Johnathan Doe
    john.doe@enterprise.com | +1 (555) 876-5432 | 123 Innovation Way, Austin, TX 78701
    Profile: https://linkedin.com/in/johndoe-dev | GitHub: https://github.com/johndoe
    
    SUMMARY
    Senior Engineer with 5 years experience.
    """
    scrubbed, audit, completeness = PIIScrubber.scrub(sample_text)

    # Assert tokens scrubbed
    assert "[EMAIL_REDACTED]" in scrubbed
    assert "[PHONE_REDACTED]" in scrubbed
    assert "[ADDRESS_REDACTED]" in scrubbed
    assert "[URL_REDACTED]" in scrubbed
    assert "john.doe@enterprise.com" not in scrubbed
    assert "876-5432" not in scrubbed

    # Assert Contact Completeness Ledger
    assert isinstance(completeness, ContactCompleteness)
    assert completeness.has_email is True
    assert completeness.has_phone is True
    assert completeness.has_linkedin is True
    assert completeness.has_github is True
    assert completeness.has_location is True
    assert completeness.completeness_score >= 9.0


def test_section_segmenter_and_bullet_extraction():
    clean_text = """Sarah Connor
    [EMAIL_REDACTED] | [PHONE_REDACTED]

    PROFESSIONAL SUMMARY
    Results-driven systems engineer.

    EXPERIENCE
    Senior Systems Engineer | Cyberdyne Technologies (2021 - Present)
    - Architected neural defense cluster reducing p99 inference latency by 45%.
    - Spearheaded zero-trust security architecture across 12 distributed datacenters.
    - Mentored 6 junior engineers on secure coding practices.

    PROJECTS
    Automated Sentinel Network
    - Engineered automated threat detection tool with 99.9% true positive rate.

    SKILLS
    Python, C++, Rust, Linux, Docker, Kubernetes
    """

    parsed = ResumeSegmenter.build_parsed_resume(
        redacted_text=clean_text,
        filename="sarah_connor_resume.pdf",
        layout_warnings=["Single-column clean layout"]
    )

    assert isinstance(parsed, ParsedResume)
    assert ResumeSectionType.EXPERIENCE in parsed.sections
    assert ResumeSectionType.PROJECTS in parsed.sections
    assert ResumeSectionType.SKILLS in parsed.sections
    assert len(parsed.bullets) == 4

    # Verify bullet attributes
    first_bullet = parsed.bullets[0]
    assert first_bullet.has_action_verb is True
    assert first_bullet.has_metric is True
    assert "45%" in first_bullet.raw_text

    # Verify skills
    assert "Python" in parsed.extracted_skills
    assert "Kubernetes" in parsed.extracted_skills
