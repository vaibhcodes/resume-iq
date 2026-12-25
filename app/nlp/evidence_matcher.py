"""
Evidence-based skill verification and structured job-description matching.
Prevents misleading matches (e.g. Java vs JavaScript, Pandas vs PyTorch,
negated skills, and keyword stuffing) and never disguises lexical fallback
as semantic embedding similarity.
"""
import re
from enum import Enum
from typing import Dict, List, Optional, Set, Tuple

from pydantic import BaseModel, Field

from app.ingestion.normalizer import CANONICAL_SKILL_ALIASES, extract_canonical_skills
from app.nlp.semantic_matcher import SENTENCE_TRANSFORMERS_AVAILABLE, SemanticJobMatcher
from app.schemas.resume import BulletItem, ParsedResume, ResumeSectionType


class SkillEvidenceCategory(str, Enum):
    DEMONSTRATED_IN_EXPERIENCE = "DEMONSTRATED_IN_EXPERIENCE"
    DEMONSTRATED_IN_PROJECT = "DEMONSTRATED_IN_PROJECT"
    EDUCATION_OR_CERTIFICATION = "EDUCATION_OR_CERTIFICATION"
    SKILLS_SECTION_ONLY = "SKILLS_SECTION_ONLY"
    INFERRED_UNCERTAIN = "INFERRED_UNCERTAIN"
    NO_EVIDENCE = "NO_EVIDENCE"


EVIDENCE_WEIGHTS: Dict[SkillEvidenceCategory, float] = {
    SkillEvidenceCategory.DEMONSTRATED_IN_EXPERIENCE: 1.0,
    SkillEvidenceCategory.DEMONSTRATED_IN_PROJECT: 0.85,
    SkillEvidenceCategory.EDUCATION_OR_CERTIFICATION: 0.55,
    SkillEvidenceCategory.SKILLS_SECTION_ONLY: 0.25,
    SkillEvidenceCategory.INFERRED_UNCERTAIN: 0.15,
    SkillEvidenceCategory.NO_EVIDENCE: 0.0,
}

_NEGATION_PREFIX_RE = re.compile(
    r'\b(?:no|not|never|without|lack(?:ing)?|zero)\b[^.;]{0,60}$',
    re.IGNORECASE,
)


class ParsedJobDescription(BaseModel):
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    responsibilities: List[str] = Field(default_factory=list)
    experience_requirements: List[str] = Field(default_factory=list)
    education_requirements: List[str] = Field(default_factory=list)
    other_qualifications: List[str] = Field(default_factory=list)


class SkillEvidenceRecord(BaseModel):
    canonical_skill: str
    is_required: bool = True
    matched_alias: Optional[str] = None
    category: SkillEvidenceCategory
    evidence_weight: float
    source_section: Optional[str] = None
    supporting_bullet: Optional[str] = None
    evidence_id: Optional[str] = None
    matching_method: str  # "exact" | "alias" | "lexical_fallback" | "semantic_embedding" | "none"
    similarity_score: Optional[float] = None
    explanation: str


class PrioritizedSkillGap(BaseModel):
    skill: str
    priority: str  # "HIGH" (required missing) | "MEDIUM" (required partial) | "LOW" (preferred)
    category: SkillEvidenceCategory
    recommendation: str


class EvidenceMatchReport(BaseModel):
    semantic_backend: str
    jd_alignment_score: float = Field(..., ge=0.0, le=100.0)
    parsed_jd: ParsedJobDescription
    skill_records: List[SkillEvidenceRecord] = Field(default_factory=list)
    matched_requirements: List[str] = Field(default_factory=list)
    partially_supported_requirements: List[str] = Field(default_factory=list)
    missing_evidence: List[str] = Field(default_factory=list)
    unverified_skills: List[str] = Field(default_factory=list)
    prioritized_skill_gaps: List[PrioritizedSkillGap] = Field(default_factory=list)
    keyword_stuffing_warning: Optional[str] = None


def _alias_pattern(alias: str) -> re.Pattern:
    return re.compile(rf'(?<![A-Za-z0-9_]){re.escape(alias)}(?![A-Za-z0-9_])', re.IGNORECASE)


