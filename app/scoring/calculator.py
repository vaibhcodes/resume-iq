import re
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

from app.schemas.resume import ParsedResume, ResumeSectionType, BulletItem
from app.schemas.audit import SubScoreItem
from app.ingestion.pii_scrubber import ContactCompleteness
from app.nlp.lexical_analyzer import LexicalAnalyzer, ResumeLexicalSummary
from app.nlp.skill_verifier import SkillVerifier, SkillVerificationReport
from app.nlp.jd_matcher import SkillMatchMatrix, MatchMode
from app.auditor.llm_reviewer import XYZChecklist


class AuditScoreReport(BaseModel):
    """
    Complete output of the canonical 6-Pillar Scoring Calculator.
    Satisfies exact aggregation:
      overall_score ≈ deterministic_ratio * deterministic_score + (1 - deterministic_ratio) * llm_component_score
    """
    overall_score: float = Field(..., ge=0.0, le=100.0)
    profile_mode: str
    pillars: List[SubScoreItem] = Field(default_factory=list)
    deterministic_ratio: float = 0.75
    deterministic_score: float = Field(default=0.0, ge=0.0, le=100.0)
    llm_component_score: float = Field(default=0.0, ge=0.0, le=100.0)
    llm_available: bool = Field(default=False)

    @property
    def total_score(self) -> float:
        return self.overall_score


