"""
Reproducible validator for ResumeIQ evaluation dataset v2.0.0.
Verifies schema completeness, unique IDs, zero exact duplicates across splits,
zero example_family leakage across splits, and reports exact distributions.
"""
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Set

ROOT = Path(__file__).resolve().parent.parent
V2_DIR = ROOT / "evaluation" / "datasets" / "v2"

REQUIRED_KEYS = {
    "example_id",
    "dataset_version",
    "profile",
    "category",
    "example_family",
    "difficulty",
    "split",
    "original_input",
    "job_requirement",
    "supporting_evidence",
    "relevant_evidence_ids",
    "expected_classifications",
    "expected_unsupported_claims",
    "label_provenance",
}


def validate_v2_dataset() -> Dict[str, object]:
    splits = ("dev", "val", "test_fresh")
    records_by_split: Dict[str, List[dict]] = {}
    all_ids: Set[str] = set()
    dup_ids: List[str] = []
    missing_fields: List[str] = []
    families_by_split: Dict[str, Set[str]] = {}
    inputs_by_split: Dict[str, Set[str]] = {}

    for sp in splits:
        path = V2_DIR / f"{sp}_v2.json"
        if not path.exists():
            raise FileNotFoundError(f"Missing split file: {path}")
        recs = json.loads(path.read_text(encoding="utf-8"))
        records_by_split[sp] = recs
        families_by_split[sp] = set()
        inputs_by_split[sp] = set()

        for r in recs:
            missing = REQUIRED_KEYS - set(r.keys())
            if missing:
                missing_fields.append(f"{r.get('example_id', 'UNKNOWN')}:{sorted(missing)}")
            eid = r["example_id"]
            if eid in all_ids:
                dup_ids.append(eid)
            all_ids.add(eid)
            families_by_split[sp].add(r["example_family"])
            inputs_by_split[sp].add(r["original_input"].strip().lower())

    # Check family & exact-input leakage across every split pair
    family_leaks: List[str] = []
    input_leaks: List[str] = []
    for i, s1 in enumerate(splits):
        for s2 in splits[i + 1:]:
            fam_ov = families_by_split[s1] & families_by_split[s2]
            if fam_ov:
                family_leaks.append(f"{s1}<->{s2}: {sorted(fam_ov)}")
            inp_ov = inputs_by_split[s1] & inputs_by_split[s2]
            if inp_ov:
                input_leaks.append(f"{s1}<->{s2}: {len(inp_ov)} overlapping inputs")

    all_recs = [r for recs in records_by_split.values() for r in recs]
    profile_dist = dict(Counter(r["profile"] for r in all_recs))
    category_dist = dict(Counter(r["category"] for r in all_recs))
    diff_dist = dict(Counter(r["difficulty"] for r in all_recs))
    prov_dist = dict(Counter(r["label_provenance"] for r in all_recs))

    ok = not (missing_fields or dup_ids or family_leaks or input_leaks)
    return {
        "valid": ok,
        "total_examples": len(all_recs),
        "split_sizes": {sp: len(records_by_split[sp]) for sp in splits},
        "unique_families": len({r["example_family"] for r in all_recs}),
        "missing_fields": missing_fields,
        "duplicate_ids": dup_ids,
        "family_leaks_across_splits": family_leaks,
        "exact_input_leaks_across_splits": input_leaks,
        "profile_distribution": profile_dist,
        "category_distribution": category_dist,
        "difficulty_distribution": diff_dist,
        "label_provenance_distribution": prov_dist,
    }


if __name__ == "__main__":
    report = validate_v2_dataset()
    print(json.dumps(report, indent=2))
    sys.exit(0 if report["valid"] else 1)
