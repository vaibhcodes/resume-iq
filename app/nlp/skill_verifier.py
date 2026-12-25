import re
from enum import Enum
from typing import List, Dict, Set, Optional, Tuple
from pydantic import BaseModel, Field

from app.schemas.resume import ParsedResume, ResumeSectionType, BulletItem


class SkillStatus(str, Enum):
    PROVEN_IN_WORK = "PROVEN_IN_WORK"
    UNPROVEN_CLAIM = "UNPROVEN_CLAIM"


class VerifiedSkillItem(BaseModel):
    """
    Representation of a skill verified across work/project experience.
    """
    skill_name: str
    canonical_name: str
    status: SkillStatus
    evidence_bullet_ids: List[str] = Field(default_factory=list)
    matched_snippets: List[str] = Field(default_factory=list)


class SkillVerificationReport(BaseModel):
    """
    Aggregate cross-section skill verification report.
    """
    total_skills_claimed: int
    proven_skills_count: int
    unproven_skills_count: int
    proven_ratio: float
    verified_skills: List[VerifiedSkillItem] = Field(default_factory=list)


class SkillVerifier:
    """
    Cross-checks technical skills listed in the SKILLS section against
    EXPERIENCE and PROJECTS bullet points, supporting common technical aliases.
    """

    # Comprehensive Technical Alias Mapping
    SKILL_ALIASES: Dict[str, Set[str]] = {
        "javascript": {"javascript", "js", "ecmascript"},
        "typescript": {"typescript", "ts"},
        "python": {"python", "py"},
        "postgresql": {"postgresql", "postgres", "psql"},
        "kubernetes": {"kubernetes", "k8s"},
        "docker": {"docker", "dockerfile", "containerization"},
        "pytorch": {"pytorch", "torch"},
        "tensorflow": {"tensorflow", "tf"},
        "react": {"react", "reactjs", "react.js"},
        "node": {"node", "nodejs", "node.js"},
        "vue": {"vue", "vuejs", "vue.js"},
        "angular": {"angular", "angularjs"},
        "golang": {"golang", "go"},
        "amazon web services": {"aws", "amazon web services"},
        "google cloud": {"gcp", "google cloud", "google cloud platform"},
        "microsoft azure": {"azure", "microsoft azure"},
        "mongodb": {"mongodb", "mongo"},
        "redis": {"redis"},
        "kafka": {"kafka", "apache kafka"},
        "fastapi": {"fastapi"},
        "django": {"django"},
        "flask": {"flask"},
        "spring": {"spring", "spring boot"},
        "graphql": {"graphql", "gql"},
        "scikit-learn": {"scikit-learn", "sklearn"},
        "machine learning": {"machine learning", "ml"},
        "natural language processing": {"natural language processing", "nlp"},
        "deep learning": {"deep learning", "dl"},
        "c++": {"c++", "cpp"},
        "c#": {"c#", "csharp"},
        ".net": {".net", "dotnet", "asp.net"},
    }

    @classmethod
    def get_aliases_for_term(cls, term: str) -> Set[str]:
        """
        Retrieves all valid synonyms/aliases for a technical term.
        """
        norm = term.lower().strip()
        # Direct key match
        if norm in cls.SKILL_ALIASES:
            return cls.SKILL_ALIASES[norm]

        # Inverted search across alias sets
        for canonical, alias_set in cls.SKILL_ALIASES.items():
            if norm in alias_set:
                return alias_set

        # Fallback to the term itself
        return {norm}

    @classmethod
    def verify_skills(cls, parsed_resume: ParsedResume) -> SkillVerificationReport:
        """
        Extracts all technical skills from SKILLS section and cross-references
        them across all EXPERIENCE and PROJECTS bullets.
        """
        # 1. Gather all skills listed in the resume
        claimed_skills: List[str] = list(parsed_resume.extracted_skills)
        
        # If extracted_skills was empty, parse from sections[ResumeSectionType.SKILLS]
        if not claimed_skills and ResumeSectionType.SKILLS in parsed_resume.sections:
            sec_text = parsed_resume.sections[ResumeSectionType.SKILLS]
            tokens = [s.strip() for s in re.split(r'[,|•\n/]', sec_text) if len(s.strip()) > 1]
            claimed_skills = list(dict.fromkeys(tokens))

        # 2. Gather work experience and project bullets
        work_bullets = [
            b for b in parsed_resume.bullets
            if b.section in (ResumeSectionType.EXPERIENCE, ResumeSectionType.PROJECTS)
        ]

        verified_items: List[VerifiedSkillItem] = []

        for skill in claimed_skills:
            if not skill or len(skill.strip()) < 2:
                continue

            aliases = cls.get_aliases_for_term(skill)
            matched_bullet_ids: List[str] = []
            matched_snippets: List[str] = []

            for bullet in work_bullets:
                b_text = bullet.raw_text
                # Search for any alias using word boundary matching
                for alias in aliases:
                    # Boundary-safe match avoiding substring collisions (e.g. C++, C#, .NET, JS, Go)
                    pattern = re.compile(rf'(?<![A-Za-z0-9_]){re.escape(alias)}(?![A-Za-z0-9_])', re.IGNORECASE)

                    if pattern.search(b_text):
                        if bullet.id not in matched_bullet_ids:
                            matched_bullet_ids.append(bullet.id)
                            matched_snippets.append(b_text[:120])
                        break

            status = SkillStatus.PROVEN_IN_WORK if matched_bullet_ids else SkillStatus.UNPROVEN_CLAIM

            verified_items.append(VerifiedSkillItem(
                skill_name=skill,
                canonical_name=next(iter(aliases)),
                status=status,
                evidence_bullet_ids=matched_bullet_ids,
                matched_snippets=matched_snippets
            ))

        total = len(verified_items)
        proven_count = sum(1 for item in verified_items if item.status == SkillStatus.PROVEN_IN_WORK)
        unproven_count = total - proven_count
        ratio = round(proven_count / total, 2) if total > 0 else 0.0

        return SkillVerificationReport(
            total_skills_claimed=total,
            proven_skills_count=proven_count,
            unproven_skills_count=unproven_count,
            proven_ratio=ratio,
            verified_skills=verified_items
        )
