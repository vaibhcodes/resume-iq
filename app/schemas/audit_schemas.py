from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class BulletCritique(BaseModel):
    original_bullet: str = Field(
        ..., 
        description="The exact original bullet point from the resume"
    )
    score: int = Field(
        ..., 
        ge=0, 
        le=100, 
        description="Impact and quality score from 0 to 100"
    )
    critique: str = Field(
        ..., 
        description="Concise diagnosis of what is missing (e.g., lacks metrics, passive voice, weak tech context)"
    )
    suggested_rewrite: str = Field(
        ..., 
        description="Rewritten bullet using bracketed placeholders for missing metrics/scale e.g. [reduced query latency by X%]"
    )
    clarifying_question: str = Field(
        ..., 
        description="Direct question asking the candidate for the exact missing metric, tool, or team size"
    )

class SectionRubric(BaseModel):
    section_name: str
    score: int = Field(..., ge=0, le=100)
    strengths: List[str]
    areas_for_improvement: List[str]

class ResumeAuditReport(BaseModel):
    overall_summary: str = Field(
        ..., 
        description="Executive summary of the candidate's profile strengths and competitive positioning"
    )
    llm_rubric_score: int = Field(
        ..., 
        ge=0, 
        le=100, 
        description="Qualitative rubric score evaluated against industry standards (temperature=0.0)"
    )
    section_evaluations: List[SectionRubric]
    bullet_critiques: List[BulletCritique]
    key_missing_competencies: List[str] = Field(
        default_factory=list,
        description="Critical skills or requirements from the JD absent in the resume"
    )
    actionable_next_steps: List[str] = Field(
        ..., 
        description="Prioritized list of recommendations to maximize interview conversion"
    )
