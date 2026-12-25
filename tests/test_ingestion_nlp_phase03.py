"""Phase 03 tests for normalization, error handling, skill aliases, and structured extraction."""
from app.core.exceptions import DocumentProcessingError
from app.ingestion.normalizer import (
    ExtractionStatus,
    deduplicate_lines,
    extract_canonical_skills,
    extract_numerical_info,
    normalize_text,
)
from app.ingestion.parser import DocumentParser
from app.ingestion.segmenter import ResumeSegmenter
from app.schemas.resume import ResumeSectionType


def test_unicode_and_whitespace_normalization():
    raw = "  \u2022 Built\u00a0API\u200b\u2013using\t\t“Python”  \r\n\r\n\r\n  next line  "
    norm = normalize_text(raw)
    assert "\u200b" not in norm
    assert "\u00a0" not in norm
    assert '"Python"' in norm
    assert norm == "- Built API-using \"Python\"\nnext line"


def test_deduplicate_lines_preserves_order():
    text = "Line A\nLine B\n  line a  \nLine C\nLine B"
    deduped, removed = deduplicate_lines(text)
    assert deduped == "Line A\nLine B\nLine C"
    assert removed == 2


def test_skill_alias_normalization_and_no_substring_false_positives():
    text = (
        "Worked on good projects using ML, NLP, Postgres, JS, AWS, sklearn, "
        "C++, C#, .NET, and Node.js."
    )
    skills = set(extract_canonical_skills(text))
    expected = {
        "machine learning",
        "natural language processing",
        "postgresql",
        "javascript",
        "aws",
        "scikit-learn",
        "c++",
        "c#",
        ".net",
        "node.js",
    }
    assert expected.issubset(skills), f"Missing: {expected - skills}"

    # Substring false-positive guard
    clean_non_tech = "Managed good projects with strong goals and joyful outcomes."
    false_hits = set(extract_canonical_skills(clean_non_tech))
    assert "go" not in false_hits
    assert "javascript" not in false_hits


def test_parser_rejects_empty_oversized_and_unsupported():
    try:
        DocumentParser.parse_document(b"", "empty.pdf")
        raise AssertionError("Expected EMPTY error")
    except DocumentProcessingError as exc:
        assert exc.error_code == ExtractionStatus.EMPTY.value

    try:
        DocumentParser.parse_document(b"x" * (DocumentParser.MAX_FILE_SIZE_BYTES + 1), "huge.txt")
        raise AssertionError("Expected FILE_TOO_LARGE error")
    except DocumentProcessingError as exc:
        assert exc.error_code == ExtractionStatus.FILE_TOO_LARGE.value

    try:
        DocumentParser.parse_document(b"PNGDATA", "scan.png")
        raise AssertionError("Expected UNSUPPORTED_FORMAT error")
    except DocumentProcessingError as exc:
        assert exc.error_code == ExtractionStatus.UNSUPPORTED_FORMAT.value


def test_parser_plain_text_normalizes_and_deduplicates():
    content = "EXPERIENCE\n\u2022 Built API in Python.\n\u2022 Built API in Python.\n".encode("utf-8")
    text, warnings, meta = DocumentParser.parse_document(content, "resume.txt")
    assert meta["extraction_status"] == ExtractionStatus.OK.value
    assert meta["duplicate_lines_removed"] == 1
    assert text.count("Built API in Python.") == 1
    assert warnings == []


def test_segmenter_populates_structured_fields_edu_certs_and_dedups_bullets():
    resume_text = """
EXPERIENCE
Senior Engineer | Acme (2022 - Present)
- Optimized Postgres queries, reducing latency by 42% to 180ms using Redis.
- Optimized Postgres queries, reducing latency by 42% to 180ms using Redis.
- Built ML and NLP pipeline with sklearn on AWS processing 120,000 records.

EDUCATION
B.S. in Computer Science, Example University (2018 - 2022)

CERTIFICATIONS
AWS Certified Solutions Architect Associate (2025)
"""
    parsed = ResumeSegmenter.build_parsed_resume(resume_text, filename="test.txt")
    assert len(parsed.bullets) == 2
    b0 = parsed.bullets[0]
    assert b0.normalized_text is not None
    assert "postgresql" in b0.extracted_skills
    assert "redis" in b0.extracted_skills
    assert "42%" in b0.numerical_info
    assert "180ms" in b0.numerical_info
    assert b0.has_action_verb is True
    assert b0.has_metric is True

    b1 = parsed.bullets[1]
    assert {"machine learning", "natural language processing", "scikit-learn", "aws"}.issubset(set(b1.extracted_skills))
    assert ResumeSectionType.EDUCATION in parsed.sections
    assert len(parsed.education_entries) == 1
    assert len(parsed.certifications) == 1
    assert "AWS Certified" in parsed.certifications[0]
