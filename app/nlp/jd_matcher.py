import os
import json
import re
from enum import Enum
from typing import List, Dict, Any, Optional, Set, Tuple
from pydantic import BaseModel, Field

from app.schemas.resume import ParsedResume, ResumeSectionType, BulletItem
from app.nlp.skill_verifier import SkillVerifier, SkillStatus
from app.nlp.semantic_matcher import SemanticJobMatcher


class MatchMode(str, Enum):
    GENERAL = "GENERAL"
    TARGET_ROLE = "TARGET_ROLE"
    JD_MATCH = "JD_MATCH"


class MatchTier(str, Enum):
    TIER1_EXACT = "TIER1_EXACT"
    TIER1_ALIAS = "TIER1_ALIAS"
    TIER2_SEMANTIC = "TIER2_SEMANTIC"
    UNMATCHED = "UNMATCHED"


class SkillMatchCategoryItem(BaseModel):
    """
    Representation of an individual skill match status with evidence or honest recommendation.
    """
    skill_name: str
    canonical_name: str
    match_tier: MatchTier
    evidence_bullet_ids: List[str] = Field(default_factory=list)
    evidence_snippet: Optional[str] = None
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    is_core_requirement: bool = True
    recommendation: Optional[str] = None


class SkillMatchMatrix(BaseModel):
    """
    Comprehensive skill match matrix categorizing skills into:
    - strong_matches (in JD/Role + proven in work/projects)
    - unproven_matches (in JD/Role + only listed in resume Skills section)
    - missing_skills (in JD/Role + absent from resume with honest non-fabricating recommendations)
    """
    mode: MatchMode
    target_role_or_title: Optional[str] = None
    overall_alignment_score: float = Field(..., ge=0.0, le=100.0)
    tier1_exact_match_ratio: float = Field(..., ge=0.0, le=1.0)
    tier2_semantic_alignment_score: float = Field(..., ge=0.0, le=1.0)
    
    strong_matches: List[SkillMatchCategoryItem] = Field(default_factory=list)
    unproven_matches: List[SkillMatchCategoryItem] = Field(default_factory=list)
    missing_skills: List[SkillMatchCategoryItem] = Field(default_factory=list)
    
    expected_project_archetypes: List[str] = Field(default_factory=list)
    actionable_recommendations: List[str] = Field(default_factory=list)