class ScoringCalculator:
    """
    Deterministic + Hybrid 6-Pillar Resume Scoring Calculator.
    Total: 100 Points.
    Weight Profiles:
    - GENERAL:
      1. Parseability & ATS Hygiene: 15 pts
      2. Project & Experience Depth: 25 pts
      3. Content Quality & Impact: 25 pts
      4. Skill & Role Alignment: 15 pts
      5. Grammar & Readability: 10 pts
      6. Professional Presentation: 10 pts
    - JD_MATCH:
      1. Parseability & ATS Hygiene: 15 pts
      2. Project & Experience Depth: 20 pts
      3. Content Quality & Impact: 15 pts
      4. Skill & Role Alignment: 30 pts
      5. Grammar & Readability: 10 pts
      6. Professional Presentation: 10 pts
    """

    CLICHE_BUZZWORDS = [
        "synergy", "go-getter", "think outside the box", "hard worker",
        "team player", "self-motivated", "detail-oriented", "results-driven",
        "fast learner", "proven track record", "dynamic", "thought leader"
    ]

    DATE_RANGE_PATTERN = re.compile(
        r'\b(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s*)?(?:19|20)\d{2}\s*[-–—]\s*(?:(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s*)?(?:19|20)\d{2}|Present|Current)\b',
        re.IGNORECASE
    )

    @classmethod
    def calculate_6_pillars(
        cls,
        parsed_resume: ParsedResume,
        contact_info: Optional[ContactCompleteness],
        lexical_summary: Optional[ResumeLexicalSummary] = None,
        skill_verification: Optional[SkillVerificationReport] = None,
        xyz_checklists: Optional[List[XYZChecklist]] = None,
        skill_matrix: Optional[SkillMatchMatrix] = None,
        mode: str = "GENERAL",
        profile: Optional[str] = None
    ) -> AuditScoreReport:
        effective_mode = profile or mode
        is_jd_mode = effective_mode in ("JD_MATCH", "TARGET_ROLE")
        pillars: List[SubScoreItem] = []

        if lexical_summary is None:
            lexical_summary = LexicalAnalyzer.analyze_resume(parsed_resume)
        if skill_verification is None:
            skill_verification = SkillVerifier.verify_skills(parsed_resume)
        if xyz_checklists is None:
            xyz_checklists = []

        # =========================================================================
        # PILLAR 1: Parseability & ATS Hygiene (15 pts General / 15 pts JD)
        # 100% Deterministic: layout warnings, standard section headers, contact completeness, date formats
        # =========================================================================
        p1_max = 15.0
        p1_earned = 15.0
        p1_deductions = []

        # Contact Completeness (max 5 pts of P1)
        if contact_info:
            if not contact_info.has_email:
                p1_earned -= 2.0
                p1_deductions.append("-2.0 pts: Missing email address in contact section.")
            if not contact_info.has_phone:
                p1_earned -= 1.5
                p1_deductions.append("-1.5 pts: Missing phone number in contact section.")
            if not contact_info.has_linkedin:
                p1_earned -= 1.0
                p1_deductions.append("-1.0 pts: Missing LinkedIn or professional profile link.")
            if not contact_info.has_location:
                p1_earned -= 0.5
                p1_deductions.append("-0.5 pts: Missing physical city/state location.")

        # Layout Warnings (max 4 pts deduction)
        if parsed_resume.layout_warnings:
            for w in parsed_resume.layout_warnings[:2]:
                p1_earned -= 2.0
                p1_deductions.append(f"-2.0 pts: Layout warning detected ({w}).")

        # Standard Section Headers (Education, Experience OR Projects, Skills)
        present_sections = set(parsed_resume.sections.keys())
        has_work_or_projects = (
            ResumeSectionType.EXPERIENCE in present_sections
            or (ResumeSectionType.PROJECTS in present_sections and len(parsed_resume.bullets) > 0)
        )
        if not has_work_or_projects:
            p1_earned -= 3.0
            p1_deductions.append("-3.0 pts: Missing standard 'Experience' or substantive 'Projects' section.")
        elif ResumeSectionType.EXPERIENCE not in present_sections:
            p1_deductions.append("Note: No 'Experience' section; evaluated fairly using academic/technical 'Projects'.")
        if ResumeSectionType.EDUCATION not in present_sections:
            p1_earned -= 1.5
            p1_deductions.append("-1.5 pts: Missing standard 'Education' section header.")
        if ResumeSectionType.SKILLS not in present_sections:
            p1_earned -= 1.5
            p1_deductions.append("-1.5 pts: Missing dedicated 'Skills' section header.")

        # Date Format Consistency
        has_dates = bool(cls.DATE_RANGE_PATTERN.search(parsed_resume.redacted_text))
        if not has_dates:
            p1_earned -= 1.0
            p1_deductions.append("-1.0 pts: Inconsistent or missing standard employment date ranges (e.g. '2021 - Present').")

        p1_earned = max(0.0, round(p1_earned, 1))
        pillars.append(SubScoreItem(
            category_name="Pillar 1: Parseability & ATS Hygiene",
            max_points=p1_max,
            earned_points=p1_earned,
            deductions_ledger=p1_deductions
        ))

        # =========================================================================
        # PILLAR 2: Project & Experience Depth (25 pts General / 20 pts JD)
        # Evaluated via XYZ accomplishment binary checklist
        # =========================================================================
        p2_max = 20.0 if is_jd_mode else 25.0
        p2_deductions = []

        total_chk = len(xyz_checklists)
        if total_chk > 0:
            what_ratio = sum(1 for c in xyz_checklists if c.has_clear_what_was_built) / total_chk
            how_ratio = sum(1 for c in xyz_checklists if c.has_technical_how) / total_chk
            outcome_ratio = sum(1 for c in xyz_checklists if c.has_measurable_outcome) / total_chk

            # Weighted: 30% What, 35% How, 35% Outcome
            depth_multiplier = (what_ratio * 0.30) + (how_ratio * 0.35) + (outcome_ratio * 0.35)
            p2_earned = round(depth_multiplier * p2_max, 1)

            if outcome_ratio < 0.60:
                missing_outcomes = sum(1 for c in xyz_checklists if not c.has_measurable_outcome)
                p2_deductions.append(f"-{round((0.60 - outcome_ratio) * p2_max * 0.35, 1)} pts: {missing_outcomes} bullet(s) lack a measurable business outcome (Y component in XYZ formula).")
            if how_ratio < 0.70:
                missing_how = sum(1 for c in xyz_checklists if not c.has_technical_how)
                p2_deductions.append(f"-{round((0.70 - how_ratio) * p2_max * 0.35, 1)} pts: {missing_how} bullet(s) lack specific technical methods or architecture (Z component in XYZ formula).")
            if what_ratio < 0.80:
                p2_deductions.append(f"-{round((0.80 - what_ratio) * p2_max * 0.30, 1)} pts: Vague descriptions of what feature/system was built.")
        else:
            p2_earned = round(p2_max * 0.4, 1)
            p2_deductions.append(f"-{p2_max - p2_earned} pts: No structured work experience or project bullets extracted.")

        p2_earned = max(0.0, min(p2_max, p2_earned))
        pillars.append(SubScoreItem(
            category_name="Pillar 2: Project & Experience Depth",
            max_points=p2_max,
            earned_points=p2_earned,
            deductions_ledger=p2_deductions
        ))

        # =========================================================================
        # PILLAR 3: Content Quality & Impact (25 pts General / 15 pts JD)
        # Deterministic: action verbs, metric density, passive voice, cliché buzzwords
        # =========================================================================
        p3_max = 15.0 if is_jd_mode else 25.0
        p3_earned = p3_max
        p3_deductions = []

        total_bullets = lexical_summary.total_bullets_analyzed
        if total_bullets > 0:
            # Action Verbs (target: >= 75%)
            v_ratio = lexical_summary.strong_action_verb_ratio
            if v_ratio < 0.75:
                v_ded = round((0.75 - v_ratio) * (p3_max * 0.40), 1)
                p3_earned -= v_ded
                p3_deductions.append(f"-{v_ded} pts: Only {int(v_ratio * 100)}% of bullets begin with strong technical action verbs (target is ≥75%).")

            # Metric Density (target: >= 60%)
            q_ratio = lexical_summary.quantified_bullet_ratio
            if q_ratio < 0.60:
                q_ded = round((0.60 - q_ratio) * (p3_max * 0.40), 1)
                p3_earned -= q_ded
                p3_deductions.append(f"-{q_ded} pts: Only {int(q_ratio * 100)}% of bullets contain quantified metrics (target is ≥60%).")

            # Passive Voice Penalty
            if lexical_summary.passive_bullet_count > 0:
                pass_ded = min(round(p3_max * 0.20, 1), lexical_summary.passive_bullet_count * 1.5)
                p3_earned -= pass_ded
                p3_deductions.append(f"-{pass_ded} pts: {lexical_summary.passive_bullet_count} bullet(s) use weak passive phrasing ('Responsible for', 'Worked on', etc.).")

            # Verb Repetition Penalty
            if lexical_summary.repeated_action_verbs:
                for verb, count in lexical_summary.repeated_action_verbs.items():
                    r_ded = round(min(3.0, (count - 3) * 1.0), 1)
                    p3_earned -= r_ded
                    p3_deductions.append(f"-{r_ded} pts: Action verb '{verb}' repeated {count} times (exceeds recommended ≤3 limit).")

            # Cliché Buzzwords Check
            resume_lower = parsed_resume.redacted_text.lower()
            found_cliches = [c for c in cls.CLICHE_BUZZWORDS if c in resume_lower]
            if found_cliches:
                c_ded = round(min(2.5, len(found_cliches) * 0.8), 1)
                p3_earned -= c_ded
                p3_deductions.append(f"-{c_ded} pts: Overused buzzwords detected ({', '.join(found_cliches[:3])}). Replace with concrete achievements.")
        else:
            p3_earned = 0.0
            p3_deductions.append(f"-{p3_max} pts: No bullets available for lexical quality analysis.")

        p3_earned = max(0.0, round(p3_earned, 1))
        pillars.append(SubScoreItem(
            category_name="Pillar 3: Content Quality & Impact",
            max_points=p3_max,
            earned_points=p3_earned,
            deductions_ledger=p3_deductions
        ))

        # =========================================================================
        # PILLAR 4: Skill & Role Alignment (15 pts General / 30 pts JD)
        # General: PROVEN_IN_WORK vs UNPROVEN_CLAIM ratio
        # JD Match: Exact & Semantic coverage
        # =========================================================================
        p4_max = 30.0 if is_jd_mode else 15.0
        p4_deductions = []

        if is_jd_mode and skill_matrix:
            # JD Match Mode
            p4_earned = round((skill_matrix.overall_alignment_score / 100.0) * p4_max, 1)

            # Record explicit unproven and missing deductions
            if skill_matrix.unproven_matches:
                unproven_names = [f"'{item.skill_name}'" for item in skill_matrix.unproven_matches[:3]]
                p4_deductions.append(
                    f"-{round(len(skill_matrix.unproven_matches) * 1.5, 1)} pts: Listed {', '.join(unproven_names)} in Skills, but neither is demonstrated in any Project or Experience bullet."
                )
            if skill_matrix.missing_skills:
                core_missing = [f"'{item.skill_name}'" for item in skill_matrix.missing_skills if item.is_core_requirement][:3]
                if core_missing:
                    p4_deductions.append(
                        f"Missing core competencies required by the target role: {', '.join(core_missing)}."
                    )
        else:
            # General Mode: Proven vs Unproven Skills
            proven_ratio = skill_verification.proven_ratio
            p4_earned = round(min(p4_max, (proven_ratio / 0.70) * p4_max), 1)

            if skill_verification.unproven_skills_count > 0:
                unproven_items = [f"'{s.skill_name}'" for s in skill_verification.verified_skills if s.status.value == "UNPROVEN_CLAIM"][:3]
                ded = round(p4_max - p4_earned, 1)
                p4_deductions.append(
                    f"-{ded} pts: Listed {', '.join(unproven_items)} in Skills, but neither is demonstrated in any Project or Experience bullet."
                )

        p4_earned = max(0.0, min(p4_max, p4_earned))
        pillars.append(SubScoreItem(
            category_name="Pillar 4: Skill & Role Alignment",
            max_points=p4_max,
            earned_points=p4_earned,
            deductions_ledger=p4_deductions
        ))

        # =========================================================================
        # PILLAR 5: Grammar & Readability (10 pts General / 10 pts JD)
        # 100% Deterministic: Length boundaries (<8 words, >35 words), repeated punctuation
        # =========================================================================
        p5_max = 10.0
        p5_earned = 10.0
        p5_deductions = []

        too_short_count = 0
        too_long_count = 0
        for b in lexical_summary.bullet_analyses:
            if b.length_warning == "TOO_SHORT":
                too_short_count += 1
            elif b.length_warning == "TOO_LONG":
                too_long_count += 1

        if too_short_count > 0:
            ded = round(min(3.0, too_short_count * 1.0), 1)
            p5_earned -= ded
            p5_deductions.append(f"-{ded} pts: {too_short_count} bullet(s) too short (<8 words) lacking substantive technical context.")

        if too_long_count > 0:
            ded = round(min(3.0, too_long_count * 1.5), 1)
            p5_earned -= ded
            p5_deductions.append(f"-{ded} pts: {too_long_count} bullet(s) too wordy (>35 words) exceeding recommended 1-2 line density.")

        # Check for multiple exclamation marks or double periods
        double_punct = len(re.findall(r'[!?]{2,}|\.{2,}', parsed_resume.redacted_text))
        if double_punct > 0:
            p5_earned -= 1.0
            p5_deductions.append(f"-1.0 pts: Detected {double_punct} instances of informal repeated punctuation.")

        p5_earned = max(0.0, round(p5_earned, 1))
        pillars.append(SubScoreItem(
            category_name="Pillar 5: Grammar & Readability",
            max_points=p5_max,
            earned_points=p5_earned,
            deductions_ledger=p5_deductions
        ))

        # =========================================================================
        # PILLAR 6: Professional Presentation (10 pts General / 10 pts JD)
        # 100% Deterministic: Section balance, bullet distribution, word count
        # =========================================================================
        p6_max = 10.0
        p6_earned = 10.0
        p6_deductions = []

        total_words = len(parsed_resume.redacted_text.split())
        if total_words < 150:
            p6_earned -= 4.0
            p6_deductions.append(f"-4.0 pts: Total resume word count ({total_words} words) is below minimum recommended 200 words.")
        elif total_words > 1100:
            p6_earned -= 2.0
            p6_deductions.append(f"-2.0 pts: Total resume word count ({total_words} words) exceeds recommended single/double page density.")

        # Bullet density check (deduplicated so repeated bullets never inflate count)
        unique_bullets = {
            (b.normalized_text or b.raw_text).strip().lower()
            for b in parsed_resume.bullets
            if (b.raw_text or "").strip()
        }
        total_exp_bullets = len(unique_bullets)
        if total_exp_bullets < 4:
            p6_earned -= 3.0
            p6_deductions.append(f"-3.0 pts: Only {total_exp_bullets} unique experience/project bullet(s) found (recommended is 4-12 bullets).")

        # Section diversity: candidate should have at least 3 distinct sections
        if len(present_sections) < 3:
            p6_earned -= 2.0
            p6_deductions.append("-2.0 pts: Insufficient section diversity (fewer than 3 functional sections detected).")

        p6_earned = max(0.0, round(p6_earned, 1))
        pillars.append(SubScoreItem(
            category_name="Pillar 6: Professional Presentation",
            max_points=p6_max,
            earned_points=p6_earned,
            deductions_ledger=p6_deductions
        ))

        # =========================================================================
        # TOTAL OVERALL SCORE & EXACT MATHEMATICAL AGGREGATION
        # Pillar 2 (25 pts GENERAL / 20 pts JD_MATCH) uses XYZ checklists.
        # Remaining 5 pillars are deterministic (75 pts GENERAL / 80 pts JD_MATCH).
        # =========================================================================
        det_max = sum(p.max_points for p in pillars if "Pillar 2" not in p.category_name)
        det_earned = sum(p.earned_points for p in pillars if "Pillar 2" not in p.category_name)
        llm_max = p2_max
        llm_earned = p2_earned

        overall_score = round(sum(p.earned_points for p in pillars), 1)
        deterministic_ratio = round(det_max / 100.0, 2)
        deterministic_score = round((det_earned / det_max) * 100.0, 1) if det_max > 0 else 0.0
        llm_component_score = round((llm_earned / llm_max) * 100.0, 1) if llm_max > 0 else 0.0

        return AuditScoreReport(
            overall_score=min(100.0, max(0.0, overall_score)),
            profile_mode=effective_mode,
            pillars=pillars,
            deterministic_ratio=deterministic_ratio,
            deterministic_score=deterministic_score,
            llm_component_score=llm_component_score,
            llm_available=bool(xyz_checklists),
        )
