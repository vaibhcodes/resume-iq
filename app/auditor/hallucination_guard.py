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
        r'\b\d+(?:\.\d+)?%|[\$€£]\s*[\d,]+(?:\.\d+)?|\b\d{1,3}(?:,\d{3})+\b|\b\d+\b'
    )

    BRACKET_CONTENT_PATTERN = re.compile(r'\[.*?\]')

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
    def sanitize_critique(cls, critique: BulletCritique) -> BulletCritique:
        """
        Validates and sanitizes a BulletCritique object against hallucinated facts.
        """
        orig_text = critique.original_text
        rewrite = critique.suggested_rewrite_with_placeholders.strip()

        orig_numbers = set(cls.extract_numbers_from_text(orig_text))
        orig_words_lower = set(re.findall(r'\b[A-Za-z0-9+#.-]+\b', orig_text.lower()))

        # 1. Inspect unbracketed assertions
        unbracketed = cls.extract_unbracketed_text(rewrite)
        unbracketed_numbers = cls.extract_numbers_from_text(unbracketed)

        sanitized_rewrite = rewrite
        new_fact_detected = False

        # 2. Check for Sneaked Unbracketed Numbers / Metrics
        # Sort by length descending so multi-token matches (e.g. 45%) are replaced before subsets (45)
        for num in sorted(unbracketed_numbers, key=len, reverse=True):
            # If number was not present in original text, wrap it in [VERIFY: ...]
            if num not in orig_numbers:
                # Replace only when outside brackets
                pattern = re.compile(rf'(?<!\[)(?:^|\b|\s){re.escape(num)}(?:$|\b|\s|[.,;])(?!\])')
                sanitized_rewrite = pattern.sub(lambda m: m.group(0).replace(num, f"[VERIFY: {num}]"), sanitized_rewrite)
                new_fact_detected = True

        # 3. Check for Sneaked Unbracketed Technical Tools / Frameworks
        lexicon = cls.get_tech_lexicon()
        unbracketed_words = set(re.findall(r'\b[A-Za-z0-9+#.-]+\b', unbracketed.lower()))
        for word in unbracketed_words:
            if word in lexicon and word not in orig_words_lower:
                # Check if this tool has an alias in the original text (e.g. JS -> JavaScript)
                aliases = SkillVerifier.get_aliases_for_term(word)
                if not any(a in orig_words_lower for a in aliases):
                    # Unbracketed new technical proper noun found!
                    pattern = re.compile(rf'(?<!\[)\b{re.escape(word)}\b(?!\])', re.IGNORECASE)
                    sanitized_rewrite = pattern.sub(lambda m: f"[VERIFY tool: {m.group(0)}]", sanitized_rewrite)
                    new_fact_detected = True

        # 4. Enforce Bracket Presence for Placeholders
        if "[" not in sanitized_rewrite or "]" not in sanitized_rewrite:
            sanitized_rewrite = f"{sanitized_rewrite} [quantified impact by X%]"
            new_fact_detected = True

        # 5. Clarifying Question Guarantee
        if not critique.clarifying_question.strip():
            critique.clarifying_question = "What was the exact numerical result, volume, or tool used in this project?"

        critique.suggested_rewrite_with_placeholders = sanitized_rewrite
        if new_fact_detected:
            critique.has_unverified_placeholders = True

        return critique
