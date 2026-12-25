"""
Reproducible generator for binary PDF/DOCX demo fixtures inside examples/.
Requires optional packages `pymupdf` (fitz) and `python-docx`.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def generate_all() -> None:
    sample_txt = (ROOT / "sample_ml_resume.txt").read_text(encoding="utf-8")
    improved_txt = (ROOT / "improved_ml_resume.txt").read_text(encoding="utf-8")

    try:
        import fitz
        doc = fitz.open()
        page = doc.new_page(width=612, height=792)
        page.insert_textbox(fitz.Rect(50, 45, 562, 745), sample_txt, fontsize=10)
        doc.save(ROOT / "sample_ml_resume.pdf")
        doc.close()
        print("Generated sample_ml_resume.pdf")
    except ImportError:
        print("Skipped PDF generation: pymupdf (fitz) not installed.")

    try:
        from docx import Document
        for fname, content in (
            ("sample_ml_resume.docx", sample_txt),
            ("weak_resume.docx", sample_txt),
            ("improved_resume.docx", improved_txt),
        ):
            d = Document()
            for line in content.splitlines():
                d.add_paragraph(line)
            d.save(ROOT / fname)
            print(f"Generated {fname}")
    except ImportError:
        print("Skipped DOCX generation: python-docx not installed.")


if __name__ == "__main__":
    generate_all()
