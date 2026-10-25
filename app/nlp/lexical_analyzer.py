import re
from typing import List, Dict, Any, Optional, Tuple
from collections import Counter
from pydantic import BaseModel, Field

try:
    import spacy
    try:
        nlp = spacy.load("en_core_web_sm")
    except Exception:
        nlp = None
except ImportError:
    nlp = None

from app.schemas.resume import BulletItem, ResumeSectionType, ParsedResume


class BulletLexicalAnalysis(BaseModel):
    """
    Diagnostic analysis of an individual bullet point.
    """
    bullet_id: str
    raw_text: str
    word_count: int
    is_length_valid: bool = True
    length_warning: Optional[str] = None  # "TOO_SHORT" or "TOO_LONG"
    
    # Action Verb & Voice
    leading_word: str = ""
    leading_pos: str = ""
    has_leading_action_verb: bool = False
    is_passive_or_weak: bool = False
    weak_phrase_matched: Optional[str] = None

    # Quantification & Specificity
    has_quantification: bool = False
    detected_metrics: List[str] = Field(default_factory=list)
    numerical_entities: List[str] = Field(default_factory=list)


class ResumeLexicalSummary(BaseModel):
    """
    Resume-wide lexical diagnostic summary.
    """
    total_bullets_analyzed: int
    strong_action_verb_ratio: float
    quantified_bullet_ratio: float
    passive_bullet_count: int
    repeated_action_verbs: Dict[str, int] = Field(
        default_factory=dict,
        description="Action verbs repeated more than 3 times"
    )
    bullet_analyses: List[BulletLexicalAnalysis] = Field(default_factory=list)


