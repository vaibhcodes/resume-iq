import pytest
from app.services.pii_redactor import PIIRedactor

def test_pii_redactor_email():
    text = "Contact me at john.doe@example.com or personal_123@sub.domain.org."
    redacted, audit = PIIRedactor.redact(text)
    assert "[EMAIL_REDACTED]" in redacted
    assert "john.doe@example.com" not in redacted
    assert "personal_123@sub.domain.org" not in redacted
    assert len(audit["emails"]) == 2

def test_pii_redactor_phone():
    text = "Call +1-800-555-0199 or (555) 234-5678 or 555-876-5432."
    redacted, audit = PIIRedactor.redact(text)
    assert "[PHONE_REDACTED]" in redacted
    assert "555-0199" not in redacted
    assert "234-5678" not in redacted
    assert len(audit["phones"]) >= 2

def test_pii_redactor_url():
    text = "Profile: https://linkedin.com/in/johndoe and portfolio http://my-site.dev/resume"
    redacted, audit = PIIRedactor.redact(text)
    assert "[URL_REDACTED]" in redacted
    assert "https://linkedin.com" not in redacted
    assert "http://my-site.dev/resume" not in redacted
    assert len(audit["urls"]) >= 2

def test_pii_redactor_address():
    text = "Residing at 742 Evergreen Terrace, Springfield or P.O. Box 102."
    redacted, audit = PIIRedactor.redact(text)
    assert "[ADDRESS_REDACTED]" in redacted
    assert "742 Evergreen Terrace" not in redacted
    assert len(audit["addresses"]) >= 1

def test_pii_redactor_clean_text():
    text = "Engineered microservices using Python and Docker, optimizing latency by 35%."
    redacted, audit = PIIRedactor.redact(text)
    assert redacted == text
    assert sum(len(v) for v in audit.values()) == 0
