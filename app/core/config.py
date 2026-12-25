"""
Centralized environment-based configuration for ResumeIQ.
Uses Pydantic v2 BaseModel + optional python-dotenv loading so it works cleanly
without requiring extra settings packages.
"""
import os
from typing import List, Optional

from pydantic import BaseModel, Field

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


def _parse_int(name: str, default: int, min_value: int = 1) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return max(min_value, int(raw.strip()))
    except ValueError:
        return default


def _parse_float(name: str, default: float, min_value: float = 0.0) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return max(min_value, float(raw.strip()))
    except ValueError:
        return default


class Settings(BaseModel):
    app_env: str = Field(default="development")
    log_level: str = Field(default="INFO")
    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8000, ge=1, le=65535)
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173,http://localhost:8501,http://127.0.0.1:8501"
    )
    database_url: str = Field(default="sqlite:///./resumeiq.db")
    gemini_api_key: Optional[str] = Field(default=None)
    gemini_model: str = Field(default="gemini-2.5-flash")
    llm_batch_size: int = Field(default=10, ge=1, le=100)
    rag_storage_dir: str = Field(default="./data/rag_index")
    rag_min_evidence_score: float = Field(default=0.25, ge=0.0, le=1.0)
    workflow_max_steps: int = Field(default=12, ge=1, le=50)
    workflow_tool_timeout_s: float = Field(default=5.0, gt=0.05, le=60.0)
    workflow_max_retries: int = Field(default=1, ge=0, le=5)

    @property
    def cors_origins_list(self) -> List[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        return origins or ["http://127.0.0.1:8501"]

    @property
    def allow_credentials(self) -> bool:
        # Never combine allow_credentials=True with wildcard origins
        return "*" not in self.cors_origins_list

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            app_env=os.getenv("APP_ENV", "development"),
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
            host=os.getenv("HOST", "127.0.0.1"),
            port=_parse_int("PORT", 8000, min_value=1),
            cors_origins=os.getenv(
                "CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8501,http://127.0.0.1:8501",
            ),
            database_url=os.getenv("DATABASE_URL", "sqlite:///./resumeiq.db"),
            gemini_api_key=os.getenv("GEMINI_API_KEY") or None,
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            llm_batch_size=_parse_int("LLM_BATCH_SIZE", 10, min_value=1),
            rag_storage_dir=os.getenv("RAG_STORAGE_DIR", "./data/rag_index"),
            rag_min_evidence_score=_parse_float("RAG_MIN_EVIDENCE_SCORE", 0.25, min_value=0.0),
            workflow_max_steps=_parse_int("WORKFLOW_MAX_STEPS", 12, min_value=1),
            workflow_tool_timeout_s=_parse_float("WORKFLOW_TOOL_TIMEOUT_S", 5.0, min_value=0.05),
            workflow_max_retries=_parse_int("WORKFLOW_MAX_RETRIES", 1, min_value=0),
        )


_cached_settings: Optional[Settings] = None


def get_settings() -> Settings:
    global _cached_settings
    if _cached_settings is None:
        _cached_settings = Settings.from_env()
    return _cached_settings


def reset_settings() -> None:
    """Clears cached settings (used in tests after monkeypatching env vars)."""
    global _cached_settings
    _cached_settings = None
