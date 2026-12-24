import re
from typing import List, Set, Tuple, Dict, Any, Optional

from app.schemas.audit import BulletCritique, SeverityLevel
from app.nlp.skill_verifier import SkillVerifier


class AntiHallucinationGuard:
    """
    Deterministic Python post-processor that intercepts and sanitizes LLM-generated rewrites.
    Compares suggested_rewrite_with_placeholders against original_text:
    - Extracts all unbracketed numbers/percentages and technical proper nouns.
    - If any metric or unseen tool appears outside of [...] brackets, wraps it in [VERIFY: ...]
      and sets has_unverified_placeholders = True.
    """

    NUMBER_PATTERN = re.compile(
        r'\b\d+(?:\.\d+)?%|'
        r'[\$€£]\s*[\d,]+(?:\.\d+)?(?:[kKmMbB])?|'
        r'\b\d+(?:\.\d+)?[xX]\b|'
        r'\b\d+(?:\.\d+)?\s*(?:ms|sec|seconds|mins|minutes|hrs|hours|days|weeks|months|gb|tb|mb|pb|rps|qps)\b|'
        r'\b\d{1,3}(?:,\d{3})+\b|'
        r'\b\d+(?:\.\d+)?\b',
        re.IGNORECASE
    )

    BRACKET_CONTENT_PATTERN = re.compile(r'\[.*?\]')

    # Qualitative achievement/superlative phrases that must not be fabricated
    UNSUPPORTED_ACHIEVEMENT_PHRASES: List[str] = [
        "zero downtime",
        "award-winning",
        "industry-leading",
        "best-in-class",
        "first-ever",
        "patent-pending",
        "doubled",
        "tripled",
        "quadrupled",
        "tenfold",
    ]

    # Recognized technical proper nouns to protect against hallucinated frameworks
    KNOWN_TECH_LEXICON: Set[str] = set()

    @classmethod
    def get_tech_lexicon(cls) -> Set[str]:
        if not cls.KNOWN_TECH_LEXICON:
            for k, aliases in SkillVerifier.SKILL_ALIASES.items():
                cls.KNOWN_TECH_LEXICON.add(k)
                cls.KNOWN_TECH_LEXICON.update(aliases)
            # Common technical proper nouns
            cls.KNOWN_TECH_LEXICON.update({
                "kafka", "redis", "postgres", "postgresql", "kubernetes", "k8s",
                "docker", "aws", "gcp", "azure", "graphql", "grpc", "terraform",
                "pytorch", "tensorflow", "fastapi", "django", "flask", "react",
                "angular", "vue", "next.js", "nodejs", "node", "typescript",
                "python", "golang", "java", "scala", "c++", "c#", "rust",
                "snowflake", "bigquery", "spark", "hadoop", "airflow", "tableau",
                "mongodb", "cassandra", "rabbitmq", "elasticsearch", "git"
            })
        return cls.KNOWN_TECH_LEXICON

    @classmethod
    def extract_numbers_from_text(cls, text: str) -> List[str]:
        """Finds all numerical values, percentages, and currencies in text."""
        return cls.NUMBER_PATTERN.findall(text)

    @classmethod
    def extract_unbracketed_text(cls, text: str) -> str:
        """Strips all valid bracketed content '[...]' leaving only unbracketed assertions."""
        return cls.BRACKET_CONTENT_PATTERN.sub(' ', text)

    @classmethod
    def _replace_outside_brackets(cls, text: str, pattern: re.Pattern, replacer) -> str:
        """Applies regex replacement strictly to segments outside [...] brackets."""
        parts = re.split(r'(\[[^\]]*\])', text)
        for i in range(0, len(parts), 2):
            parts[i] = pattern.sub(replacer, parts[i])
        return "".join(parts)

    @classmethod
    def _build_number_boundary_pattern(cls, num: str) -> re.Pattern:
        """Builds a boundary-safe regex matching currency, percentages, multipliers, and numbers."""
        left = r'(?<![A-Za-z0-9])' if num and num[0].isalnum() else r'(?<!\d)'
        right = r'(?![A-Za-z0-9%])'
        return re.compile(rf'{left}{re.escape(num)}{right}')

    @classmethod
    def sanitize_critique(cls, critique: BulletCritique) -> BulletCritique:
        """
        Validates and sanitizes a BulletCritique object against hallucinated facts:
        - Unsupported unbracketed numbers, percentages, currencies, multipliers, and durations
        - Unsupported unbracketed technical tools/frameworks
        - Unsupported qualitative achievement/superlative claims
        """
        orig_text = critique.original_text
        orig_lower = orig_text.lower()
        rewrite = critique.suggested_rewrite_with_placeholders.strip()

        orig_numbers = {n.strip().lower() for n in cls.extract_numbers_from_text(orig_text)}
        orig_words_lower = set(re.findall(r'\b[A-Za-z0-9+#.-]+\b', orig_lower))

        # 1. Inspect unbracketed assertions
        unbracketed = cls.extract_unbracketed_text(rewrite)
        unbracketed_numbers = cls.extract_numbers_from_text(unbracketed)

        sanitized_rewrite = rewrite
        new_fact_detected = False

        # 2. Check for Sneaked Unbracketed Numbers / Metrics
        # Sort by length descending and deduplicate so multi-token matches (e.g. $40,000, 45%) wrap cleanly
        seen_nums: Set[str] = set()
        for num in sorted(unbracketed_numbers, key=len, reverse=True):
            num_key = num.strip().lower()
            if num_key in seen_nums:
                continue
            seen_nums.add(num_key)
            if num_key not in orig_numbers:
                pattern = cls._build_number_boundary_pattern(num)
                updated = cls._replace_outside_brackets(
                    sanitized_rewrite,
                    pattern,
                    lambda m: f"[VERIFY: {m.group(0)}]"
                )
                if updated != sanitized_rewrite:
                    sanitized_rewrite = updated
                    new_fact_detected = True

        # 3. Check for Sneaked Unbracketed Technical Tools / Frameworks
        lexicon = cls.get_tech_lexicon()
        unbracketed_after_nums = cls.extract_unbracketed_text(sanitized_rewrite)
        unbracketed_words = set(re.findall(r'(?:^|\s)([A-Za-z0-9+#.-]+)(?=$|\s|[.,;:!?)])', unbracketed_after_nums.lower()))
        unbracketed_words.update(re.findall(r'\b[A-Za-z0-9+#.-]+\b', unbracketed_after_nums.lower()))
        for word in sorted(unbracketed_words, key=len, reverse=True):
            if word in lexicon and word not in orig_words_lower:
                aliases = SkillVerifier.get_aliases_for_term(word)
                if not any(a in orig_words_lower for a in aliases):
                    if "++" in word or "#" in word:
                        pattern = re.compile(rf'(?<!\[)(?<!\S){re.escape(word)}(?!\S)', re.IGNORECASE)
                    else:
                        pattern = re.compile(rf'(?<!\[)\b{re.escape(word)}\b(?!\])', re.IGNORECASE)
                    updated = cls._replace_outside_brackets(
                        sanitized_rewrite,
                        pattern,
                        lambda m: f"[VERIFY tool: {m.group(0)}]"
                    )
                    if updated != sanitized_rewrite:
                        sanitized_rewrite = updated
                        new_fact_detected = True

        # 4. Check for Unsupported Qualitative Achievement Claims
        for phrase in cls.UNSUPPORTED_ACHIEVEMENT_PHRASES:
            if phrase not in orig_lower:
                phrase_pattern = re.compile(rf'\b{re.escape(phrase)}\b', re.IGNORECASE)
                updated = cls._replace_outside_brackets(
                    sanitized_rewrite,
                    phrase_pattern,
                    lambda m: f"[VERIFY claim: {m.group(0)}]"
                )
                if updated != sanitized_rewrite:
                    sanitized_rewrite = updated
                    new_fact_detected = True

        # 5. Enforce Bracket Presence for Placeholders
        if "[" not in sanitized_rewrite or "]" not in sanitized_rewrite:
            sanitized_rewrite = f"{sanitized_rewrite} [quantified impact by X%]"
            new_fact_detected = True

        # 6. Clarifying Question Guarantee
        if not critique.clarifying_question.strip():
            critique.clarifying_question = "What was the exact numerical result, volume, or tool used in this project?"

        critique.suggested_rewrite_with_placeholders = sanitized_rewrite
        if new_fact_detected:
            critique.has_unverified_placeholders = True

        return critique