def _find_non_negated_alias(text: str, canonical: str) -> Optional[Tuple[str, str]]:
    """
    Returns (matched_alias, method) if canonical skill appears in `text`
    without immediate negation (e.g. 'no experience with PyTorch').
    """
    if not text:
        return None
    aliases = CANONICAL_SKILL_ALIASES.get(canonical, {canonical})
    for alias in sorted(aliases, key=len, reverse=True):
        pat = _alias_pattern(alias)
        for m in pat.finditer(text):
            prefix = text[max(0, m.start() - 64):m.start()]
            if _NEGATION_PREFIX_RE.search(prefix):
                continue
            method = "exact" if alias.lower() == canonical.lower() else "alias"
            return m.group(0), method
    return None


def parse_structured_jd(jd_text: str) -> ParsedJobDescription:
    """Separates JD lines into required/preferred skills, responsibilities, experience, education, and other."""
    parsed = ParsedJobDescription()
    if not jd_text or not jd_text.strip():
        return parsed

    mode = "required"
    req_skills: Set[str] = set()
    pref_skills: Set[str] = set()

    for raw_line in jd_text.splitlines():
        line = raw_line.strip().lstrip("•-* ").strip()
        if not line:
            continue
        upper = line.upper()
        if any(k in upper for k in ("PREFERRED", "NICE TO HAVE", "BONUS", "PLUS")):
            mode = "preferred"
            if line.endswith(":"):
                continue
        elif any(k in upper for k in ("RESPONSIBILIT", "WHAT YOU WILL DO", "DAY-TO-DAY")):
            mode = "responsibility"
            if line.endswith(":"):
                continue
        elif any(k in upper for k in ("EDUCATION", "DEGREE", "B.S.", "BACHELOR", "MASTER", "PHD")):
            if not line.endswith(":"):
                parsed.education_requirements.append(line)
            continue
        elif re.search(r'\b\d+\+?\s*years?\b', line, re.IGNORECASE):
            parsed.experience_requirements.append(line)

        found = extract_canonical_skills(line)
        if mode == "preferred":
            pref_skills.update(found)
        else:
            req_skills.update(found)

        if mode == "responsibility":
            parsed.responsibilities.append(line)
        elif not found and not re.search(r'\b\d+\+?\s*years?\b', line, re.IGNORECASE):
            parsed.other_qualifications.append(line)

    parsed.required_skills = sorted(req_skills)
    parsed.preferred_skills = sorted(pref_skills - req_skills)
    return parsed


