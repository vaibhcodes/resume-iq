"""Phase 14 tests for fictional demo fixtures and version comparison."""
import json
from pathlib import Path
from types import SimpleNamespace

from app.scoring.version_diff import VersionDiffEngine


def _mock_version(vid: int, vnum: int, score: float, det_w: float, critiques: list, bullets: list):
    return SimpleNamespace(
        id=vid,
        version_number=vnum,
        composite_score=score,
        audit_report={
            "deterministic_weight": det_w,
            "pillars": [
                {"category_name": "Pillar 2: Project & Experience Depth", "earned_points": score * 0.2, "max_points": 20.0}
            ],
            "bullet_critiques": critiques,
        },
        parsed_json={"bullets": bullets},
    )


def test_demo_fixtures_exist_and_are_labeled_fictional():
    ex_dir = Path(__file__).resolve().parent.parent / "examples"
    sample = (ex_dir / "sample_ml_resume.txt").read_text(encoding="utf-8")
    improved = (ex_dir / "improved_ml_resume.txt").read_text(encoding="utf-8")
    jd = (ex_dir / "sample_job_description.txt").read_text(encoding="utf-8")
    ev = json.loads((ex_dir / "sample_evidence.json").read_text(encoding="utf-8"))

    assert "FICTIONAL" in sample
    assert "FICTIONAL" in improved
    assert "FICTIONAL" in jd
    assert "FICTIONAL" in ev["disclaimer"]
    assert len(ev["documents"]) >= 2


def test_version_diff_tracks_resolved_critiques_and_unverified_claims():
    v1 = _mock_version(
        1, 1, 64.0, 0.80,
        critiques=[
            {"original_text": "Worked on ML project.", "suggested_rewrite_with_placeholders": "Built ML [X%]."},
            {"original_text": "Helped students.", "suggested_rewrite_with_placeholders": "Mentored [VERIFY: 50] students [check]."},
        ],
        bullets=[{"id": "b1", "raw_text": "Worked on ML project."}],
    )
    v2 = _mock_version(
        2, 2, 79.5, 0.80,
        critiques=[
            {"original_text": "Helped students.", "suggested_rewrite_with_placeholders": "Mentored [VERIFY: 50] students [check]."},
        ],
        bullets=[{"id": "b1", "raw_text": "Fine-tuned ResNet-18 achieving 0.91 AUC on 3,200 images."}],
    )
    diff = VersionDiffEngine.compare_versions(v1, v2)
    assert diff.overall_score_delta == 15.5
    assert diff.configuration_mismatch is False
    assert diff.resolved_critiques_count == 1
    assert diff.remaining_critiques_count == 1
    assert diff.remaining_unverified_claims_count == 1
    assert diff.bullet_diffs[0].has_changes is True


def test_version_diff_flags_scoring_configuration_mismatch():
    v1 = _mock_version(1, 1, 70.0, 0.75, [], [])
    v2 = _mock_version(2, 2, 74.0, 0.80, [], [])
    diff = VersionDiffEngine.compare_versions(v1, v2)
    assert diff.configuration_mismatch is True
    assert diff.configuration_warning is not None
    assert "0.75" in diff.configuration_warning and "0.8" in diff.configuration_warning
