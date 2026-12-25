# ResumeIQ — Dataset Card (`v2.0.0`)

## Summary
- **Dataset:** ResumeIQ Synthetic Evaluation Dataset `v2.0.0` (`evaluation/datasets/v2/`)
- **Preserved History:** Original `v1` files (`synthetic_resumes_dev.json`, `30` examples; `synthetic_resumes_held_out.json`, `90` examples) remain untouched.
- **Total Size (v2):** **`150` examples** across **`30` unique `example_family` groups** (`5` evaluation probe variants per family).
- **Random Seed:** `42` (deterministic generator: [build_dataset_v2.py](file:///d:/resume-iq/evaluation/datasets/build_dataset_v2.py)).
- **Validator:** [validate_dataset.py](file:///d:/resume-iq/evaluation/validate_dataset.py) (`valid: true`, zero family leaks, zero exact-input leaks).
- **Label Provenance:** `programmatic_synthetic_authoring_not_human_validated` — **NOT human-validated ground truth.**

## Split Methodology (Family-Level Isolation)

Splitting occurs strictly on `example_family` (never individual rows) so no base scenario or probe variant crosses splits:

| Split | File | Examples | Families | Purpose |
| :--- | :--- | :---: | :---: | :--- |
| **`dev`** | `dev_v2.json` | `45` | `9` | Prompt/code development & smoke testing |
| **`val`** | `val_v2.json` | `45` | `9` | Threshold/parameter validation |
| **`test_fresh`** | `test_fresh_v2.json` | `60` | `12` | Fresh independent held-out evaluation |

## Distributions (Validated)
- **Candidate Profiles (balanced):** `Machine Learning Intern` (`30`), `Backend Developer` (`30`), `Data Analyst` (`30`), `Software Engineer` (`30`), `Data Scientist` (`30`).
- **Difficulty:** `easy` (`50`), `medium` (`55`), `hard` (`45`).
- **Categories (15):** `skill_alias` (`20`), `quantified_achievement` (`15`), `similar_unrelated_tech` (`15`), `strong_bullet` (`10`), `vague_statement` (`10`), `technical_implementation` (`10`), `unsupported_numerical_claim` (`10`), `unsupported_ownership_claim` (`10`), `missing_role_requirement` (`10`), `ambiguous_evidence` (`10`), `multiple_supporting_sections` (`10`), `weak_bullet` (`5`), `unsupported_technology` (`5`), `retrieval_relevance` (`5`), `recommendation_quality` (`5`).

## Limitations
- **Synthetic authoring:** Captures targeted failure modes cleanly, but lacks the noise, formatting quirks, and cultural diversity of real applicant resumes.
- **No human annotations yet:** `evaluation/human_evaluation_template.csv` is blank pending real human raters.
- **Probe variants share base bullets within a split:** Report family-level confidence intervals or cluster-aware statistics when generalizing beyond the 30 underlying families.
