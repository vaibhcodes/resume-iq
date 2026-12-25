import difflib
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class BulletWordDiff(BaseModel):
    bullet_id: str
    original_text: str
    revised_text: str
    has_changes: bool
    unified_diff: List[str] = Field(default_factory=list)
    html_diff: Optional[str] = None


class PillarScoreDelta(BaseModel):
    pillar_name: str
    base_score: float
    target_score: float
    delta: float
    base_max: float
    target_max: float


class VersionDiffReport(BaseModel):
    base_version_id: int
    target_version_id: int
    base_version_number: int
    target_version_number: int
    base_overall_score: float
    target_overall_score: float
    overall_score_delta: float
    pillar_deltas: List[PillarScoreDelta] = Field(default_factory=list)
    resolved_critiques_count: int = 0
    remaining_critiques_count: int = 0
    new_critiques_count: int = 0
    remaining_unverified_claims_count: int = 0
    configuration_mismatch: bool = False
    configuration_warning: Optional[str] = None
    resolved_critique_bullets: List[str] = Field(default_factory=list)
    remaining_critique_bullets: List[str] = Field(default_factory=list)
    bullet_diffs: List[BulletWordDiff] = Field(default_factory=list)


class VersionDiffEngine:
    """
    Computes fine-grained differences between two ResumeVersion records:
    1. Overall and 6-pillar score deltas
    2. Critique resolution status
    3. Word-by-word diffs on modified bullets using difflib
    """

    @classmethod
    def compare_versions(
        cls,
        base_version: Any,
        target_version: Any
    ) -> VersionDiffReport:
        base_audit = base_version.audit_report or {}
        target_audit = target_version.audit_report or {}

        base_overall = float(base_version.composite_score)
        target_overall = float(target_version.composite_score)
        overall_delta = round(target_overall - base_overall, 2)

        # Detect scoring configuration mismatch so deltas are never misleading
        base_det_w = base_audit.get("deterministic_weight")
        target_det_w = target_audit.get("deterministic_weight")
        config_mismatch = False
        config_warning: Optional[str] = None
        if base_det_w is not None and target_det_w is not None and round(float(base_det_w), 2) != round(float(target_det_w), 2):
            config_mismatch = True
            config_warning = (
                f"Scoring configuration mismatch: base version used deterministic_weight={base_det_w} "
                f"while target version used deterministic_weight={target_det_w}. Score delta may not be directly comparable."
            )

        # 1. Per-pillar score deltas
        base_pillars = {
            p.get("category_name"): p for p in base_audit.get("pillars", []) or base_audit.get("sub_scores", [])
        }
        target_pillars = {
            p.get("category_name"): p for p in target_audit.get("pillars", []) or target_audit.get("sub_scores", [])
        }

        pillar_deltas: List[PillarScoreDelta] = []
        all_pillar_names = list(base_pillars.keys())
        for name in target_pillars.keys():
            if name not in all_pillar_names:
                all_pillar_names.append(name)

        for name in all_pillar_names:
            bp = base_pillars.get(name, {})
            tp = target_pillars.get(name, {})
            b_earned = float(bp.get("earned_points", 0.0))
            t_earned = float(tp.get("earned_points", 0.0))
            b_max = float(bp.get("max_points", 0.0))
            t_max = float(tp.get("max_points", 0.0))
            delta = round(t_earned - b_earned, 2)

            pillar_deltas.append(PillarScoreDelta(
                pillar_name=name,
                base_score=b_earned,
                target_score=t_earned,
                delta=delta,
                base_max=b_max,
                target_max=t_max
            ))

        # 2. Critiques Resolution vs. Remaining
        base_critiques = base_audit.get("bullet_critiques", [])
        target_critiques = target_audit.get("bullet_critiques", [])

        base_critique_texts = {c.get("original_text", "").strip() for c in base_critiques if c.get("original_text")}
        target_critique_texts = {c.get("original_text", "").strip() for c in target_critiques if c.get("original_text")}

        resolved_bullets = [t for t in base_critique_texts if t not in target_critique_texts]
        remaining_bullets = [t for t in base_critique_texts if t in target_critique_texts]
        new_bullets = [t for t in target_critique_texts if t not in base_critique_texts]
        unverified_remaining = sum(
            1 for c in target_critiques
            if "[VERIFY" in str(c.get("suggested_rewrite_with_placeholders", ""))
        )

        # 3. Line-by-line word diff on bullets
        base_parsed = base_version.parsed_json or {}
        target_parsed = target_version.parsed_json or {}

        base_bullet_map = {
            (b.get("id") or b.get("bullet_id") or f"b_{i}"): (b.get("raw_text") or b.get("text") or "")
            for i, b in enumerate(base_parsed.get("bullets", []))
        }
        target_bullet_map = {
            (b.get("id") or b.get("bullet_id") or f"b_{i}"): (b.get("raw_text") or b.get("text") or "")
            for i, b in enumerate(target_parsed.get("bullets", []))
        }

        bullet_diffs: List[BulletWordDiff] = []
        for bullet_id, base_text in base_bullet_map.items():
            target_text = target_bullet_map.get(bullet_id, base_text)
            has_changes = (base_text.strip() != target_text.strip())

            # Word-level ndiff
            base_words = base_text.split()
            target_words = target_text.split()
            diff_gen = difflib.unified_diff(
                base_words,
                target_words,
                fromfile='base_words',
                tofile='revised_words',
                lineterm=''
            )
            diff_lines = list(diff_gen)

            bullet_diffs.append(BulletWordDiff(
                bullet_id=str(bullet_id),
                original_text=base_text,
                revised_text=target_text,
                has_changes=has_changes,
                unified_diff=diff_lines
            ))

        return VersionDiffReport(
            base_version_id=base_version.id,
            target_version_id=target_version.id,
            base_version_number=base_version.version_number,
            target_version_number=target_version.version_number,
            base_overall_score=base_overall,
            target_overall_score=target_overall,
            overall_score_delta=overall_delta,
            pillar_deltas=pillar_deltas,
            resolved_critiques_count=len(resolved_bullets),
            remaining_critiques_count=len(remaining_bullets),
            new_critiques_count=len(new_bullets),
            remaining_unverified_claims_count=unverified_remaining,
            configuration_mismatch=config_mismatch,
            configuration_warning=config_warning,
            resolved_critique_bullets=resolved_bullets,
            remaining_critique_bullets=remaining_bullets,
            bullet_diffs=bullet_diffs
        )