class JobDescriptionMatcher:
    """
    Two-Tier Job Description & Target-Role Matching Engine.
    Tier 1: Exact & Alias technical keyword matching.
    Tier 2: Semantic embedding cosine similarity (sentence-transformers).
    """

    _benchmarks: Optional[Dict[str, Any]] = None

    @classmethod
    def get_role_benchmarks(cls) -> Dict[str, Any]:
        """Loads predefined benchmark role profiles from role_benchmarks.json."""
        if cls._benchmarks is None:
            curr_dir = os.path.dirname(__file__)
            benchmark_path = os.path.join(curr_dir, "role_benchmarks.json")
            if os.path.exists(benchmark_path):
                with open(benchmark_path, "r", encoding="utf-8") as f:
                    cls._benchmarks = json.load(f)
            else:
                cls._benchmarks = {}
        return cls._benchmarks

    @classmethod
    def decompose_job_description(cls, jd_text: str) -> Dict[str, Any]:
        """
        Decomposes raw JD text into required hard skills, preferred skills,
        and core responsibility sentences.
        """
        lines = [l.strip() for l in jd_text.split("\n") if l.strip()]
        required_skills: Set[str] = set()
        preferred_skills: Set[str] = set()
        responsibilities: List[str] = []

        is_preferred_section = False
        is_resp_section = False

        # Scan for known technical terms in the text
        all_known_tech = set(SkillVerifier.SKILL_ALIASES.keys())
        for aliases in SkillVerifier.SKILL_ALIASES.values():
            all_known_tech.update(aliases)

        # Extended technical skills lexicon for JD parsing
        extended_lexicon = all_known_tech.union({
            "sql", "nosql", "linux", "git", "ci/cd", "rest", "soap", "grpc",
            "terraform", "ansible", "jenkins", "gitlab", "github actions",
            "spark", "hadoop", "airflow", "snowflake", "bigquery", "redshift",
            "tableau", "power bi", "looker", "excel", "pandas", "numpy",
            "scipy", "scikit-learn", "xgboost", "lightgbm", "pytorch", "tensorflow",
            "keras", "llm", "rag", "langchain", "transformers", "huggingface",
            "cuda", "html", "css", "sass", "tailwind", "bootstrap", "vue",
            "angular", "svelte", "react", "next.js", "node", "express", "django",
            "fastapi", "flask", "spring", "spring boot", "asp.net", "c#", "c++",
            "java", "scala", "rust", "go", "golang", "ruby", "php", "swift", "kotlin"
        })

        for line in lines:
            line_upper = line.upper()
            if any(k in line_upper for k in ("PREFERRED", "NICE TO HAVE", "BONUS", "PLUS", "DESIRED")):
                is_preferred_section = True
                is_resp_section = False
            elif any(k in line_upper for k in ("REQUIREMENTS", "QUALIFICATIONS", "MUST HAVE", "WHAT YOU BRING")):
                is_preferred_section = False
                is_resp_section = False
            elif any(k in line_upper for k in ("RESPONSIBILITIES", "WHAT YOU'LL DO", "WHAT YOU WILL DO", "DUTIES")):
                is_resp_section = True
                is_preferred_section = False

            if is_resp_section and len(line.split()) >= 4:
                responsibilities.append(line)

            # Match technical tokens in line
            line_lower = line.lower()
            for tech in extended_lexicon:
                pattern = re.compile(rf'\b{re.escape(tech)}\b', re.IGNORECASE)
                if pattern.search(line_lower):
                    if is_preferred_section:
                        preferred_skills.add(tech)
                    else:
                        required_skills.add(tech)

        return {
            "required_skills": sorted(list(required_skills)),
            "preferred_skills": sorted(list(preferred_skills)),
            "responsibilities": responsibilities[:10]
        }

    @classmethod
    def match(
        cls,
        parsed_resume: ParsedResume,
        mode: MatchMode = MatchMode.GENERAL,
        target_role: Optional[str] = None,
        job_description: Optional[str] = None
    ) -> SkillMatchMatrix:
        """
        Executes Two-Tier matching across the selected mode (GENERAL, TARGET_ROLE, JD_MATCH).
        """
        # 1. Determine target skills and archetypes based on mode
        benchmarks = cls.get_role_benchmarks()
        target_skills_info: Dict[str, bool] = {}  # skill -> is_core
        archetypes: List[str] = []
        target_title = None
        responsibilities_to_check: List[str] = []

        if mode == MatchMode.TARGET_ROLE:
            role_key = target_role or "Backend SWE"
            # Fuzzy match benchmark key
            matched_key = None
            for key in benchmarks.keys():
                if role_key.lower() in key.lower():
                    matched_key = key
                    break
            if not matched_key:
                matched_key = "Backend SWE"

            profile = benchmarks[matched_key]
            target_title = profile["role_title"]
            archetypes = profile.get("expected_project_archetypes", [])

            for s in profile.get("core_skills", []):
                target_skills_info[s.lower()] = True
            for s in profile.get("preferred_skills", []):
                target_skills_info[s.lower()] = False

        elif mode == MatchMode.JD_MATCH and job_description:
            parsed_jd = cls.decompose_job_description(job_description)
            target_title = "User Supplied Job Description"
            responsibilities_to_check = parsed_jd["responsibilities"]
            for s in parsed_jd["required_skills"]:
                target_skills_info[s.lower()] = True
            for s in parsed_jd["preferred_skills"]:
                target_skills_info[s.lower()] = False
            # Fallback if JD was minimal
            if not target_skills_info:
                # Extract key words
                words = re.findall(r'\b[A-Za-z0-9+#.-]{3,}\b', job_description.lower())
                stopwords = {"with", "that", "this", "from", "have", "will", "your", "must", "work", "team", "role"}
                for w in words:
                    if w not in stopwords and len(w) > 3:
                        target_skills_info[w] = True
                    if len(target_skills_info) >= 15:
                        break

        else:
            # GENERAL mode: uses extracted skills plus general engineering core
            target_title = "General Software Engineering Benchmark"
            general_core = ["git", "testing", "ci/cd", "apis", "databases", "docker", "clean code"]
            for s in general_core:
                target_skills_info[s] = True
            for s in parsed_resume.extracted_skills:
                target_skills_info[s.lower()] = False

        # 2. Extract Work Bullets & Claimed Skills
        work_bullets = [
            b for b in parsed_resume.bullets
            if b.section in (ResumeSectionType.EXPERIENCE, ResumeSectionType.PROJECTS)
        ]
        claimed_skills_lower = {s.lower() for s in parsed_resume.extracted_skills}

        # 3. Two-Tier Matching for Each Target Skill
        strong_matches: List[SkillMatchCategoryItem] = []
        unproven_matches: List[SkillMatchCategoryItem] = []
        missing_skills: List[SkillMatchCategoryItem] = []

        total_target_skills = len(target_skills_info)
        tier1_exact_count = 0
        tier2_semantic_count = 0

        for skill, is_core in target_skills_info.items():
            aliases = SkillVerifier.get_aliases_for_term(skill)
            canonical = next(iter(aliases))

            # Tier 1: Check work bullets for direct or alias mention
            matched_bullet_ids: List[str] = []
            evidence_snippet: Optional[str] = None
            is_alias_match = False

            for b in work_bullets:
                b_text = b.raw_text
                for alias in aliases:
                    if "++" in alias or "#" in alias:
                        pattern = re.compile(rf'(?:^|\s){re.escape(alias)}(?:$|\s|[.,;])', re.IGNORECASE)
                    else:
                        pattern = re.compile(rf'\b{re.escape(alias)}\b', re.IGNORECASE)

                    if pattern.search(b_text):
                        if b.id not in matched_bullet_ids:
                            matched_bullet_ids.append(b.id)
                            if not evidence_snippet:
                                evidence_snippet = b_text
                        if alias != skill:
                            is_alias_match = True

            # Check if skill is claimed in the Skills section
            is_claimed_in_skills = any(
                a in claimed_skills_lower or any(a in cs for cs in claimed_skills_lower)
                for a in aliases
            )

            if matched_bullet_ids:
                # Strong Match: demonstrated with project/work evidence
                tier1_exact_count += 1
                strong_matches.append(SkillMatchCategoryItem(
                    skill_name=skill,
                    canonical_name=canonical,
                    match_tier=MatchTier.TIER1_ALIAS if is_alias_match else MatchTier.TIER1_EXACT,
                    evidence_bullet_ids=matched_bullet_ids,
                    evidence_snippet=evidence_snippet,
                    confidence_score=1.0,
                    is_core_requirement=is_core
                ))
            elif is_claimed_in_skills:
                # Unproven Match: listed in resume skills, but absent in work experience
                unproven_matches.append(SkillMatchCategoryItem(
                    skill_name=skill,
                    canonical_name=canonical,
                    match_tier=MatchTier.UNMATCHED,
                    confidence_score=0.5,
                    is_core_requirement=is_core,
                    recommendation=(
                        f"Skill '{skill}' is listed in your Skills section but never demonstrated in your Experience or Projects bullets. "
                        f"Add a concrete bullet showing how you used {skill} in production or a personal project."
                    )
                ))
            else:
                # Tier 2: Check for semantic alignment with work bullets
                semantic_hit = False
                best_sim = 0.0
                best_bullet_id = None
                best_snippet = None

                for b in work_bullets:
                    sim = SemanticJobMatcher.compute_cosine_similarity(skill, b.raw_text)
                    if sim > best_sim:
                        best_sim = sim
                        best_bullet_id = b.id
                        best_snippet = b.raw_text

                # Threshold for conceptual alignment
                if best_sim >= 0.55 and best_bullet_id:
                    tier2_semantic_count += 1
                    strong_matches.append(SkillMatchCategoryItem(
                        skill_name=skill,
                        canonical_name=canonical,
                        match_tier=MatchTier.TIER2_SEMANTIC,
                        evidence_bullet_ids=[best_bullet_id],
                        evidence_snippet=best_snippet,
                        confidence_score=round(best_sim, 2),
                        is_core_requirement=is_core
                    ))
                else:
                    # Missing Skill: generate honest non-fabricating recommendation
                    missing_skills.append(SkillMatchCategoryItem(
                        skill_name=skill,
                        canonical_name=canonical,
                        match_tier=MatchTier.UNMATCHED,
                        confidence_score=0.0,
                        is_core_requirement=is_core,
                        recommendation=(
                            f"Missing target competency '{skill}'. Do not fabricate this experience on your resume. "
                            f"Build a standalone GitHub project demonstrating {skill} or take a verified practical course before listing it."
                        )
                    ))

        # 4. Overall Alignment & Metrics
        tier1_ratio = round(tier1_exact_count / total_target_skills, 2) if total_target_skills > 0 else 1.0

        # Weighted Alignment Score:
        # Core skills account for 70% of potential points, preferred account for 30%.
        # Strong (proven) match: 100% of skill points
        # Unproven match: 50% of skill points
        # Semantic match: 80% of skill points
        core_skills_list = [s for s, is_core in target_skills_info.items() if is_core]
        pref_skills_list = [s for s, is_core in target_skills_info.items() if not is_core]

        total_core = len(core_skills_list)
        total_pref = len(pref_skills_list)

        core_pts = 0.0
        for item in strong_matches:
            if item.is_core_requirement:
                core_pts += 1.0 if item.match_tier != MatchTier.TIER2_SEMANTIC else 0.8
        for item in unproven_matches:
            if item.is_core_requirement:
                core_pts += 0.5

        pref_pts = 0.0
        for item in strong_matches:
            if not item.is_core_requirement:
                pref_pts += 1.0 if item.match_tier != MatchTier.TIER2_SEMANTIC else 0.8
        for item in unproven_matches:
            if not item.is_core_requirement:
                pref_pts += 0.5

        core_score = (core_pts / total_core * 70.0) if total_core > 0 else 70.0
        pref_score = (pref_pts / total_pref * 30.0) if total_pref > 0 else 30.0

        # When there are no preferred skills, core takes the full 100%
        if total_pref == 0 and total_core > 0:
            overall_score = round(min(100.0, (core_pts / total_core) * 100.0), 1)
        elif total_core == 0 and total_pref > 0:
            overall_score = round(min(100.0, (pref_pts / total_pref) * 100.0), 1)
        else:
            overall_score = round(min(100.0, core_score + pref_score), 1)

        # Boost baseline if candidate demonstrates deep core competencies (>4 strong matches)
        if len(strong_matches) >= 4 and overall_score < 50.0:
            overall_score = min(100.0, round(overall_score + 15.0, 1))

        # Overall semantic similarity score across entire resume and JD
        semantic_score = 0.0
        if job_description:
            semantic_score = SemanticJobMatcher.compute_cosine_similarity(
                parsed_resume.redacted_text,
                job_description
            )
        else:
            semantic_score = tier1_ratio

        # Actionable recommendations
        recommendations: List[str] = []
        if unproven_matches:
            sample_unproven = ", ".join([item.skill_name for item in unproven_matches[:3]])
            recommendations.append(
                f"Back up unproven skills ({sample_unproven}) by integrating specific metrics and project outcomes into your bullets."
            )
        if missing_skills:
            sample_missing = ", ".join([item.skill_name for item in missing_skills[:3] if item.is_core_requirement])
            if sample_missing:
                recommendations.append(
                    f"Address core skill gaps in [{sample_missing}] by completing hands-on portfolio projects. Never fabricate unworked experience."
                )
        if archetypes:
            recommendations.append(
                f"Benchmark your projects against expected archetypes: {archetypes[0]}."
            )

        return SkillMatchMatrix(
            mode=mode,
            target_role_or_title=target_title,
            overall_alignment_score=overall_score,
            tier1_exact_match_ratio=tier1_ratio,
            tier2_semantic_alignment_score=round(semantic_score, 2),
            strong_matches=strong_matches,
            unproven_matches=unproven_matches,
            missing_skills=missing_skills,
            expected_project_archetypes=archetypes,
            actionable_recommendations=recommendations
        )
