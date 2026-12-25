"""
Unicode/whitespace normalization, deduplication, boundary-safe technical skill
alias extraction, and numerical entity extraction for resume ingestion.
"""
import re
import unicodedata
from enum import Enum
from typing import Dict, List, Set, Tuple


class ExtractionStatus(str, Enum):
    OK = "OK"
    EMPTY = "EMPTY"
    CORRUPTED = "CORRUPTED"
    PASSWORD_PROTECTED = "PASSWORD_PROTECTED"
    UNSUPPORTED_FORMAT = "UNSUPPORTED_FORMAT"
    IMAGE_ONLY_SCANNED = "IMAGE_ONLY_SCANNED"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"


# Canonical skill -> accepted variations (all lowercase)
CANONICAL_SKILL_ALIASES: Dict[str, Set[str]] = {
    "python": {"python", "py"},
    "javascript": {"javascript", "js", "ecmascript"},
    "typescript": {"typescript", "ts"},
    "node.js": {"node.js", "nodejs", "node js"},
    "react": {"react", "reactjs", "react.js"},
    "next.js": {"next.js", "nextjs"},
    "vue": {"vue", "vuejs", "vue.js"},
    "angular": {"angular", "angularjs"},
    "postgresql": {"postgresql", "postgres", "psql"},
    "mysql": {"mysql"},
    "mongodb": {"mongodb", "mongo"},
    "redis": {"redis"},
    "kafka": {"kafka", "apache kafka"},
    "docker": {"docker", "dockerfile", "containerization"},
    "kubernetes": {"kubernetes", "k8s"},
    "aws": {"aws", "amazon web services"},
    "gcp": {"gcp", "google cloud", "google cloud platform"},
    "azure": {"azure", "microsoft azure"},
    "terraform": {"terraform"},
    "fastapi": {"fastapi"},
    "django": {"django"},
    "flask": {"flask"},
    "graphql": {"graphql", "gql"},
    "machine learning": {"machine learning", "ml"},
    "natural language processing": {"natural language processing", "nlp"},
    "deep learning": {"deep learning", "dl"},
    "pytorch": {"pytorch", "torch"},
    "tensorflow": {"tensorflow", "tf"},
    "scikit-learn": {"scikit-learn", "sklearn"},
    "c++": {"c++", "cpp"},
    "c#": {"c#", "csharp"},
    ".net": {".net", "dotnet", "asp.net"},
    "go": {"golang", "go"},
    "java": {"java"},
    "rust": {"rust"},
    "sql": {"sql"},
    "ci/cd": {"ci/cd", "cicd"},
}

NUMERICAL_INFO_PATTERN = re.compile(
    r'\b\d+(?:\.\d+)?%|'
    r'[\$€£]\s*[\d,]+(?:\.\d+)?(?:[kKmMbB])?|'
    r'\b\d+(?:\.\d+)?[xX]\b|'
    r'\b\d+(?:\.\d+)?\s*(?:ms|sec|seconds|mins|minutes|hrs|hours|days|weeks|months|gb|tb|mb|pb|rps|qps|users|records|endpoints)\b|'
    r'\b\d{1,3}(?:,\d{3})+\b',
    re.IGNORECASE,
)

_ZERO_WIDTH_RE = re.compile(r'[\u200b\u200c\u200d\ufeff]')
_BULLET_GLYPHS = ("\u2022", "\u2023", "\u25e6", "\u2043", "\u2219", "\u25cf", "\u25aa", "\u25b8")
_DASH_TRANS = str.maketrans({
    "\u2013": "-",
    "\u2014": "-",
    "\u2212": "-",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u00a0": " ",
})


def normalize_text(text: str, collapse_lines: bool = False) -> str:
    """Applies NFKC Unicode normalization, smart punctuation cleanup, and whitespace normalization."""
    if not text:
        return ""
    norm = unicodedata.normalize("NFKC", text)
    norm = _ZERO_WIDTH_RE.sub("", norm)
    norm = norm.translate(_DASH_TRANS)
    for g in _BULLET_GLYPHS:
        norm = norm.replace(g, "-")
    norm = norm.replace("\r\n", "\n").replace("\r", "\n")

    if collapse_lines:
        return re.sub(r'\s+', ' ', norm).strip()

    cleaned_lines: List[str] = []
    for line in norm.split("\n"):
        collapsed = re.sub(r'[ \t]+', ' ', line).strip()
        if collapsed:
            cleaned_lines.append(collapsed)
    return "\n".join(cleaned_lines)


def deduplicate_lines(text: str) -> Tuple[str, int]:
    """Removes duplicate lines while preserving first-occurrence order."""
    seen: Set[str] = set()
    kept: List[str] = []
    removed = 0
    for line in text.splitlines():
        key = re.sub(r'\s+', ' ', line.strip().lower())
        if not key:
            continue
        if key in seen:
            removed += 1
            continue
        seen.add(key)
        kept.append(line.strip())
    return "\n".join(kept), removed


def _compile_alias_pattern(alias: str) -> re.Pattern:
    """
    Boundary-safe regex preventing substring false positives:
    - 'js' will NOT match 'projects'
    - 'go' will NOT match 'good'
    - 'c++', 'c#', '.net', 'node.js' match cleanly next to whitespace/punctuation
    """
    escaped = re.escape(alias)
    return re.compile(rf'(?<![A-Za-z0-9_]){escaped}(?![A-Za-z0-9_])', re.IGNORECASE)


_COMPILED_SKILL_PATTERNS: Dict[str, List[re.Pattern]] = {
    canonical: [_compile_alias_pattern(alias) for alias in sorted(aliases, key=len, reverse=True)]
    for canonical, aliases in CANONICAL_SKILL_ALIASES.items()
}


def extract_canonical_skills(text: str) -> List[str]:
    """Extracts normalized canonical technical skills without substring collisions."""
    if not text:
        return []
    found: List[str] = []
    for canonical, patterns in _COMPILED_SKILL_PATTERNS.items():
        if any(p.search(text) for p in patterns):
            found.append(canonical)
    return found


def extract_numerical_info(text: str) -> List[str]:
    """Extracts percentages, currencies, multipliers, durations, scale counts, and large integers."""
    if not text:
        return []
    return NUMERICAL_INFO_PATTERN.findall(text)
