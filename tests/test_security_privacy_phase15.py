"""Phase 15 defensive security, privacy, and reliability regression tests."""
from types import SimpleNamespace

from app.core.logging_config import PIISafeFilter
from app.export.exporter import ResumeExporter
from app.ingestion.pii_scrubber import PIIScrubber


def test_html_export_escapes_xss_payloads():
    fake_version = SimpleNamespace(
        version_number=1,
        composite_score=75.0,
        scrubbed_text="<script>alert('xss')</script>",
        audit_report={
            "pillars": [
                {
                    "category_name": "<b>Pillar</b>",
                    "earned_points": 10,
                    "max_points": 15,
                    "deductions_ledger": ["<img src=x onerror=alert(1)>"],
                }
            ]
        },
    )
    html_out = ResumeExporter.export_html_summary(fake_version, candidate_name="<script>name</script>")
    assert "<script>" not in html_out
    assert "<img src=x" not in html_out
    assert "&lt;script&gt;alert(&#x27;xss&#x27;)&lt;/script&gt;" in html_out
    assert "&lt;script&gt;name&lt;/script&gt;" in html_out


def test_placeholder_check_ignores_location_and_name_redacted_tokens():
    text = "[NAME_REDACTED] based in [LOCATION_REDACTED], [EMAIL_REDACTED], [PHONE_REDACTED], [URL_REDACTED], [ADDRESS_REDACTED]"
    assert ResumeExporter.find_unedited_placeholders(text) == []
    assert ResumeExporter.find_unedited_placeholders("Reduced latency by [X%]") == ["[X%]"]


def test_pii_scrubber_masks_international_phones_and_header_name():
    sample = (
        "Priya Sharma\n"
        "priya.sharma@example.com | +91 98765 43210 | +44 20 7946 0958\n"
        "EXPERIENCE\n"
        "- Built Python APIs.\n"
    )
    scrubbed, audit, completeness = PIIScrubber.scrub(sample)
    assert "Priya Sharma" not in scrubbed
    assert "[NAME_REDACTED]" in scrubbed
    assert "priya.sharma@example.com" not in scrubbed
    assert "98765" not in scrubbed
    assert "7946" not in scrubbed
    assert len(audit["names"]) >= 1
    assert len(audit["phones"]) >= 2
    assert completeness.has_email is True
    assert completeness.has_phone is True


def test_log_filter_scrubs_raw_pii():
    s = PIISafeFilter.scrub_message("Error for user bob@example.com phone +1-555-234-5678")
    assert "bob@example.com" not in s
    assert "234-5678" not in s
    assert "[EMAIL_REDACTED]" in s
    assert "[PHONE_REDACTED]" in s
