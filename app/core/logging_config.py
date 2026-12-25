"""Structured logging configuration with automatic PII scrubbing filter."""
import logging
import re

_EMAIL_RE = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b', re.IGNORECASE)
_PHONE_RE = re.compile(r'(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b')


class PIISafeFilter(logging.Filter):
    """Masks email addresses and phone numbers before log records are emitted."""

    @staticmethod
    def scrub_message(text: str) -> str:
        scrubbed = _EMAIL_RE.sub("[EMAIL_REDACTED]", text)
        scrubbed = _PHONE_RE.sub("[PHONE_REDACTED]", scrubbed)
        return scrubbed

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
            safe = self.scrub_message(rendered)
            if safe != rendered:
                record.msg = safe
                record.args = ()
        except Exception:
            pass
        return True


def configure_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    if not root.handlers:
        logging.basicConfig(
            level=numeric_level,
            format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        )
    else:
        root.setLevel(numeric_level)
    for handler in root.handlers:
        if not any(isinstance(f, PIISafeFilter) for f in handler.filters):
            handler.addFilter(PIISafeFilter())
