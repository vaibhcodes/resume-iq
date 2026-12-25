from enum import Enum
from typing import Optional, List, Dict
from pydantic import BaseModel, Field, field_validator


class ResumeSectionType(str, Enum):
    """
    Standardized taxonomy for resume sections.
    """
    CONTACT = "CONTACT"
    SUMMARY = "SUMMARY"
    EDUCATION = "EDUCATION"
    EXPERIENCE = "EXPERIENCE"
    PROJECTS = "PROJECTS"
    SKILLS = "SKILLS"
    ACHIEVEMENTS = "ACHIEVEMENTS"
    OTHER = "OTHER"


class BulletItem(BaseModel):
    """
    Represents an atomic bullet point extracted from a resume section.
    """
    id: str = Field(
        ...,
        description="Unique identifier for the bullet item (e.g. 'bullet_exp_1')"
    )
    section: ResumeSectionType = Field(
        ...,
        description="Resume section to which the bullet belongs"
    )
    raw_text: str = Field(
        ...,
        min_length=1,
        description="Verbatim text of the bullet point"
    )
    line_number: Optional[int] = Field(
        None,
        ge=1,
        description="Estimated 1-indexed line position within source document"
    )
    has_action_verb: bool = Field(
        default=False,
        description="Whether the bullet begins with a strong active verb"
    )
    has_metric: bool = Field(
        default=False,
        description="Whether the bullet contains measurable numbers, scale, or metrics"
    )
    word_count: int = Field(
        ...,
        ge=0,
        description="Total word count of the bullet text"
    )
    normalized_text: Optional[str] = Field(
        default=None,
        description="Unicode- and whitespace-normalized version of raw_text"
    )
    extracted_skills: List[str] = Field(
        default_factory=list,
        description="Canonical technical skills detected inside this bullet"
    )
    numerical_info: List[str] = Field(
        default_factory=list,
        description="Metrics, percentages, currencies, durations, or counts extracted from this bullet"
    )
    extraction_warnings: List[str] = Field(
        default_factory=list,
        description="Any extraction or normalization warnings for this bullet"
    )

    @property
    def bullet_id(self) -> str:
        return self.id

    @property
    def text(self) -> str:
        return self.raw_text

    @property
    def section_type(self) -> ResumeSectionType:
        return self.section

    @field_validator("raw_text")
    @classmethod
    def strip_whitespace(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Bullet raw_text cannot be empty or whitespace only.")
        return cleaned


class ParsedResume(BaseModel):
    """
    Full structured representation of an ingested and sanitized resume.
    """
    version_id: str = Field(
        ...,
        description="Unique hash or UUID identifying this resume version"
    )
    filename: Optional[str] = Field(
        None,
        description="Original uploaded document filename"
    )
    layout_warnings: List[str] = Field(
        default_factory=list,
        description="Layout anomalies detected (e.g., multi-column text, missing sections)"
    )
    redacted_text: str = Field(
        ...,
        description="Full text with all local PII scrubbed (emails, phones, URLs, addresses)"
    )
    sections: Dict[ResumeSectionType, str] = Field(
        default_factory=dict,
        description="Mapping of identified section types to their respective segmented text"
    )
    bullets: List[BulletItem] = Field(
        default_factory=list,
        description="List of structured bullet points extracted from experience and project sections"
    )
    extracted_skills: List[str] = Field(
        default_factory=list,
        description="Normalized technical competencies and tools recognized in the resume"
    )
    education_entries: List[str] = Field(
        default_factory=list,
        description="Extracted education lines from the Education section"
    )
    certifications: List[str] = Field(
        default_factory=list,
        description="Extracted certification entries"
    )