class EvidenceBasedSkillMatcher:
    """Layered skill-to-evidence verifier and job matcher."""

    @classmethod
    def get_semantic_backend_name(cls) -> str:
        if SENTENCE_TRANSFORMERS_AVAILABLE and SemanticJobMatcher.get_model() is not None:
            return "sentence_transformers:all-MiniLM-L6-v2"
        return "lexical_token_overlap_fallback"

    @classmethod
    def _verify_single_skill(
        cls,
        canonical: str,
        is_required: bool,
        parsed_resume: ParsedResume,
        semantic_backend: str,
    ) -> SkillEvidenceRecord:
        exp_bullets = [b for b in parsed_resume.bullets if b.section == ResumeSectionType.EXPERIENCE]
        proj_bullets = [b for b in parsed_resume.bullets if b.section == ResumeSectionType.PROJECTS]

        # 1. Demonstrated in professional experience
        for b in exp_bullets:
            hit = _find_non_negated_alias(b.raw_text, canonical)
            if hit:
                alias, method = hit
                return SkillEvidenceRecord(
                    canonical_skill=canonical,
                    is_required=is_required,
                    matched_alias=alias,
                    category=SkillEvidenceCategory.DEMONSTRATED_IN_EXPERIENCE,
                    evidence_weight=EVIDENCE_WEIGHTS[SkillEvidenceCategory.DEMONSTRATED_IN_EXPERIENCE],
                    source_section="EXPERIENCE",
                    supporting_bullet=b.raw_text,
                    evidence_id=b.id,
                    matching_method=method,
                    explanation=f"Demonstrated in experience bullet via {method} match on '{alias}'.",
                )

        # 2. Demonstrated in a project
        for b in proj_bullets:
            hit = _find_non_negated_alias(b.raw_text, canonical)
            if hit:
                alias, method = hit
                return SkillEvidenceRecord(
                    canonical_skill=canonical,
                    is_required=is_required,
                    matched_alias=alias,
                    category=SkillEvidenceCategory.DEMONSTRATED_IN_PROJECT,
                    evidence_weight=EVIDENCE_WEIGHTS[SkillEvidenceCategory.DEMONSTRATED_IN_PROJECT],
                    source_section="PROJECTS",
                    supporting_bullet=b.raw_text,
                    evidence_id=b.id,
                    matching_method=method,
                    explanation=f"Demonstrated in project bullet via {method} match on '{alias}'.",
                )

        # 3. Education or certifications
        edu_cert_text = "\n".join(
            list(parsed_resume.education_entries)
            + list(parsed_resume.certifications)
            + [parsed_resume.sections.get(ResumeSectionType.EDUCATION, "")]
            + [parsed_resume.sections.get(ResumeSectionType.ACHIEVEMENTS, "")]
        )
        edu_hit = _find_non_negated_alias(edu_cert_text, canonical)
        if edu_hit:
            alias, method = edu_hit
            return SkillEvidenceRecord(
                canonical_skill=canonical,
                is_required=is_required,
                matched_alias=alias,
                category=SkillEvidenceCategory.EDUCATION_OR_CERTIFICATION,
                evidence_weight=EVIDENCE_WEIGHTS[SkillEvidenceCategory.EDUCATION_OR_CERTIFICATION],
                source_section="EDUCATION/CERTIFICATIONS",
                matching_method=method,
                explanation=f"Mentioned in education or certifications via {method} match on '{alias}'.",
            )

        # 4. Skills section only (explicitly lower weight than experience/project!)
        skills_text = parsed_resume.sections.get(ResumeSectionType.SKILLS, "") or " ".join(parsed_resume.extracted_skills)
        sk_hit = _find_non_negated_alias(skills_text, canonical)
        if sk_hit:
            alias, method = sk_hit
            return SkillEvidenceRecord(
                canonical_skill=canonical,
                is_required=is_required,
                matched_alias=alias,
                category=SkillEvidenceCategory.SKILLS_SECTION_ONLY,
                evidence_weight=EVIDENCE_WEIGHTS[SkillEvidenceCategory.SKILLS_SECTION_ONLY],
                source_section="SKILLS",
                matching_method=method,
                explanation=f"Listed only in Skills section ('{alias}'); not supported by experience or project bullets.",
            )

        # 5. Semantic check — never promotes unrelated/weakly similar skill to "demonstrated"
        best_sim = 0.0
        best_bullet: Optional[BulletItem] = None
        for b in parsed_resume.bullets:
            sim = SemanticJobMatcher.compute_cosine_similarity(canonical, b.raw_text)
            if sim > best_sim:
                best_sim = sim
                best_bullet = b

        # Only treat as uncertain inference if similarity is genuinely high and backend is real embeddings
        is_real_semantic = semantic_backend.startswith("sentence_transformers:")
        if is_real_semantic and best_sim >= 0.72 and best_bullet is not None:
            return SkillEvidenceRecord(
                canonical_skill=canonical,
                is_required=is_required,
                category=SkillEvidenceCategory.INFERRED_UNCERTAIN,
                evidence_weight=EVIDENCE_WEIGHTS[SkillEvidenceCategory.INFERRED_UNCERTAIN],
                source_section=best_bullet.section.value,
                supporting_bullet=best_bullet.raw_text,
                evidence_id=best_bullet.id,
                matching_method="semantic_embedding",
                similarity_score=best_sim,
                explanation="High semantic similarity without explicit mention; flagged as uncertain pending confirmation.",
            )

        # 6. No supporting resume evidence found
        return SkillEvidenceRecord(
            canonical_skill=canonical,
            is_required=is_required,
            category=SkillEvidenceCategory.NO_EVIDENCE,
            evidence_weight=0.0,
            matching_method="none" if not is_real_semantic else "semantic_embedding",
            similarity_score=round(best_sim, 3) if best_bullet is not None else None,
            explanation="No supporting non-negated resume evidence found.",
        )

    @classmethod
    def match(cls, parsed_resume: ParsedResume, job_description: str = "") -> EvidenceMatchReport:
        semantic_backend = cls.get_semantic_backend_name()
        parsed_jd = parse_structured_jd(job_description)

        target_skills: List[Tuple[str, bool]] = (
            [(s, True) for s in parsed_jd.required_skills]
            + [(s, False) for s in parsed_jd.preferred_skills]
        )
        if not target_skills:
            # Self-audit candidate skills if no JD provided
            declared = extract_canonical_skills(
                parsed_resume.sections.get(ResumeSectionType.SKILLS, "") or " ".join(parsed_resume.extracted_skills)
            )
            target_skills = [(s, True) for s in declared]

        records: List[SkillEvidenceRecord] = [
            cls._verify_single_skill(skill, is_req, parsed_resume, semantic_backend)
            for skill, is_req in target_skills
        ]

        matched: List[str] = []
        partial: List[str] = []
        missing: List[str] = []
        unverified: List[str] = []
        gaps: List[PrioritizedSkillGap] = []

        weighted_sum = 0.0
        max_weight = 0.0

        for r in records:
            req_mult = 1.0 if r.is_required else 0.5
            weighted_sum += r.evidence_weight * req_mult
            max_weight += req_mult

            if r.category in (
                SkillEvidenceCategory.DEMONSTRATED_IN_EXPERIENCE,
                SkillEvidenceCategory.DEMONSTRATED_IN_PROJECT,
            ):
                matched.append(r.canonical_skill)
            elif r.category in (
                SkillEvidenceCategory.EDUCATION_OR_CERTIFICATION,
                SkillEvidenceCategory.SKILLS_SECTION_ONLY,
                SkillEvidenceCategory.INFERRED_UNCERTAIN,
            ):
                partial.append(r.canonical_skill)
                if r.category == SkillEvidenceCategory.SKILLS_SECTION_ONLY:
                    unverified.append(r.canonical_skill)
                gaps.append(
                    PrioritizedSkillGap(
                        skill=r.canonical_skill,
                        priority="MEDIUM" if r.is_required else "LOW",
                        category=r.category,
                        recommendation=(
                            f"If you genuinely used {r.canonical_skill}, add a concrete project or experience bullet "
                            f"showing how you applied it rather than listing it only in Skills."
                        ),
                    )
                )
            else:
                missing.append(r.canonical_skill)
                gaps.append(
                    PrioritizedSkillGap(
                        skill=r.canonical_skill,
                        priority="HIGH" if r.is_required else "LOW",
                        category=r.category,
                        recommendation=(
                            f"No evidence for {r.canonical_skill} was found. Do not add it unless you have genuine experience; "
                            f"if you do, include a supporting bullet or document."
                        ),
                    )
                )

        # Keyword stuffing check on candidate's SKILLS section
        declared_skills = extract_canonical_skills(
            parsed_resume.sections.get(ResumeSectionType.SKILLS, "") or " ".join(parsed_resume.extracted_skills)
        )
        stuffing_warning = None
        if len(declared_skills) >= 6:
            proven_declared = sum(
                1 for s in declared_skills
                if any(
                    _find_non_negated_alias(b.raw_text, s) is not None
                    for b in parsed_resume.bullets
                )
            )
            ratio = proven_declared / len(declared_skills)
            if ratio < 0.35:
                stuffing_warning = (
                    f"Possible keyword stuffing: only {proven_declared}/{len(declared_skills)} "
                    f"listed skills are demonstrated in experience or project bullets."
                )

        alignment = round((weighted_sum / max_weight) * 100.0, 1) if max_weight > 0 else 0.0
        priority_order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
        gaps.sort(key=lambda g: (priority_order.get(g.priority, 3), g.skill))

        return EvidenceMatchReport(
            semantic_backend=semantic_backend,
            jd_alignment_score=alignment,
            parsed_jd=parsed_jd,
            skill_records=records,
            matched_requirements=matched,
            partially_supported_requirements=partial,
            missing_evidence=missing,
            unverified_skills=unverified,
            prioritized_skill_gaps=gaps,
            keyword_stuffing_warning=stuffing_warning,
        )
