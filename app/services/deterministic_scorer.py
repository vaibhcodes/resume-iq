import re
from typing import Dict, List, Any, Optional
import numpy as np

class DeterministicAuditor:
    """
    Deterministic Resume Scoring & Audit Engine.
    Accounts for at least 65% of the overall audit score.
    Evaluates:
    1. Metric Density & Quantification (25%)
    2. Action Verb & Voice Strength (25%)
    3. Structural & Bullet Formatting (20%)
    4. Keyword & Competency Alignment (30%)
    """

    STRONG_ACTION_VERBS = {
        "spearheaded", "architected", "engineered", "orchestrated", "developed",
        "implemented", "designed", "optimized", "streamlined", "automated",
        "accelerated", "deployed", "scaled", "formulated", "executed",
        "built", "championed", "delivered", "overhauled", "transformed",
        "reduced", "increased", "maximized", "minimized", "negotiated",
        "mentored", "directed", "authored", "standardized", "integrated",
        "curated", "generated", "pioneered", "restructured", "established"
    }

    WEAK_PASSIVE_PATTERNS = [
        re.compile(r'\b(?:responsible for|assisted with|helped in|worked on|tasked with|involved in|participated in)\b', re.IGNORECASE),
        re.compile(r'\b(?:was|were|been|being)\s+(?:tasked|asked|assigned|required)\b', re.IGNORECASE)
    ]

    # Metrics regex: percentage, currency, scale numbers, latency, multipliers, volumes
    METRIC_PATTERNS = [
        re.compile(r'\b\d+(?:\.\d+)?%'),                          # 25%, 3.5%
        re.compile(r'[\$€£]\s*\d+(?:\.\d+)?\s*(?:k|m|b|million|billion)?\b', re.IGNORECASE), # $10M, $500k
        re.compile(r'\b\d+\+?\s*(?:users|clients|customers|requests|queries|rps|qps|records|rows|engineers|members|students)\b', re.IGNORECASE),
        re.compile(r'\b(?:reduced|increased|decreased|boosted|cut|improved|saved)\b.*?\b\d+', re.IGNORECASE),
        re.compile(r'\b\d+(?:\.\d+)?\s*(?:ms|sec|seconds|minutes|hours|days|x|fold)\b', re.IGNORECASE), # 200ms, 10x, 2 hours
        re.compile(r'\b\d{1,3}(?:,\d{3})+\b')                     # 10,000, 1,000,000
    ]

    @classmethod
    def analyze_bullet_metrics(cls, bullet: str) -> Dict[str, Any]:
        """Check if bullet contains quantitative results."""
        has_metric = any(p.search(bullet) for p in cls.METRIC_PATTERNS)
        matches = []
        for p in cls.METRIC_PATTERNS:
            found = p.findall(bullet)
            if found:
                matches.extend(found)
        return {
            "has_metric": has_metric,
            "metric_count": len(matches),
            "matched_metrics": matches
        }

    @classmethod
    def analyze_bullet_verbs(cls, bullet: str) -> Dict[str, Any]:
        """Check action verb strength vs passive/weak phrasing."""
        words = re.findall(r'\b[A-Za-z]+\b', bullet.lower())
        first_word = words[0] if words else ""
        is_strong_start = first_word in cls.STRONG_ACTION_VERBS

        found_weak_phrases = []
        for p in cls.WEAK_PASSIVE_PATTERNS:
            m = p.search(bullet)
            if m:
                found_weak_phrases.append(m.group(0))

        return {
            "first_word": first_word,
            "is_strong_start": is_strong_start,
            "weak_phrases": found_weak_phrases,
            "is_passive": len(found_weak_phrases) > 0
        }

    @classmethod
    def audit_bullets(cls, bullets: List[str]) -> Dict[str, Any]:
        """Audit a collection of resume bullet points."""
        if not bullets:
            return {
                "total_bullets": 0,
                "quantified_ratio": 0.0,
                "strong_verb_ratio": 0.0,
                "passive_bullet_count": 0,
                "bullet_details": []
            }

        details = []
        quantified_count = 0
        strong_verb_count = 0
        passive_count = 0

        for b in bullets:
            metric_res = cls.analyze_bullet_metrics(b)
            verb_res = cls.analyze_bullet_verbs(b)
            
            if metric_res["has_metric"]:
                quantified_count += 1
            if verb_res["is_strong_start"]:
                strong_verb_count += 1
            if verb_res["is_passive"]:
                passive_count += 1

            word_count = len(b.split())
            length_critique = "Optimal"
            if word_count < 8:
                length_critique = "Too short (needs depth and impact context)"
            elif word_count > 35:
                length_critique = "Too wordy (exceeds recommended 1-2 line density)"

            details.append({
                "bullet": b,
                "word_count": word_count,
                "length_status": length_critique,
                "has_metric": metric_res["has_metric"],
                "matched_metrics": metric_res["matched_metrics"],
                "is_strong_verb": verb_res["is_strong_start"],
                "weak_phrases": verb_res["weak_phrases"]
            })

        total = len(bullets)
        return {
            "total_bullets": total,
            "quantified_ratio": round(quantified_count / total, 2),
            "strong_verb_ratio": round(strong_verb_count / total, 2),
            "passive_bullet_count": passive_count,
            "bullet_details": details
        }

    @classmethod
    def calculate_deterministic_score(
        cls, 
        resume_text: str, 
        bullets: List[str], 
        job_description: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Calculates the deterministic score (0 - 100 scale).
        """
        bullet_audit = cls.audit_bullets(bullets)
        
        # 1. Quantification Score (0 - 25)
        # Target: >= 60% of bullets contain quantified metrics for full score
        q_ratio = bullet_audit["quantified_ratio"]
        quant_score = min(25.0, (q_ratio / 0.60) * 25.0)

        # 2. Action Verb & Voice Score (0 - 25)
        # Target: >= 70% strong verbs, penalized by passive phrases
        v_ratio = bullet_audit["strong_verb_ratio"]
        base_verb_score = min(25.0, (v_ratio / 0.70) * 25.0)
        passive_penalty = min(8.0, bullet_audit["passive_bullet_count"] * 2.0)
        verb_score = max(0.0, base_verb_score - passive_penalty)

        # 3. Structure & Format Score (0 - 20)
        format_score = 20.0
        if len(bullets) < 4:
            format_score -= 8.0
        word_count = len(resume_text.split())
        if word_count < 150:
            format_score -= 6.0
        elif word_count > 1000:
            format_score -= 4.0
        format_score = max(5.0, format_score)

        # 4. Job Match Alignment / Core Competency Score (0 - 30)
        # If JD is provided, compute keyword coverage and token overlap
        alignment_score = 25.0  # Default general competency score if no JD
        matched_keywords: List[str] = []
        missing_keywords: List[str] = []

        if job_description and job_description.strip():
            resume_lower = resume_text.lower()
            jd_words = re.findall(r'\b[A-Za-z0-9+#.-]{3,}\b', job_description.lower())
            # Filter common stop words
            stopwords = {"with", "that", "this", "from", "have", "will", "your", "must", "work", "team", "role", "years", "experience", "about", "skills"}
            key_terms = list(dict.fromkeys([w for w in jd_words if w not in stopwords and len(w) > 3]))[:35]
            
            for term in key_terms:
                if term in resume_lower:
                    matched_keywords.append(term)
                else:
                    missing_keywords.append(term)
            
            if key_terms:
                match_ratio = len(matched_keywords) / len(key_terms)
                alignment_score = round(match_ratio * 30.0, 1)

        total_deterministic_score = round(quant_score + verb_score + format_score + alignment_score, 1)

        return {
            "total_deterministic_score": total_deterministic_score,
            "max_deterministic_score": 100.0,
            "breakdown": {
                "quantification": {"score": round(quant_score, 1), "max": 25.0, "ratio": q_ratio},
                "action_verbs": {"score": round(verb_score, 1), "max": 25.0, "ratio": v_ratio, "passive_penalty": passive_penalty},
                "formatting_structure": {"score": round(format_score, 1), "max": 20.0},
                "competency_or_jd_alignment": {
                    "score": round(alignment_score, 1), 
                    "max": 30.0, 
                    "matched_keywords": matched_keywords[:15],
                    "missing_keywords": missing_keywords[:15]
                }
            },
            "bullet_audit": bullet_audit
        }
