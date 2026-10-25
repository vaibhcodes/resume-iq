import re
from typing import List, Dict, Any, Optional
import numpy as np

try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SentenceTransformer = None
    SENTENCE_TRANSFORMERS_AVAILABLE = False


class SemanticJobMatcher:
    """
    Computes semantic embedding cosine similarity and keyword coverage
    between a candidate's resume and a target Job Description (JD).
    """

    _model = None

    @classmethod
    def get_model(cls):
        """Lazy load sentence-transformers model."""
        if cls._model is None and SENTENCE_TRANSFORMERS_AVAILABLE and SentenceTransformer is not None:
            try:
                cls._model = SentenceTransformer("all-MiniLM-L6-v2")
            except Exception:
                cls._model = None
        return cls._model

    @classmethod
    def compute_cosine_similarity(cls, text_a: str, text_b: str) -> float:
        """Calculate cosine similarity using sentence-transformers embeddings."""
        model = cls.get_model()
        if model is not None and text_a.strip() and text_b.strip():
            try:
                embeddings = model.encode([text_a, text_b])
                vec_a, vec_b = embeddings[0], embeddings[1]
                norm_a = np.linalg.norm(vec_a)
                norm_b = np.linalg.norm(vec_b)
                if norm_a > 0 and norm_b > 0:
                    similarity = float(np.dot(vec_a, vec_b) / (norm_a * norm_b))
                    return round(max(0.0, min(1.0, similarity)), 3)
            except Exception:
                pass

        # Jaccard / Token-overlap deterministic fallback
        words_a = set(re.findall(r'\b[a-z0-9+#.-]{3,}\b', text_a.lower()))
        words_b = set(re.findall(r'\b[a-z0-9+#.-]{3,}\b', text_b.lower()))
        if not words_a or not words_b:
            return 0.0
        intersection = words_a & words_b
        union = words_a | words_b
        return round(len(intersection) / len(union), 3)

    @classmethod
    def analyze_jd_match(
        cls, 
        resume_text: str, 
        extracted_skills: List[str],
        job_description: str
    ) -> Dict[str, Any]:
        """
        Analyzes alignment between resume and target job description:
        - Semantic embedding cosine similarity
        - Matched keywords & missing critical requirements
        - Recommended additions
        """
        if not job_description or not job_description.strip():
            return {
                "has_jd": False,
                "semantic_similarity": 1.0,
                "matched_keywords": [],
                "missing_keywords": [],
                "alignment_score": 100.0,
            }

        # 1. Semantic Embedding Similarity
        similarity = cls.compute_cosine_similarity(resume_text, job_description)

        # 2. Extract Key Terms from JD
        stopwords = {
            "with", "that", "this", "from", "have", "will", "your", "must", "work",
            "team", "role", "years", "experience", "about", "skills", "their", "candidate",
            "looking", "ability", "working", "strong", "preferred", "including", "responsibilities"
        }
        jd_words = re.findall(r'\b[A-Za-z0-9+#.-]{3,}\b', job_description.lower())
        key_jd_terms = list(dict.fromkeys([w for w in jd_words if w not in stopwords and len(w) > 2]))[:40]

        resume_lower = resume_text.lower()
        matched = []
        missing = []

        for term in key_jd_terms:
            if term in resume_lower or any(term in s.lower() for s in extracted_skills):
                matched.append(term)
            else:
                missing.append(term)

        total_terms = len(key_jd_terms)
        match_ratio = len(matched) / total_terms if total_terms > 0 else 1.0
        
        # Hybrid Alignment: 60% keyword match + 40% semantic embedding similarity
        alignment_score = round(((match_ratio * 0.6) + (similarity * 0.4)) * 100.0, 1)

        return {
            "has_jd": True,
            "semantic_similarity": similarity,
            "alignment_score": alignment_score,
            "matched_keywords": matched[:20],
            "missing_keywords": missing[:20],
            "match_ratio": round(match_ratio, 2),
        }
