# ResumeIQ — Research Visualization Index

All charts are generated strictly from saved experiment JSON artifacts by running:
```powershell
python evaluation/generate_charts.py
```
Outputs are saved as **200 DPI PNG + vector SVG** in `results/charts/` using a color-blind-friendly navy/blue/teal/amber palette on a clean white background. **No charts are generated for unexecuted live Gemini runs.**

| Chart Asset (`PNG` / `SVG`) | Source Artifact | What It Measures | Interpretation & Limitation | README Pick? |
| :--- | :--- | :--- | :--- | :---: |
| `01_retrieval_strategy_comparison` | `results/graph_phase06_comparison.json` | `P@3`, `R@3`, `MRR` across all 6 retrieval strategies (zero-leakage auto-graph, `n=9` queries) | `hybrid_plus_graph` maximizes `P@3`; `graph_only` underperforms `bm25`/`hybrid`. Small query set. | **Yes (#2)** |
| `02_classification_prf_phase11` | `results/experiments/phase11_v2/experiment_summary.json` | Precision, Recall, F1, Macro-F1 for Config A (`test_fresh_v2`, `n=60`) | `has_y` Macro-F1 is `0.8991`; `has_x` Macro-F1 is `0.50` due to single-class split imbalance. | No |
| `03_guardrail_effectiveness` | `results/evaluation_summary.json` | Unsupported number/skill/claim rates & factual consistency with 95% Wilson CIs (`held_out v1`, `n=90`) | Controlled ablation drops unbracketed unsupported assertions from `50–80% → 0%`. Does not test live Gemini phrasing. | **Yes (#1)** |
| `04_confusion_matrices_phase11` | `results/experiments/phase11_v2/experiment_summary.json` | 2×2 confusion matrices for `has_y` and `has_z` (`test_fresh_v2`, `n=60`) | Highlights `15` FP rows on `has_z` and `5` FN rows on `has_y`. | No |
| `05_retrieval_recall_at_k` | `results/experiments/phase11_v2/experiment_summary.json` | `Recall@1, @3, @5` curves for `bm25`, `dense`, `hybrid`, `hybrid_plus_graph` | Lexical/hybrid reach `1.00` by `K=1`; fallback dense trails slightly. | No |
| `06_graph_vs_hybrid_tradeoff` | `results/experiments/phase11_v2/experiment_summary.json` | `hybrid` vs `hybrid_plus_graph` across `P@1`, `P@3`, `R@3`, `MRR`, `nDCG@3` + median latency | Shows `P@3` jump (`0.333 → 0.852`) vs slight `P@1` / latency trade-off. | **Yes (#3)** |
| `07_workflow_comparison` | `results/workflow_evaluation_summary.json` + Phase 11 | Unnecessary tool calls (fixed vs orchestrator) & 3-strategy state-machine latency | Orchestrator removes `8` wasted calls (`0` vs `8`); bounded retry stays `<7 ms` P95 offline. | **Yes (#4)** |
| `08_error_distribution_phase11` | `results/experiments/phase11_v2/experiment_summary.json` | Exact FP/FN row counts per XYZ dimension (`test_fresh_v2`, `n=60`) | Pinpoints `has_z` substring bug as dominant error source. | No |

### Top 4 Recommended Charts for README (Phase 20)
1. `03_guardrail_effectiveness.png` — strongest headline proof of ResumeIQ's core safety guarantee.
2. `01_retrieval_strategy_comparison.png` — shows rigorous 6-strategy zero-leakage evaluation.
3. `06_graph_vs_hybrid_tradeoff.png` — visually explains the honest graph-vs-hybrid engineering trade-off.
4. `07_workflow_comparison.png` — shows unnecessary-call elimination and bounded latency.
