import re
from typing import Dict, Tuple

class PIIRedactor:
    """
    Local PII Redaction module.
    Detects and scrubs emails, phone numbers, URLs, and addresses locally
    before text is ever transmitted to an external LLM.
    """

    # Comprehensive Regex Patterns
    EMAIL_PATTERN = re.compile(
        r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b',
        re.IGNORECASE
    )
    
    # Phone numbers: handles international formats, +1, parentheses, dots, dashes
    PHONE_PATTERN = re.compile(
        r'(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b'
    )
    
    # Web links: LinkedIn, GitHub, portfolios, http/https, www
    URL_PATTERN = re.compile(
        r'(?:https?://|www\.)[^\s/$.?#].[^\s]*|'
        r'(?:linkedin\.com/in/[A-Za-z0-9_-]+)|'
        r'(?:github\.com/[A-Za-z0-9_-]+)',
        re.IGNORECASE
    )

    # Street addresses, PO boxes, City, State ZIP formats
    ADDRESS_PATTERN = re.compile(
        r'\b\d{1,5}\s+[A-Za-z0-9.\s]{2,30}\s+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln|Court|Ct|Way|Terrace|Ter|Place|Pl)\b'
        r'|\bP\.?O\.?\s+Box\s+\d+\b'
        r'|\b[A-Za-z\s]+,\s*[A-Z]{2}\s+\d{5}(?:-\d{4})?\b',
        re.IGNORECASE
    )

    @classmethod
    def redact(cls, text: str) -> Tuple[str, Dict[str, list[str]]]:
        """
        Redacts PII from the input text and returns the scrubbed text
        along with an audit dictionary of scrubbed tokens.
        """
        audit: Dict[str, list[str]] = {
            "emails": [],
            "phones": [],
            "urls": [],
            "addresses": []
        }

        # 1. Redact Emails
        def email_repl(match: re.Match) -> str:
            val = match.group(0)
            audit["emails"].append(val)
            return "[EMAIL_REDACTED]"

        redacted = cls.EMAIL_PATTERN.sub(email_repl, text)

        # 2. Redact Phone Numbers
        def phone_repl(match: re.Match) -> str:
            val = match.group(0)
            audit["phones"].append(val)
            return "[PHONE_REDACTED]"

        redacted = cls.PHONE_PATTERN.sub(phone_repl, redacted)

        # 3. Redact URLs
        def url_repl(match: re.Match) -> str:
            val = match.group(0)
            audit["urls"].append(val)
            return "[URL_REDACTED]"

        redacted = cls.URL_PATTERN.sub(url_repl, redacted)

        # 4. Redact Addresses
        def addr_repl(match: re.Match) -> str:
            val = match.group(0)
            audit["addresses"].append(val)
            return "[ADDRESS_REDACTED]"

        redacted = cls.ADDRESS_PATTERN.sub(addr_repl, redacted)

        return redacted, audit