class LexicalAnalyzer:
    """
    Deterministic Lexical & Syntactic Analyzer using spaCy POS tagging and regex.
    Evaluates action verb strength, passive voice phrasing, verb repetition,
    numerical quantification, and bullet length boundaries.
    """

    WEAK_PASSIVE_PATTERNS = [
        re.compile(r'^\s*(?:responsible for|worked on|helped with|assisted in|assisted with|familiar with|exposure to|tasked with|involved in|participated in)\b', re.IGNORECASE),
        re.compile(r'\b(?:was|were|been|being)\s+(?:tasked|asked|assigned|required)\b', re.IGNORECASE)
    ]

    # Metrics regex for scale, currency, latency, percentages, multipliers, dataset sizes
    METRIC_PATTERNS = [
        re.compile(r'\b\d+(?:\.\d+)?%'),                               # 25%, 3.5%
        re.compile(r'[\$€£]\s*[\d,]+(?:\.\d+)?\s*(?:k|m|b|million|billion)?\b', re.IGNORECASE), # $10M, $85,000, $500k
        re.compile(r'\b\d+\+?\s*(?:users|clients|customers|requests|queries|rps|qps|records|rows|engineers|members|students|nodes|servers|clusters)\b', re.IGNORECASE),
        re.compile(r'\b(?:reduced|increased|decreased|boosted|cut|improved|saved)\b.*?\b\d+', re.IGNORECASE),
        re.compile(r'\b\d+(?:\.\d+)?\s*(?:ms|sec|seconds|minutes|hours|days|x|fold|gb|tb|pb|mb)\b', re.IGNORECASE),
        re.compile(r'\b\d{1,3}(?:,\d{3})+\b')                          # 10,000, 1,000,000
    ]

    NUMERICAL_ENTITY_TYPES = {"CARDINAL", "PERCENT", "MONEY", "QUANTITY"}

    # Curated strong action verb lemmas and inflections commonly recognized in technical resumes
    STRONG_ACTION_VERBS = {
        "spearhead", "architect", "engineer", "orchestrate", "develop",
        "implement", "design", "optimize", "streamline", "automate",
        "accelerate", "deploy", "scale", "formulate", "execute",
        "build", "champion", "deliver", "overhaul", "transform",
        "reduce", "increase", "maximize", "minimize", "negotiate",
        "mentor", "direct", "author", "standardize", "integrate",
        "curate", "generate", "pioneer", "restructure", "establish",
        "construct", "launch", "publish", "modernize", "resolve", "lead"
    }

    @classmethod
    def analyze_bullet(cls, bullet: BulletItem) -> BulletLexicalAnalysis:
        """
        Runs syntactic, POS, and metric checks on an individual BulletItem.
        """
        text = bullet.raw_text.strip()
        words = re.findall(r'\b[A-Za-z0-9+#.-]+\b', text)
        word_count = len(words)

        # 1. Length Boundary Check
        length_warning = None
        is_length_valid = True
        if word_count < 8:
            is_length_valid = False
            length_warning = "TOO_SHORT"
        elif word_count > 35:
            is_length_valid = False
            length_warning = "TOO_LONG"

        # 2. Passive & Weak Phrasing Check
        is_passive = False
        weak_matched = None
        for p in cls.WEAK_PASSIVE_PATTERNS:
            m = p.search(text)
            if m:
                is_passive = True
                weak_matched = m.group(0).strip()
                break

        # 3. Action Verb & POS Tagging using spaCy
        leading_word = words[0] if words else ""
        leading_pos = ""
        has_leading_action_verb = False

        if leading_word:
            token_lower = leading_word.lower()
            # Normalize past-tense suffixes to check against action verb lemmas
            stem_candidates = {token_lower}
            if token_lower.endswith("ed"):
                stem_candidates.add(token_lower[:-2])
                stem_candidates.add(token_lower[:-1])  # e.g. architected -> architect, scaled -> scale
            elif token_lower.endswith("ing"):
                stem_candidates.add(token_lower[:-3])
                stem_candidates.add(token_lower[:-3] + "e")

            is_in_action_verbs = bool(stem_candidates & cls.STRONG_ACTION_VERBS)

            if nlp is not None:
                doc = nlp(text)
                first_token = doc[0] if len(doc) > 0 else None
                if first_token and first_token.is_punct and len(doc) > 1:
                    first_token = doc[1]

                if first_token:
                    leading_pos = first_token.pos_
                    token_lemma = first_token.lemma_.lower()
                    is_verb_pos = first_token.pos_ in ("VERB", "AUX")
                    is_past_or_base = first_token.tag_ in ("VBD", "VBN", "VB", "VBP", "VBZ")

                    if not is_passive:
                        if (is_verb_pos and is_past_or_base) or (token_lemma in cls.STRONG_ACTION_VERBS) or is_in_action_verbs:
                            has_leading_action_verb = True
            else:
                if not is_passive and (is_in_action_verbs or token_lower.endswith("ed")):
                    has_leading_action_verb = True
                    leading_pos = "VERB"

        # 4. Quantification Check (Regex + spaCy numerical entities)
        detected_metrics: List[str] = []
        for p in cls.METRIC_PATTERNS:
            found = p.findall(text)
            if found:
                detected_metrics.extend(found)

        numerical_entities: List[str] = []
        if nlp is not None:
            doc = nlp(text)
            for ent in doc.ents:
                if ent.label_ in cls.NUMERICAL_ENTITY_TYPES:
                    numerical_entities.append(f"{ent.text} ({ent.label_})")

        has_quantification = (len(detected_metrics) > 0) or (len(numerical_entities) > 0)

        return BulletLexicalAnalysis(
            bullet_id=bullet.id,
            raw_text=text,
            word_count=word_count,
            is_length_valid=is_length_valid,
            length_warning=length_warning,
            leading_word=leading_word,
            leading_pos=leading_pos,
            has_leading_action_verb=has_leading_action_verb,
            is_passive_or_weak=is_passive,
            weak_phrase_matched=weak_matched,
            has_quantification=has_quantification,
            detected_metrics=detected_metrics,
            numerical_entities=numerical_entities
        )

    @classmethod
    def analyze_resume(cls, parsed_resume: ParsedResume) -> ResumeLexicalSummary:
        """
        Analyzes all EXPERIENCE and PROJECTS bullets in the parsed resume.
        Tracks action verb repetition (>3x) and computes aggregate lexical ratios.
        """
        target_bullets = [
            b for b in parsed_resume.bullets
            if b.section in (ResumeSectionType.EXPERIENCE, ResumeSectionType.PROJECTS)
        ]

        if not target_bullets:
            return ResumeLexicalSummary(
                total_bullets_analyzed=0,
                strong_action_verb_ratio=0.0,
                quantified_bullet_ratio=0.0,
                passive_bullet_count=0,
                repeated_action_verbs={},
                bullet_analyses=[]
            )

        analyses: List[BulletLexicalAnalysis] = []
        verb_counter: Counter = Counter()

        for b in target_bullets:
            analysis = cls.analyze_bullet(b)
            analyses.append(analysis)

            # Record leading verb lemmas for repetition tracking
            if analysis.has_leading_action_verb and analysis.leading_word:
                verb_lemma = analysis.leading_word.lower()
                if nlp is not None:
                    doc = nlp(analysis.leading_word)
                    if len(doc) > 0:
                        verb_lemma = doc[0].lemma_.lower()
                verb_counter[verb_lemma] += 1

        total = len(analyses)
        strong_verbs_count = sum(1 for a in analyses if a.has_leading_action_verb)
        quantified_count = sum(1 for a in analyses if a.has_quantification)
        passive_count = sum(1 for a in analyses if a.is_passive_or_weak)

        # Flag any action verb used more than 3 times
        repeated_verbs = {verb: count for verb, count in verb_counter.items() if count > 3}

        return ResumeLexicalSummary(
            total_bullets_analyzed=total,
            strong_action_verb_ratio=round(strong_verbs_count / total, 2),
            quantified_bullet_ratio=round(quantified_count / total, 2),
            passive_bullet_count=passive_count,
            repeated_action_verbs=repeated_verbs,
            bullet_analyses=analyses
        )
