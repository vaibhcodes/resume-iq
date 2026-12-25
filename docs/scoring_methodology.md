# ResumeIQ — Canonical Explainable Scoring Methodology

> **Important Disclaimer:** ResumeIQ scores are **transparent heuristic indicators** designed to help candidates spot concrete resume-writing improvements. They do **not** replicate proprietary employer ATS software and do **not** predict interview callbacks or hiring outcomes.

## 1. Canonical Engine & Resolution of Earlier Inconsistencies

ResumeIQ establishes **`ScoringCalculator.calculate_6_pillars()`** ([calculator.py](file:///d:/resume-iq/app/scoring/calculator.py)) as the **single canonical scoring framework**.

- Previously, `README.md` and `verify_e2e_flow.py` stated `70%` deterministic while `main.py` mixed `RubricCalculator` (`deterministic_score`) with `ScoringCalculator` (`composite_score`).
- Now, `composite_score`, `deterministic_score`, `llm_rubric_score`, `deterministic_weight`, and `llm_weight` are **all mathematically derived from `ScoringCalculator`**.
- `RubricCalculator` ([rubric_calculator.py](file:///d:/resume-iq/app/scoring/rubric_calculator.py)) is retained strictly as a secondary diagnostic stored under `breakdown["secondary_5cat_diagnostic"]`.

## 2. Canonical Weight Table (Total = 100.0 pts)

| Pillar | Source Type | `GENERAL` Weight | `JD_MATCH` / `TARGET_ROLE` Weight | Missing Info Behavior |
| :--- | :--- | :---: | :---: | :--- |
| **1. Parseability & ATS Hygiene** | Deterministic | `15.0` | `15.0` | Deducts for missing contact fields, layout warnings, missing sections (accepts `PROJECTS` fairly for students/new grads!), missing dates. |
| **2. Project & Experience Depth (XYZ)** | LLM / Offline XYZ Booleans | `25.0` | `20.0` | If `xyz_checklists` is empty, awards `40%` baseline with explicit deduction note and sets `llm_available=False`. |
| **3. Content Quality & Impact** | Deterministic | `25.0` | `15.0` | `0.0` pts if no bullets extracted; penalizes weak action verbs, low metric density, passive phrasing, verb repetition (`>3x`), and clichés. |
| **4. Skill & Role Alignment** | Deterministic | `15.0` | `30.0` | Missing JD does **not** penalize `GENERAL` mode (evaluates proven vs unproven claimed skills instead). |
| **5. Grammar & Readability** | Deterministic | `10.0` | `10.0` | Penalizes bullets `<8` words, `>35` words, and repeated informal punctuation. |
| **6. Professional Presentation** | Deterministic | `10.0` | `10.0` | Uses **deduplicated** bullet count so duplicate bullets cannot inflate density; checks word count and section diversity. |
| **Total** | — | **`100.0`** | **`100.0`** | — |
| **Deterministic / LLM Split** | — | **`75% / 25%`** | **`80% / 20%`** | Offline fallback evaluates Pillar 2 deterministically (`100%` local). |

## 3. Exact Aggregation Equations

Let $D = \{1, 3, 4, 5, 6\}$ be the deterministic pillars and $P_2$ be the XYZ accomplishment pillar:

$$W_{\text{det}} = \frac{\sum_{i \in D} \max_i}{100}, \quad W_{\text{llm}} = \frac{\max_2}{100} = 1 - W_{\text{det}}$$

$$S_{\text{det}} = 100 \times \frac{\sum_{i \in D} \text{earned}_i}{\sum_{i \in D} \max_i}, \quad S_{\text{llm}} = 100 \times \frac{\text{earned}_2}{\max_2}$$

$$S_{\text{overall}} = \sum_{i=1}^{6} \text{earned}_i = W_{\text{det}} \cdot S_{\text{det}} + W_{\text{llm}} \cdot S_{\text{llm}}$$

Inside Pillar 2, each bullet's XYZ boolean checklist contributes:
$$\text{depth\_multiplier} = 0.30 \cdot \bar{X} + 0.35 \cdot \bar{Z} + 0.35 \cdot \bar{Y}$$

## 4. Worked Example (`GENERAL` Mode)

Suppose a candidate earns:
- P1: `13.5 / 15.0` (missing LinkedIn `-1.0`, missing location `-0.5`)
- P2: `21.25 / 25.0` ($\bar{X}=1.0$, $\bar{Z}=1.0$, $\bar{Y}=0.5$ → `0.85 × 25.0 = 21.3`)
- P3: `23.0 / 25.0` (1 passive bullet `-1.5`, slight metric gap `-0.5`)
- P4: `12.0 / 15.0` (unproven skills listed only in Skills)
- P5: `10.0 / 10.0` (clean bullet lengths & punctuation)
- P6: `10.0 / 10.0` (balanced word count, 6 unique bullets, 4 sections)

Then:
- Deterministic earned: `13.5 + 23.0 + 12.0 + 10.0 + 10.0 = 68.5 / 75.0` → $S_{\text{det}} = 91.3$
- XYZ earned: `21.3 / 25.0` → $S_{\text{llm}} = 85.2$
- Overall: $68.5 + 21.3 = \mathbf{89.8 / 100.0}$ (`0.75 × 91.3 + 0.25 × 85.2 = 89.775 ≈ 89.8`).

## 5. Known Limitations
- Weights and thresholds (`≥60%` quantified bullets, `≥75%` strong action verbs, `≤3x` verb repetition) are heuristic expert rules, **not** calibrated against human recruiter ratings.
- Keyword stuffing is mitigated by cross-section skill verification, verb-repetition penalties, and bullet deduplication, but semantic padding by a sophisticated writer is not fully eliminated.
