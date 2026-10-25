from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

from app.schemas.resume import ParsedResume, ResumeSectionType
from app.schemas.audit import SubScoreItem
from app.ingestion.pii_scrubber import ContactCompleteness
from app.nlp.lexical_analyzer import LexicalAnalyzer, ResumeLexicalSummary
from app.nlp.skill_verifier import SkillVerifier, SkillVerificationReport
from app.nlp.semantic_matcher import SemanticJobMatcher


class TransparentScoreResult(BaseModel):
    """
    Transparent 100-point rubric calculation result.
    Accounts for at least 65% of the overall composite score.
    """
    total_deterministic_score: float = Field(..., ge=0.0, le=100.0)
    sub_scores: List[SubScoreItem] = Field(default_factory=list)
    contact_completeness: Dict[str, Any]
    lexical_summary: Dict[str, Any]
    skill_verification: Dict[str, Any]
    jd_match_summary: Dict[str, Any]


class RubricCalculator:
    """
    Transparent 100-Point Deterministic Rubric Calculator.
    Breakdown:
    1. Impact & Quantification (25 pts)
    2. Action Verbs & Active Voice (25 pts)
    3. Cross-Section Skill Verification (20 pts)
    4. Structure, Completeness & Formatting (15 pts)
    5. JD Match or Core Competency Density (15 pts)
    Total = 100 pts
    """

    @classmethod
    def calculate_rubric(
        cls, 
        parsed_resume: ParsedResume,
        contact_info: Optional[ContactCompleteness] = None,
        job_description: Optional[str] = None
    ) -> TransparentScoreResult:
        sub_scores: List[SubScoreItem] = []

        # 1. Lexical Analysis
        lexical = LexicalAnalyzer.analyze_resume(parsed_resume)

        # 2. Skill Verification
        skills_report = SkillVerifier.verify_skills(parsed_resume)

        # 3. JD Semantic Alignment
        jd_match = SemanticJobMatcher.analyze_jd_match(
            resume_text=parsed_resume.redacted_text,
            extracted_skills=parsed_resume.extracted_skills,
            job_description=job_description or ""
        )

        # ---------------- CATEGORY 1: Impact & Quantification (25 pts) ----------------
        q_ratio = lexical.quantified_bullet_ratio
        # Benchmark: >= 60% quantified bullets achieves full score
        earned_quant = min(25.0, (q_ratio / 0.60) * 25.0)
        quant_deductions = []
        if q_ratio < 0.60:
            missing_pct = int((0.60 - q_ratio) * 100)
            deduction = round(25.0 - earned_quant, 1)
            quant_deductions.append(f"-{deduction} pts: Only {int(q_ratio * 100)}% of bullets contain quantified metrics (target is ≥60%).")

        sub_scores.append(SubScoreItem(
            category_name="Impact & Quantification",
            max_points=25.0,
            earned_points=round(earned_quant, 2),
            deductions_ledger=quant_deductions
        ))

        # ---------------- CATEGORY 2: Action Verbs & Voice (25 pts) ----------------
        v_ratio = lexical.strong_action_verb_ratio
        # Benchmark: >= 75% strong action verbs achieves full score
        base_verb = min(25.0, (v_ratio / 0.75) * 25.0)
        verb_deductions = []
        
        # Deduct for passive phrasing
        passive_penalty = min(8.0, lexical.passive_bullet_count * 2.0)
        if passive_penalty > 0:
            verb_deductions.append(f"-{passive_penalty} pts: {lexical.passive_bullet_count} bullet(s) contain weak/passive phrasing.")

        # Deduct for excessive verb repetition (>3x)
        rep_penalty = 0.0
        if lexical.repeated_action_verbs:
            for verb, count in lexical.repeated_action_verbs.items():
                p = (count - 3) * 1.5
                rep_penalty += p
                verb_deductions.append(f"-{p} pts: Verb '{verb}' repeated {count} times (limit is ≤3).")
            rep_penalty = min(6.0, rep_penalty)

        earned_verb = max(0.0, base_verb - passive_penalty - rep_penalty)
        sub_scores.append(SubScoreItem(
            category_name="Action Verbs & Voice",
            max_points=25.0,
            earned_points=round(earned_verb, 2),
            deductions_ledger=verb_deductions
        ))

        # ---------------- CATEGORY 3: Cross-Section Skill Verification (20 pts) ----------------
        # Benchmark: >= 65% of skills listed in SKILLS are demonstrated in work bullets
        proven_ratio = skills_report.proven_ratio
        earned_skills = min(20.0, (proven_ratio / 0.65) * 20.0)
        skills_deductions = []
        if proven_ratio < 0.65 and skills_report.total_skills_claimed > 0:
            deduction = round(20.0 - earned_skills, 1)
            skills_deductions.append(
                f"-{deduction} pts: {skills_report.unproven_skills_count} of {skills_report.total_skills_claimed} skills are unproven claims without work/project evidence."
            )

        sub_scores.append(SubScoreItem(
            category_name="Cross-Section Skill Verification",
            max_points=20.0,
            earned_points=round(earned_skills, 2),
            deductions_ledger=skills_deductions
        ))

        # ---------------- CATEGORY 4: Structure, Completeness & Formatting (15 pts) ----------------
        earned_struct = 15.0
        struct_deductions = []
        
        if contact_info and contact_info.completeness_score < 7.0:
            ded = round((7.0 - contact_info.completeness_score) * 0.8, 1)
            earned_struct -= ded
            struct_deductions.append(f"-{ded} pts: Incomplete contact information (missing phone, email, or LinkedIn).")

        if len(parsed_resume.bullets) < 4:
            earned_struct -= 4.0
            struct_deductions.append("-4.0 pts: Low bullet density (fewer than 4 work experience bullets).")

        if parsed_resume.layout_warnings:
            earned_struct -= 2.0
            struct_deductions.append(f"-2.0 pts: Layout warnings detected ({parsed_resume.layout_warnings[0]}).")

        earned_struct = max(3.0, earned_struct)
        sub_scores.append(SubScoreItem(
            category_name="Structure & ATS Formatting",
            max_points=15.0,
            earned_points=round(earned_struct, 2),
            deductions_ledger=struct_deductions
        ))

        # ---------------- CATEGORY 5: JD Alignment or Core Competency (15 pts) ----------------
        earned_jd = (jd_match["alignment_score"] / 100.0) * 15.0
        jd_deductions = []
        if jd_match["has_jd"] and jd_match["missing_keywords"]:
            missing_sample = ", ".join(jd_match["missing_keywords"][:4])
            jd_deductions.append(f"Missing key JD competencies: {missing_sample}")

        sub_scores.append(SubScoreItem(
            category_name="Job Alignment & Keywords",
            max_points=15.0,
            earned_points=round(earned_jd, 2),
            deductions_ledger=jd_deductions
        ))

        # ---------------- TOTAL DETERMINISTIC SCORE ----------------
        total_deterministic_score = round(sum(s.earned_points for s in sub_scores), 1)

        return TransparentScoreResult(
            total_deterministic_score=min(100.0, total_deterministic_score),
            sub_scores=sub_scores,
            contact_completeness=contact_info.model_dump() if contact_info else {},
            lexical_summary=lexical.model_dump(),
            skill_verification=skills_report.model_dump(),
            jd_match_summary=jd_match
        )
