import logging
import os

from app.core.config import Settings, get_settings, reset_settings
from app.core.exceptions import (
    DocumentProcessingError,
    PermissionDeniedError,
    ResourceNotFoundError,
    ResumeIQError,
    ValidationGuardError,
)
from app.core.logging_config import PIISafeFilter


def test_settings_defaults_and_safe_cors():
    reset_settings()
    s = Settings.from_env()
    assert s.gemini_model == os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    assert s.allow_credentials is True
    assert "*" not in s.cors_origins_list

    wildcard = Settings(cors_origins="*")
    assert wildcard.allow_credentials is False


def test_settings_reads_env_overrides():
    old_db = os.environ.get("DATABASE_URL")
    old_batch = os.environ.get("LLM_BATCH_SIZE")
    try:
        os.environ["DATABASE_URL"] = "sqlite:///./custom_test.db"
        os.environ["LLM_BATCH_SIZE"] = "7"
        reset_settings()
        s = get_settings()
        assert s.database_url == "sqlite:///./custom_test.db"
        assert s.llm_batch_size == 7
    finally:
        if old_db is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = old_db
        if old_batch is None:
            os.environ.pop("LLM_BATCH_SIZE", None)
        else:
            os.environ["LLM_BATCH_SIZE"] = old_batch
        reset_settings()


def test_pii_safe_log_filter_masks_email_and_phone():
    flt = PIISafeFilter()
    rec = logging.LogRecord(
        name="resumeiq.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Candidate email=%s phone=%s failed parsing",
        args=("alice@example.com", "(555) 222-3333"),
        exc_info=None,
    )
    assert flt.filter(rec) is True
    rendered = rec.getMessage()
    assert "alice@example.com" not in rendered
    assert "555" not in rendered
    assert "[EMAIL_REDACTED]" in rendered
    assert "[PHONE_REDACTED]" in rendered


def test_domain_exceptions_carry_http_status_codes():
    assert DocumentProcessingError("bad pdf").status_code == 400
    assert PermissionDeniedError("no consent").status_code == 403
    assert ResourceNotFoundError("missing").status_code == 404
    assert ValidationGuardError("invalid").status_code == 422
    assert isinstance(PermissionDeniedError("x"), ResumeIQError)
