import io
import re
from typing import List, Tuple, Dict, Any, Optional
import fitz  # PyMuPDF
from docx import Document

from app.core.exceptions import DocumentProcessingError
from app.ingestion.normalizer import (
    ExtractionStatus,
    deduplicate_lines,
    normalize_text,
)


class DocumentParser:
    """
    Robust ATS-aware document parser for PDF, DOCX, and TXT formats.
    Inspects bounding-box coordinates for multi-column detection and reading-order sort.
    Extracts text trapped in tables, headers, footers, and hyperlinks.
    Raises structured DocumentProcessingError on empty, corrupted, password-protected,
    oversized, unsupported, or image-only scanned documents.
    """

    MAX_FILE_SIZE_BYTES: int = 10 * 1024 * 1024  # 10 MB
    SUPPORTED_EXTENSIONS = (".pdf", ".docx", ".txt", ".md")

    @classmethod
    def parse_pdf(cls, file_bytes: bytes) -> Tuple[str, List[str], Dict[str, Any]]:
        """
        Parses PDF bytes, inspecting bounding-box coordinates (x0, y0, x1, y1).
        Detects encrypted/corrupted/scanned PDFs, multi-column layouts, tables/images,
        and hyperlinks, sorting blocks in human reading order.
        """
        try:
            doc = fitz.open(stream=file_bytes, filetype="pdf")
        except Exception as exc:
            raise DocumentProcessingError(
                f"Corrupted or unreadable PDF document: {exc}",
                status_code=400,
                error_code=ExtractionStatus.CORRUPTED.value,
            ) from exc

        if getattr(doc, "is_encrypted", False):
            doc.close()
            raise DocumentProcessingError(
                "Password-protected PDF documents cannot be parsed automatically.",
                status_code=422,
                error_code=ExtractionStatus.PASSWORD_PROTECTED.value,
            )

        layout_warnings: List[str] = []
        ordered_pages_text: List[str] = []
        hyperlinks: List[str] = []
        metadata: Dict[str, Any] = {
            "extraction_status": ExtractionStatus.OK.value,
            "page_count": len(doc),
            "is_multi_column": False,
            "has_images": False,
            "has_tables_or_drawings": False,
            "hyperlinks": hyperlinks,
            "duplicate_lines_removed": 0,
        }

        if len(doc) > 3:
            layout_warnings.append(
                f"Document has {len(doc)} pages. Technical resumes typically perform best at 1-2 pages."
            )

        total_images = 0
        total_drawings = 0

        for page_idx, page in enumerate(doc):
            rect = page.rect
            page_width = rect.width
            page_mid_x = page_width / 2.0

            # 1. Detect Images and Graphic Elements
            image_list = page.get_images(full=True)
            if image_list:
                total_images += len(image_list)

            drawings = page.get_drawings()
            if drawings:
                total_drawings += len(drawings)

            # 2. Extract Text Blocks with Coordinates: (x0, y0, x1, y1, text, block_no, block_type)
            blocks = page.get_text("blocks")
            text_blocks = [b for b in blocks if b[6] == 0 and b[4].strip()]

            # 3. Detect Multi-Column Layout
            # A multi-column page has distinct text blocks separated horizontally with vertical overlap
            # Left column blocks have centroid to the left of midpoint; right column have centroid to the right
            left_col_blocks = [b for b in text_blocks if ((b[0] + b[2]) / 2.0) < page_mid_x and len(b[4].split()) >= 2]
            right_col_blocks = [b for b in text_blocks if ((b[0] + b[2]) / 2.0) >= page_mid_x and len(b[4].split()) >= 2]

            is_page_multi_column = False
            if len(left_col_blocks) >= 1 and len(right_col_blocks) >= 1:
                # Check for vertical overlap between left and right blocks
                vertical_overlap = False
                for lb in left_col_blocks:
                    for rb in right_col_blocks:
                        # Skip if block is a full-width header spanning both columns
                        if lb[0] < page_mid_x - 80 and lb[2] > page_mid_x + 80:
                            continue
                        if rb[0] < page_mid_x - 80 and rb[2] > page_mid_x + 80:
                            continue
                        if max(lb[1], rb[1]) < min(lb[3], rb[3]):  # Overlapping y-intervals
                            vertical_overlap = True
                            break
                    if vertical_overlap:
                        break

                if vertical_overlap:
                    is_page_multi_column = True
                    metadata["is_multi_column"] = True
                    warning_msg = (
                        f"Page {page_idx + 1}: Multi-column layout detected. "
                        "Many legacy ATS parsers interleave text columns linearly, degrading extraction."
                    )
                    if warning_msg not in layout_warnings:
                        layout_warnings.append(warning_msg)

            # 4. Sort Blocks into Correct Human Reading Order
            if is_page_multi_column:
                # Multi-column reading order:
                # Top header blocks spanning full width, then left column top-to-bottom,
                # then right column top-to-bottom, then full-width footer blocks.
                span_blocks = [b for b in text_blocks if b[0] < page_mid_x - 40 and b[2] > page_mid_x + 40]
                left_blocks = [b for b in text_blocks if b not in span_blocks and b[2] <= page_mid_x + 30]
                right_blocks = [b for b in text_blocks if b not in span_blocks and b not in left_blocks]

                # Sort subsets by vertical coordinate y0
                span_blocks.sort(key=lambda b: (b[1], b[0]))
                left_blocks.sort(key=lambda b: (b[1], b[0]))
                right_blocks.sort(key=lambda b: (b[1], b[0]))

                # Separate top spanning headers from bottom spanning footers
                median_y = rect.height / 2.0
                top_spans = [b for b in span_blocks if b[1] < median_y]
                bottom_spans = [b for b in span_blocks if b[1] >= median_y]

                sorted_blocks = top_spans + left_blocks + right_blocks + bottom_spans
            else:
                # Standard single-column reading order: sort primarily by y0, secondary x0
                # Using a small vertical threshold tolerance (y0 // 5) to keep line-adjacent blocks together
                sorted_blocks = sorted(text_blocks, key=lambda b: (round(b[1] / 6.0), b[0]))

            page_text = "\n".join(b[4].strip() for b in sorted_blocks if b[4].strip())
            ordered_pages_text.append(page_text)

        if total_images > 0:
            metadata["has_images"] = True
            layout_warnings.append(
                f"Detected {total_images} embedded image(s). Graphics and icons can cause ATS parsing errors."
            )

        if total_drawings > 10:
            metadata["has_tables_or_drawings"] = True
            layout_warnings.append(
                "Complex vector tables or graphical dividers detected. Simple text formatting is recommended for ATS."
            )

        # Extract hyperlink URIs when supported
        for page in doc:
            try:
                for link in page.get_links():
                    uri = link.get("uri")
                    if uri and uri not in hyperlinks:
                        hyperlinks.append(uri)
            except Exception:
                pass
        doc.close()

        raw_joined = "\n\n".join(ordered_pages_text)
        normalized = normalize_text(raw_joined)
        deduped, removed = deduplicate_lines(normalized)
        metadata["duplicate_lines_removed"] = removed

        if len(deduped.strip()) < 20:
            if total_images > 0:
                metadata["extraction_status"] = ExtractionStatus.IMAGE_ONLY_SCANNED.value
                raise DocumentProcessingError(
                    "PDF appears to be image-only/scanned with insufficient extractable text. OCR is not enabled in this pipeline.",
                    status_code=422,
                    error_code=ExtractionStatus.IMAGE_ONLY_SCANNED.value,
                )
            metadata["extraction_status"] = ExtractionStatus.EMPTY.value
            raise DocumentProcessingError(
                "PDF document contains no extractable text.",
                status_code=400,
                error_code=ExtractionStatus.EMPTY.value,
            )

        return deduped, layout_warnings, metadata

    @classmethod
    def parse_docx(cls, file_bytes: bytes) -> Tuple[str, List[str], Dict[str, Any]]:
        """
        Parses DOCX document, extracting text from standard paragraphs, tables,
        hyperlinks, and header/footer zones where contact details or metadata may be trapped.
        """
        try:
            doc = Document(io.BytesIO(file_bytes))
        except Exception as exc:
            raise DocumentProcessingError(
                f"Corrupted or unreadable DOCX document: {exc}",
                status_code=400,
                error_code=ExtractionStatus.CORRUPTED.value,
            ) from exc

        layout_warnings: List[str] = []
        hyperlinks: List[str] = []
        metadata: Dict[str, Any] = {
            "extraction_status": ExtractionStatus.OK.value,
            "paragraph_count": len(doc.paragraphs),
            "table_count": len(doc.tables),
            "has_trapped_header_text": False,
            "has_trapped_table_text": False,
            "hyperlinks": hyperlinks,
            "duplicate_lines_removed": 0,
        }

        extracted_parts: List[str] = []

        # 1. Inspect Headers and Footers across all sections
        header_footer_texts: List[str] = []
        for sec_idx, section in enumerate(doc.sections):
            # Check Header
            header = section.header
            if header and not header.is_linked_to_previous:
                h_text = "\n".join(p.text.strip() for p in header.paragraphs if p.text.strip())
                if h_text:
                    header_footer_texts.append(h_text)
                    metadata["has_trapped_header_text"] = True
            # Check Footer
            footer = section.footer
            if footer and not footer.is_linked_to_previous:
                f_text = "\n".join(p.text.strip() for p in footer.paragraphs if p.text.strip())
                if f_text:
                    header_footer_texts.append(f_text)

        if header_footer_texts:
            layout_warnings.append(
                "Text detected in document Header/Footer. Critical contact info placed in headers is commonly ignored by ATS."
            )
            extracted_parts.extend(header_footer_texts)

        # 2. Extract Standard Paragraphs
        for p in doc.paragraphs:
            text = p.text.strip()
            if text:
                extracted_parts.append(text)

        # 3. Extract Tables
        if doc.tables:
            metadata["has_trapped_table_text"] = True
            layout_warnings.append(
                f"Document contains {len(doc.tables)} table(s). Tables can cause parsing engines to drop content or scramble structure."
            )
            for table in doc.tables:
                for row in table.rows:
                    row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    # Deduplicate repeated cells caused by merged columns
                    unique_cells: List[str] = []
                    for c in row_cells:
                        if not unique_cells or unique_cells[-1] != c:
                            unique_cells.append(c)
                    if unique_cells:
                        extracted_parts.append(" | ".join(unique_cells))

        # Extract DOCX hyperlink relationships when present
        try:
            for rel in doc.part.rels.values():
                if "hyperlink" in str(rel.reltype).lower() and rel.target_ref:
                    if rel.target_ref not in hyperlinks:
                        hyperlinks.append(str(rel.target_ref))
        except Exception:
            pass

        normalized = normalize_text("\n".join(extracted_parts))
        deduped, removed = deduplicate_lines(normalized)
        metadata["duplicate_lines_removed"] = removed

        if not deduped.strip():
            raise DocumentProcessingError(
                "DOCX document contains no extractable text.",
                status_code=400,
                error_code=ExtractionStatus.EMPTY.value,
            )

        return deduped, layout_warnings, metadata

    @classmethod
    def parse_document(
        cls,
        file_bytes: bytes,
        filename: Optional[str] = None
    ) -> Tuple[str, List[str], Dict[str, Any]]:
        """
        Unified ingestion entrypoint routing to appropriate parser by file extension or content.
        Validates file size, emptiness, and supported formats before parsing.
        """
        if not file_bytes:
            raise DocumentProcessingError(
                "Uploaded document is empty.",
                status_code=400,
                error_code=ExtractionStatus.EMPTY.value,
            )
        if len(file_bytes) > cls.MAX_FILE_SIZE_BYTES:
            raise DocumentProcessingError(
                f"File exceeds maximum allowed size of {cls.MAX_FILE_SIZE_BYTES // (1024 * 1024)} MB.",
                status_code=413,
                error_code=ExtractionStatus.FILE_TOO_LARGE.value,
            )

        fname = (filename or "").lower()
        if fname.endswith(".pdf") or file_bytes[:4] == b"%PDF":
            return cls.parse_pdf(file_bytes)
        elif fname.endswith(".docx") or file_bytes[:2] == b"PK":
            return cls.parse_docx(file_bytes)
        elif fname.endswith((".txt", ".md")) or not ("." in fname):
            text = file_bytes.decode("utf-8", errors="ignore")
            normalized = normalize_text(text)
            deduped, removed = deduplicate_lines(normalized)
            if not deduped.strip():
                raise DocumentProcessingError(
                    "Text document contains no readable content.",
                    status_code=400,
                    error_code=ExtractionStatus.EMPTY.value,
                )
            return deduped, [], {
                "extraction_status": ExtractionStatus.OK.value,
                "format": "plain_text",
                "duplicate_lines_removed": removed,
            }
        else:
            raise DocumentProcessingError(
                f"Unsupported document format for '{filename}'. Supported formats: PDF, DOCX, TXT, MD.",
                status_code=415,
                error_code=ExtractionStatus.UNSUPPORTED_FORMAT.value,
            )
