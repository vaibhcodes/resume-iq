import re
import uuid
from typing import Dict, List, Tuple, Optional

from app.schemas.resume import ResumeSectionType, BulletItem, ParsedResume
from app.ingestion.normalizer import (
    extract_canonical_skills,
    extract_numerical_info,
    normalize_text,
)


class ResumeSegmenter:
    """
    Partitions raw text into canonical ResumeSectionType sections
    and splits experience/projects into structured BulletItem objects.
    """

    SECTION_CANONICAL_MAP: Dict[str, ResumeSectionType] = {
        # CONTACT
        "CONTACT": ResumeSectionType.CONTACT,
        "CONTACT INFORMATION": ResumeSectionType.CONTACT,
        "PERSONAL INFORMATION": ResumeSectionType.CONTACT,

        # SUMMARY
        "SUMMARY": ResumeSectionType.SUMMARY,
        "PROFESSIONAL SUMMARY": ResumeSectionType.SUMMARY,
        "EXECUTIVE SUMMARY": ResumeSectionType.SUMMARY,
        "PROFILE": ResumeSectionType.SUMMARY,
        "ABOUT ME": ResumeSectionType.SUMMARY,
        "OBJECTIVE": ResumeSectionType.SUMMARY,
        "CAREER OBJECTIVE": ResumeSectionType.SUMMARY,

        # EXPERIENCE
        "EXPERIENCE": ResumeSectionType.EXPERIENCE,
        "WORK EXPERIENCE": ResumeSectionType.EXPERIENCE,
        "PROFESSIONAL EXPERIENCE": ResumeSectionType.EXPERIENCE,
        "EMPLOYMENT HISTORY": ResumeSectionType.EXPERIENCE,
        "CAREER HISTORY": ResumeSectionType.EXPERIENCE,
        "WORK HISTORY": ResumeSectionType.EXPERIENCE,

        # EDUCATION
        "EDUCATION": ResumeSectionType.EDUCATION,
        "ACADEMIC BACKGROUND": ResumeSectionType.EDUCATION,
        "EDUCATION AND TRAINING": ResumeSectionType.EDUCATION,
        "ACADEMIC CREDENTIALS": ResumeSectionType.EDUCATION,

        # PROJECTS
        "PROJECTS": ResumeSectionType.PROJECTS,
        "KEY PROJECTS": ResumeSectionType.PROJECTS,
        "TECHNICAL PROJECTS": ResumeSectionType.PROJECTS,
        "PERSONAL PROJECTS": ResumeSectionType.PROJECTS,
        "SELECTED PROJECTS": ResumeSectionType.PROJECTS,

        # SKILLS
        "SKILLS": ResumeSectionType.SKILLS,
        "TECHNICAL SKILLS": ResumeSectionType.SKILLS,
        "CORE COMPETENCIES": ResumeSectionType.SKILLS,
        "AREAS OF EXPERTISE": ResumeSectionType.SKILLS,
        "TECHNOLOGIES": ResumeSectionType.SKILLS,
        "TOOLSET": ResumeSectionType.SKILLS,

        # ACHIEVEMENTS
        "ACHIEVEMENTS": ResumeSectionType.ACHIEVEMENTS,
        "KEY ACHIEVEMENTS": ResumeSectionType.ACHIEVEMENTS,
        "AWARDS": ResumeSectionType.ACHIEVEMENTS,
        "HONORS": ResumeSectionType.ACHIEVEMENTS,
        "PUBLICATIONS": ResumeSectionType.ACHIEVEMENTS,
        "CERTIFICATIONS": ResumeSectionType.ACHIEVEMENTS,
        "CERTIFICATES": ResumeSectionType.ACHIEVEMENTS,
        "LICENSES": ResumeSectionType.ACHIEVEMENTS,
    }

    BULLET_PREFIX_PATTERN = re.compile(r'^\s*[\u2022\u2023\u25E6\u2043\u2219\*\-\+]\s*')
    
    METRIC_PATTERN = re.compile(
        r'\b\d+(?:\.\d+)?%|[\$€£]\s*\d+|\b\d+\+?\s*(?:users|rps|qps|ms|sec|seconds|clients|records|engineers|k|m|million|billion|gb|tb|tb/s|mb/s)\b',
        re.IGNORECASE
    )

    ACTION_VERBS = {
        "architected", "engineered", "developed", "spearheaded", "optimized",
        "designed", "streamlined", "automated", "scaled", "deployed",
        "orchestrated", "built", "accelerated", "reduced", "increased",
        "championed", "delivered", "overhauled", "transformed", "pioneered",
        "established", "implemented", "mentored", "directed", "authored",
        "standardized", "integrated", "executed", "formulated", "curated"
    }

    @classmethod
    def partition_sections(cls, text: str) -> Dict[ResumeSectionType, str]:
        """
        Partitions clean text into canonical ResumeSectionType mapping.
        """
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        sections: Dict[ResumeSectionType, List[str]] = {ResumeSectionType.CONTACT: []}
        current_type = ResumeSectionType.CONTACT

        for line in lines:
            # Check if this line is an ATS section header
            # Normalize header candidate
            candidate_clean = re.sub(r'[^A-Za-z0-9\s]', '', line).strip().upper()
            matched_type = None

            for header_str, sec_type in cls.SECTION_CANONICAL_MAP.items():
                if candidate_clean == header_str or candidate_clean.startswith(header_str + " "):
                    matched_type = sec_type
                    break

            if matched_type and len(candidate_clean.split()) <= 4:
                current_type = matched_type
                if current_type not in sections:
                    sections[current_type] = []
            else:
                sections[current_type].append(line)

        return {k: "\n".join(v) for k, v in sections.items() if v}

    @classmethod
    def extract_bullets_from_text(
        cls, 
        section_text: str, 
        section_type: ResumeSectionType
    ) -> List[BulletItem]:
        """
        Parses section text into structured BulletItem instances.
        Accurately discards role / company header titles, multi-line wrapping,
        and POS-tags action verbs and quantitative metrics.
        """
        lines = [l.strip() for l in section_text.split("\n") if l.strip()]
        bullet_items: List[BulletItem] = []
        current_bullet_text: Optional[str] = None
        line_num = 1

        for idx, line in enumerate(lines, start=1):
            # Header filter: Skip lines with company pipes, date ranges, or bold titles (e.g. 'Role | Company')
            is_company_or_date = (
                ("|" in line) or
                (" - Present" in line) or
                (re.search(r'\b(?:19|20)\d{2}\s*[-–]\s*(?:(?:19|20)\d{2}|Present)\b', line, re.IGNORECASE) is not None) or
                (len(line.split()) <= 5 and not cls.BULLET_PREFIX_PATTERN.match(line) and not line.endswith("."))
            )

            if is_company_or_date and not cls.BULLET_PREFIX_PATTERN.match(line):
                if current_bullet_text:
                    bullet_items.append(cls._build_bullet_item(current_bullet_text, section_type, line_num))
                    current_bullet_text = None
                continue

            if cls.BULLET_PREFIX_PATTERN.match(line):
                if current_bullet_text:
                    bullet_items.append(cls._build_bullet_item(current_bullet_text, section_type, line_num))
                current_bullet_text = cls.BULLET_PREFIX_PATTERN.sub('', line).strip()
                line_num = idx
            elif current_bullet_text and not line.isupper() and len(line.split()) > 2:
                # Wrapped continuation of previous bullet
                current_bullet_text += " " + line
            else:
                if current_bullet_text:
                    bullet_items.append(cls._build_bullet_item(current_bullet_text, section_type, line_num))
                    current_bullet_text = None
                if len(line.split()) >= 4 and not line.isupper():
                    bullet_items.append(cls._build_bullet_item(line, section_type, idx))

        if current_bullet_text:
            bullet_items.append(cls._build_bullet_item(current_bullet_text, section_type, line_num))

        return bullet_items

    @classmethod
    def _build_bullet_item(cls, text: str, section: ResumeSectionType, line_number: int) -> BulletItem:
        cleaned_text = text.strip()
        norm_text = normalize_text(cleaned_text, collapse_lines=True)
        words = re.findall(r'\b[A-Za-z0-9+#.-]+\b', norm_text.lower())
        first_word = words[0] if words else ""
        has_verb = first_word in cls.ACTION_VERBS
        numerical_info = extract_numerical_info(norm_text)
        has_metric = bool(cls.METRIC_PATTERN.search(norm_text) or numerical_info)
        skills = extract_canonical_skills(norm_text)

        return BulletItem(
            id=f"bullet_{uuid.uuid4().hex[:8]}",
            section=section,
            raw_text=cleaned_text,
            normalized_text=norm_text,
            line_number=line_number,
            has_action_verb=has_verb,
            has_metric=has_metric,
            word_count=len(words),
            extracted_skills=skills,
            numerical_info=numerical_info,
        )

    @classmethod
    def build_parsed_resume(
        cls,
        redacted_text: str,
        filename: Optional[str] = None,
        layout_warnings: Optional[List[str]] = None
    ) -> ParsedResume:
        """
        Builds complete ParsedResume Pydantic v2 model from sanitized text.
        Preserves original redacted text while populating normalized bullets,
        canonical skills, education entries, and certifications.
        """
        sections = cls.partition_sections(redacted_text)

        all_bullets: List[BulletItem] = []
        seen_bullets = set()
        for sec_type, sec_text in sections.items():
            if sec_type in (ResumeSectionType.EXPERIENCE, ResumeSectionType.PROJECTS):
                for item in cls.extract_bullets_from_text(sec_text, sec_type):
                    dedup_key = (item.normalized_text or item.raw_text).lower()
                    if dedup_key not in seen_bullets:
                        seen_bullets.add(dedup_key)
                        all_bullets.append(item)

        # Extract normalized technical skill tokens (preserve explicit SKILLS list + canonical detection)
        skills_text = sections.get(ResumeSectionType.SKILLS, "")
        skill_candidates = [s.strip() for s in re.split(r'[,|•\n/]', skills_text) if len(s.strip()) > 1]
        canonical_from_skills = extract_canonical_skills(skills_text)
        unique_skills = list(dict.fromkeys(skill_candidates + canonical_from_skills))[:45]

        # Extract education and certification entries
        edu_text = sections.get(ResumeSectionType.EDUCATION, "")
        education_entries = [ln.strip() for ln in edu_text.splitlines() if ln.strip()]

        ach_text = sections.get(ResumeSectionType.ACHIEVEMENTS, "")
        cert_pattern = re.compile(r'\b(?:certif|aws|azure|gcp|kubernetes|cka|ckad|pmp|oracle|cisco|coursera)\b', re.IGNORECASE)
        certifications = [ln.strip() for ln in ach_text.splitlines() if ln.strip() and cert_pattern.search(ln)]

        return ParsedResume(
            version_id=f"v_{uuid.uuid4().hex[:12]}",
            filename=filename,
            layout_warnings=layout_warnings or [],
            redacted_text=redacted_text,
            sections=sections,
            bullets=all_bullets,
            extracted_skills=unique_skills,
            education_entries=education_entries,
            certifications=certifications,
        )
