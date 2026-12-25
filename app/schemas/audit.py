from enum import Enum
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field, field_validator


class SeverityLevel(str, Enum):
    """
    Priority classification for bullet critique issues.
    """
    CRITICAL = "CRITICAL"
    HIGH_IMPACT = "HIGH_IMPACT"
    OPTIONAL_POLISH = "OPTIONAL_POLISH"


class ExecutionMode(str, Enum):
    """
    Explicit execution mode for LLM rubric evaluation.
    """
    DETERMINISTIC = "DETERMINISTIC"
    LIVE_LLM = "LIVE_LLM"
    HYBRID = "HYBRID"
    FALLBACK = "FALLBACK"
    FAILED = "FAILED"
    PARTIAL_FALLBACK = "PARTIAL_FALLBACK"
    OFFLINE_FALLBACK = "OFFLINE_FALLBACK"
    OFFLINE_NO_CLIENT = "OFFLINE_NO_CLIENT"


class ClaimVerificationStatus(str, Enum):
    """Structured claim-to-evidence verification status."""
    SUPPORTED = "SUPPORTED"
    REQUIRES_CONFIRMATION = "REQUIRES_CONFIRMATION"
    UNSUPPORTED = "UNSUPPORTED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class ExecutionMetadata(BaseModel):
    """
    Explicit execution metadata replacing silent offline fallbacks.
    Tracks provider, requested model, actual mode, fallback status,
    token usage, retries, error classification, injection signals, and batch coverage.
    """
    provider: str = Field(
        ...,
        description="Execution provider used, e.g. 'google_gemini' or 'offline_heuristic'"
    )
    requested_model: str = Field(
        ...,
        description="Model identifier requested by the application, e.g. 'gemini-2.5-flash'"
    )
    actual_execution_mode: ExecutionMode = Field(
        ...,
        description="Actual mode executed"
    )
    fallback_used: bool = Field(
        default=False,
        description="True whenever any bullet fell back to the local offline heuristic evaluator"
    )
    failure_reason: Optional[str] = Field(
        default=None,
        description="Human-readable reason why live LLM execution was skipped or fell back"
    )
    error_category: Optional[str] = Field(
        default=None,
        description="Classified failure category: NO_CLIENT | TIMEOUT | RATE_LIMIT | CONNECTION | VALIDATION | API_ERROR"
    )
    retries_used: int = Field(default=0, ge=0)
    timeout_seconds: Optional[float] = Field(default=None)
    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
    injection_signals_detected: int = Field(default=0, ge=0)
    batch_size: int = Field(
        default=10,
        ge=1,
        description="Configured number of bullets processed per LLM batch"
    )
    batches_processed: int = Field(
        default=0,
        ge=0,
        description="Total number of batches executed"
    )
    failed_batches: int = Field(
        default=0,
        ge=0,
        description="Number of batches that failed live LLM execution and fell back offline"
    )
    bullets_total: int = Field(
        default=0,
        ge=0,
        description="Total number of input bullets supplied for evaluation"
    )
    bullets_evaluated: int = Field(
        default=0,
        ge=0,
        description="Total number of bullets actually evaluated"
    )
    complete_coverage: bool = Field(
        default=True,
        description="True when bullets_evaluated == bullets_total"
    )


class BulletCritique(BaseModel):
    """
    Constrained rubric evaluation for an individual resume bullet.
    Enforces descriptive bracketed placeholders and explicit clarifying questions.
    """
    bullet_id: str = Field(
        ...,
        description="Reference to the BulletItem id"
    )
    original_text: str = Field(
        ...,
        description="The verbatim candidate bullet text"
    )
    severity: SeverityLevel = Field(
        default=SeverityLevel.HIGH_IMPACT,
        description="Severity level of the identified critique"
    )
    issue_category: str = Field(
        ...,
        description="Classification e.g., 'MISSING_QUANTIFICATION', 'PASSIVE_VOICE', 'VAGUE_SCOPE'"
    )
    auditor_explanation: str = Field(
        ...,
        description="Objective diagnostic explaining why this bullet fails executive benchmarks"
    )
    suggested_rewrite_with_placeholders: str = Field(
        ...,
        description="Suggested rewrite with bracketed placeholders e.g. [reduced p99 latency by X%]"
    )
    clarifying_question: str = Field(
        ...,
        description="Direct question asking the candidate for their true historical metrics"
    )
    has_unverified_placeholders: bool = Field(
        default=True,
        description="Flag indicating that bracketed placeholders require candidate input before acceptance"
    )

    @field_validator("suggested_rewrite_with_placeholders")
    @classmethod
    def check_bracket_presence(cls, v: str) -> str:
        # Enforce that suggested rewrite does not hallucinate exact metrics without bracket notation
        if "[" not in v or "]" not in v:
            # Automatic guardrail append if placeholder was omitted
            return f"{v.strip()} [quantified impact by X%]"
        return v.strip()


class SubScoreItem(BaseModel):
    """
    Component score item contributing to the transparent 100-point rubric.
    """
    category_name: str = Field(
        ...,
        description="Name of the scoring dimension (e.g. 'Quantification & Metrics', 'Action Verbs & Voice')"
    )
    max_points: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Maximum points achievable in this category"
    )
    earned_points: float = Field(
        ...,
        ge=0.0,
        description="Points awarded based on deterministic evaluation"
    )
    deductions_ledger: List[str] = Field(
        default_factory=list,
        description="Transparent breakdown of exact point deductions applied"
    )

    @field_validator("earned_points")
    @classmethod
    def validate_earned_within_max(cls, v: float, info) -> float:
        max_p = info.data.get("max_points")
        if max_p is not None and v > max_p:
            raise ValueError(f"earned_points ({v}) cannot exceed max_points ({max_p})")
        return round(v, 2)


class AuditReport(BaseModel):
    """
    Comprehensive audit evaluation combining deterministic NLP and structured rubric critique.
    """
    overall_score: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Overall weighted resume score (>=65% deterministic)"
    )
    analysis_mode: str = Field(
        default="DETERMINISTIC_HYBRID",
        description="Evaluation execution mode e.g. 'DETERMINISTIC_ONLY', 'DETERMINISTIC_HYBRID'"
    )
    sub_scores: List[SubScoreItem] = Field(
        default_factory=list,
        description="Transparent score breakdown by category"
    )
    bullet_critiques: List[BulletCritique] = Field(
        default_factory=list,
        description="Detailed bullet-by-bullet evaluations and rewrites"
    )
    skill_match_matrix: Dict[str, Any] = Field(
        default_factory=dict,
        description="Matrix of matched skills, missing target competencies, and keyword alignment"
    )
    execution_metadata: Optional[ExecutionMetadata] = Field(
        default=None,
        description="Explicit execution metadata identifying model provider, mode, fallback status, and batch coverage"
    )
