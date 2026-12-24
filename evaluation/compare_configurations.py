"""
Generates genuine comparison charts strictly from actual measured evaluation_summary.json.
Never fabricates data for unexecuted live Gemini runs.
"""
import json
from pathlib import Path
from typing import Dict, Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def generate_charts(summary: Dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Guardrail Ablation Chart (Invalid Rewrites: Without vs With Guardrails)
    ablation = summary["guardrail_ablation"]["invalid_rewrites"]
    without_g = ablation["without_guardrails"]
    with_g = ablation["with_guardrails"]

    labels = ["Unsupported\nNumber Rate", "Unsupported\nSkill Rate", "Unsupported\nClaim Rate", "Factual\nConsistency"]
    vals_b = [
        without_g["unsupported_number_rate"] * 100,
        without_g["unsupported_skill_rate"] * 100,
        without_g["unsupported_claim_rate"] * 100,
        without_g["factual_consistency_rate"] * 100,
    ]
    vals_c = [
        with_g["unsupported_number_rate"] * 100,
        with_g["unsupported_skill_rate"] * 100,
        with_g["unsupported_claim_rate"] * 100,
        with_g["factual_consistency_rate"] * 100,
    ]

    x = np.arange(len(labels))
    width = 0.36
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    b1 = ax.bar(x - width / 2, vals_b, width, label="Without Guardrails (Raw Invalid Rewrites)", color="#dc2626")
    b2 = ax.bar(x + width / 2, vals_c, width, label="With Deterministic Guardrails (Config C Layer)", color="#16a34a")
    ax.set_ylabel("Percentage (%)")
    ax.set_title(f"Guardrail Ablation on Held-Out Invalid Rewrites (n={ablation['without_guardrails']['n']})")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 112)
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    for bar in list(b1) + list(b2):
        h = bar.get_height()
        ax.annotate(f"{h:.1f}%", xy=(bar.get_x() + bar.get_width() / 2, h),
                    xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8)
    fig.tight_layout()
    fig.savefig(out_dir / "guardrail_ablation.png", dpi=150)
    plt.close(fig)

    # 2. Config A Ground-Truth XYZ Classification F1
    cls_a = summary["configurations"]["A_deterministic_only"].get("classification", {})
    if cls_a:
        dims = ["What Built (X)", "Technical How (Z)", "Measurable\nOutcome (Y)"]
        f1s = [
            cls_a["has_clear_what_was_built"]["f1"] * 100,
            cls_a["has_technical_how"]["f1"] * 100,
            cls_a["has_measurable_outcome"]["f1"] * 100,
        ]
        precs = [
            cls_a["has_clear_what_was_built"]["precision"] * 100,
            cls_a["has_technical_how"]["precision"] * 100,
            cls_a["has_measurable_outcome"]["precision"] * 100,
        ]
        recs = [
            cls_a["has_clear_what_was_built"]["recall"] * 100,
            cls_a["has_technical_how"]["recall"] * 100,
            cls_a["has_measurable_outcome"]["recall"] * 100,
        ]
        xd = np.arange(len(dims))
        w = 0.25
        fig, ax = plt.subplots(figsize=(8.0, 4.6))
        ax.bar(xd - w, precs, w, label="Precision", color="#2563eb")
        ax.bar(xd, recs, w, label="Recall", color="#7c3aed")
        ax.bar(xd + w, f1s, w, label="F1 Score", color="#0d9488")
        ax.set_ylabel("Score (%)")
        ax.set_title("Config A (Deterministic Only) — XYZ Ground-Truth Classification")
        ax.set_xticks(xd)
        ax.set_xticklabels(dims)
        ax.set_ylim(0, 112)
        ax.legend()
        ax.grid(axis="y", linestyle="--", alpha=0.35)
        fig.tight_layout()
        fig.savefig(out_dir / "config_a_classification.png", dpi=150)
        plt.close(fig)

    # 3. PII Redaction Effectiveness by Token Type
    pii = summary["pii_redaction"]["by_type"]
    p_labels = list(pii.keys())
    p_rates = [pii[k]["rate"] * 100 for k in p_labels]
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    bars = ax.bar(p_labels, p_rates, color="#0284c7")
    ax.set_ylabel("Redaction Rate (%)")
    ax.set_title(f"Local PII Redaction Effectiveness (n={summary['pii_redaction']['total_pii_tokens']} tokens)")
    ax.set_ylim(0, 112)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    for bar in bars:
        h = bar.get_height()
        ax.annotate(f"{h:.1f}%", xy=(bar.get_x() + bar.get_width() / 2, h),
                    xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=9)
    fig.tight_layout()
    fig.savefig(out_dir / "pii_redaction_rates.png", dpi=150)
    plt.close(fig)

    # 4. Configuration Execution Status / Latency (only plots measured latencies)
    configs = summary["configurations"]
    measured_names = []
    medians = []
    p95s = []
    for key, cfg in configs.items():
        lat = cfg.get("latency", {})
        if lat.get("median_ms") is not None:
            measured_names.append(key)
            medians.append(lat["median_ms"])
            p95s.append(lat["p95_ms"])

    if measured_names:
        xm = np.arange(len(measured_names))
        fig, ax = plt.subplots(figsize=(6.8, 4.2))
        ax.bar(xm - 0.18, medians, 0.35, label="Median (p50) ms", color="#3b82f6")
        ax.bar(xm + 0.18, p95s, 0.35, label="P95 ms", color="#f59e0b")
        ax.set_ylabel("Latency (ms)")
        ax.set_title("Measured Response Latency (Executed Configurations Only)")
        ax.set_xticks(xm)
        ax.set_xticklabels(measured_names, rotation=10)
        ax.legend()
        ax.grid(axis="y", linestyle="--", alpha=0.35)
        fig.tight_layout()
        fig.savefig(out_dir / "latency_comparison.png", dpi=150)
        plt.close(fig)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    summary_path = root / "results" / "evaluation_summary.json"
    summary_data = json.loads(summary_path.read_text(encoding="utf-8"))
    generate_charts(summary_data, root / "results" / "charts")
    print("Generated charts in", root / "results" / "charts")
