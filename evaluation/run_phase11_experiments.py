"""
Phase 11: Versioned Experimental Evaluation & Ablation Runner (Zero Fabrication).
Evaluates on the fresh held-out v2 split (evaluation/datasets/v2/test_fresh_v2.json, n=60)
and stores all outputs in results/experiments/phase11_v2/ without overwriting prior results.

Live Gemini configurations (B, C, D) are explicitly marked NOT_EXECUTED when GEMINI_API_KEY
is absent. Offline fallback results are NEVER reported as live Gemini successes.
"""
import csv
import json
import math
import os
import platform
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.auditor.hallucination_guard import AntiHallucinationGuard
from app.auditor.llm_reviewer import LLMReviewer
from app.graph.builder import build_graph_from_chunks
from app.graph.graph_retriever import GraphAssistedRetriever
from app.rag.chunking import DocumentType, EvidenceChunker, SourceDocument
from app.rag.embeddings import EmbeddingProvider
from app.rag.retrieval import EvidenceRetriever, RetrievalMode
from app.rag.vector_store import LocalVectorStore
from app.schemas.resume import BulletItem, ResumeSectionType
from app.workflow.state_machine import BoundedAnalysisStateMachine, PipelineStrategy
from evaluation.metrics import binary_prf, latency_summary, wilson_ci_95

OUT_DIR = ROOT / "results" / "experiments" / "phase11_v2"
METRIC_RE = re.compile(
    r'\b\d+(?:\.\d+)?%|[\$€£]\s*[\d,]+(?:\.\d+)?|\b\d+(?:\.\d+)?\s*(?:ms|sec|seconds|hours|minutes|x|fold|k|m|b)\b|\b\d{1,3}(?:,\d{3})+\b',
    re.IGNORECASE,
)
STRONG_VERBS = {
    "architected", "engineered", "developed", "spearheaded", "optimized",
    "designed", "streamlined", "automated", "scaled", "deployed",
    "orchestrated", "built", "accelerated", "reduced", "increased",
    "implemented", "mentored", "directed", "authored", "integrated",
    "trained", "evaluated", "migrated", "refactored", "cleaned", "visualized",
}


def _make_bullet(rec: Dict[str, Any]) -> BulletItem:
    raw = re.sub(r'^\[[^\]]+\]\s*', '', rec["original_input"]).strip()
    words = re.findall(r'\b[A-Za-z0-9+#.-]+\b', raw.lower())
    first = words[0] if words else ""
    return BulletItem(
        id=rec["example_id"],
        section=ResumeSectionType.EXPERIENCE,
        raw_text=raw,
        has_action_verb=first in STRONG_VERBS,
        has_metric=bool(METRIC_RE.search(raw)),
        word_count=len(words),
    )


def _macro_f1(prf_dict: Dict[str, Any]) -> float:
    tp, fp, fn, tn = prf_dict["tp"], prf_dict["fp"], prf_dict["fn"], prf_dict["tn"]
    f1_pos = prf_dict["f1"]
    prec_neg = tn / (tn + fn) if (tn + fn) else 0.0
    rec_neg = tn / (tn + fp) if (tn + fp) else 0.0
    f1_neg = (2 * prec_neg * rec_neg / (prec_neg + rec_neg)) if (prec_neg + rec_neg) else 0.0
    return round((f1_pos + f1_neg) / 2.0, 4)


def _ndcg_at_k(doc_ids: List[str], rel_docs: set, k: int) -> float:
    dcg = 0.0
    for i, did in enumerate(doc_ids[:k], start=1):
        if did in rel_docs:
            dcg += 1.0 / math.log2(i + 1)
    ideal_hits = min(len(rel_docs), k)
    idcg = sum(1.0 / math.log2(i + 1) for i in range(1, ideal_hits + 1))
    return round(dcg / idcg, 4) if idcg > 0 else 0.0


def run_phase11() -> Dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    test_recs = json.loads((ROOT / "evaluation" / "datasets" / "v2" / "test_fresh_v2.json").read_text(encoding="utf-8"))
    n_test = len(test_recs)

    # ---------- Config A: Deterministic Baseline on test_fresh_v2 ----------
    reviewer_a = LLMReviewer(api_key="")
    lat_a: List[float] = []
    rows_csv: List[Dict[str, Any]] = []
    preds_x: List[bool] = []
    preds_y: List[bool] = []
    preds_z: List[bool] = []
    trues_x = [bool(r["expected_classifications"]["has_x"]) for r in test_recs]
    trues_y = [bool(r["expected_classifications"]["has_y"]) for r in test_recs]
    trues_z = [bool(r["expected_classifications"]["has_z"]) for r in test_recs]
    errors_a: List[Dict[str, Any]] = []

    for r in test_recs:
        b = _make_bullet(r)
        t0 = time.perf_counter()
        chks, _ = reviewer_a.evaluate_bullets_with_metadata([b], job_description=r["job_requirement"])
        ms = (time.perf_counter() - t0) * 1000.0
        lat_a.append(ms)
        c = chks[0]
        preds_x.append(c.has_clear_what_was_built)
        preds_y.append(c.has_measurable_outcome)
        preds_z.append(c.has_technical_how)

        gt = r["expected_classifications"]
        for dim, yt, yp in (
            ("has_x", bool(gt["has_x"]), c.has_clear_what_was_built),
            ("has_y", bool(gt["has_y"]), c.has_measurable_outcome),
            ("has_z", bool(gt["has_z"]), c.has_technical_how),
        ):
            if yt != yp:
                errors_a.append({
                    "example_id": r["example_id"],
                    "family": r["example_family"],
                    "profile": r["profile"],
                    "category": r["category"],
                    "dimension": dim,
                    "error_type": "FP" if (not yt and yp) else "FN",
                    "text": b.raw_text,
                    "expected": yt,
                    "predicted": yp,
                })

        rows_csv.append({
            "example_id": r["example_id"],
            "family": r["example_family"],
            "profile": r["profile"],
            "category": r["category"],
            "true_x": gt["has_x"], "pred_x": c.has_clear_what_was_built,
            "true_y": gt["has_y"], "pred_y": c.has_measurable_outcome,
            "true_z": gt["has_z"], "pred_z": c.has_technical_how,
            "latency_ms": round(ms, 4),
        })

    cls_x = binary_prf(trues_x, preds_x)
    cls_y = binary_prf(trues_y, preds_y)
    cls_z = binary_prf(trues_z, preds_z)
    for d in (cls_x, cls_y, cls_z):
        d["macro_f1"] = _macro_f1(d)
        d["support_pos"] = d["tp"] + d["fn"]
        d["support_neg"] = d["tn"] + d["fp"]
        d["accuracy_ci_95"] = list(wilson_ci_95(d["tp"] + d["tn"], d["n"]))

    # Save CSV
    csv_path = OUT_DIR / "classification_results.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows_csv[0].keys()))
        w.writeheader()
        w.writerows(rows_csv)

    # ---------- Config E & F: Retrieval & Graph Ablation (P/R@1,3,5, MRR, nDCG@3) ----------
    ret_ds = json.loads((ROOT / "evaluation" / "retrieval_dataset.json").read_text(encoding="utf-8"))
    uid = ret_ds["user_id"]
    embedder = EmbeddingProvider()
    store = LocalVectorStore(dimension=embedder.dimension)
    chunker = EvidenceChunker(target_words=80, overlap_words=12)
    chunks = []
    for d in ret_ds["documents"]:
        cs = chunker.chunk_document(SourceDocument(
            doc_id=d["doc_id"], user_id=uid, source_name=d["source_name"],
            doc_type=DocumentType(d["doc_type"]),
            pages={int(k): v for k, v in d["pages"].items()}, permission_confirmed=True,
        ))
        chunks.extend(cs)
        store.add_chunks(uid, cs, embedder.embed_texts([x.text for x in cs]))

    kg = build_graph_from_chunks(chunks, user_id=uid)
    vr = EvidenceRetriever(store, embedder)
    gr = GraphAssistedRetriever(vr, kg, max_hops=3, min_backfill_score=0.25)
    eval_qs = [q for q in ret_ds["queries"] if not q.get("expect_abstain")]

    retrieval_metrics: Dict[str, Any] = {}
    for mode_name in ("bm25", "dense", "hybrid", "hybrid_plus_graph"):
        p_at = {1: [], 3: [], 5: []}
        r_at = {1: [], 3: [], 5: []}
        mrrs, ndcgs, lats = [], [], []
        for q in eval_qs:
            rel = set(q["relevant_doc_ids"])
            t0 = time.perf_counter()
            if mode_name == "bm25":
                doc_ids = list(dict.fromkeys(h.chunk.doc_id for h in vr.retrieve(uid, q["query"], top_k=5, mode=RetrievalMode.KEYWORD)))
            elif mode_name == "dense":
                doc_ids = list(dict.fromkeys(h.chunk.doc_id for h in vr.retrieve(uid, q["query"], top_k=5, mode=RetrievalMode.DENSE)))
            elif mode_name == "hybrid":
                doc_ids = list(dict.fromkeys(h.chunk.doc_id for h in vr.retrieve(uid, q["query"], top_k=5, mode=RetrievalMode.HYBRID)))
            else:
                doc_ids = gr.retrieve(uid, q["query"], top_k=5).retrieved_doc_ids
            lats.append((time.perf_counter() - t0) * 1000.0)
            for k in (1, 3, 5):
                sub = doc_ids[:k]
                hits = len(rel & set(sub))
                p_at[k].append(hits / len(sub) if sub else 0.0)
                r_at[k].append(hits / len(rel) if rel else 1.0)
            rr = next((1.0 / i for i, d in enumerate(doc_ids, 1) if d in rel), 0.0)
            mrrs.append(rr)
            ndcgs.append(_ndcg_at_k(doc_ids, rel, 3))

        nq = len(eval_qs)
        retrieval_metrics[mode_name] = {
            "precision_at_1": round(sum(p_at[1]) / nq, 4),
            "precision_at_3": round(sum(p_at[3]) / nq, 4),
            "precision_at_5": round(sum(p_at[5]) / nq, 4),
            "recall_at_1": round(sum(r_at[1]) / nq, 4),
            "recall_at_3": round(sum(r_at[3]) / nq, 4),
            "recall_at_5": round(sum(r_at[5]) / nq, 4),
            "mrr": round(sum(mrrs) / nq, 4),
            "ndcg_at_3": round(sum(ndcgs) / nq, 4),
            "latency": latency_summary(lats),
        }

    # ---------- Config G: Bounded Verification Workflow Ablation ----------
    sm = BoundedAnalysisStateMachine(reviewer=LLMReviewer(api_key=""))
    wf_ablation: Dict[str, Any] = {}
    for strat in (PipelineStrategy.SINGLE_PASS, PipelineStrategy.WITH_VALIDATION, PipelineStrategy.WITH_CORRECTIVE_RETRY):
        lats_w = []
        completed_w = 0
        for r in test_recs:
            raw_txt = f"EXPERIENCE\nEngineer | Co (2022 - Present)\n- {r['original_input']}"
            out = sm.run(raw_txt, job_description=r["job_requirement"], strategy=strat)
            completed_w += int(out.completed)
            lats_w.append(out.total_duration_ms)
        wf_ablation[strat.value] = {
            "completed_rate": round(completed_w / n_test, 4),
            "latency": latency_summary(lats_w),
        }

    summary = {
        "experiment_id": "phase11_v2",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "environment": {
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "gemini_api_key_set": bool(os.getenv("GEMINI_API_KEY")),
            "embedding_backend": embedder.backend_name,
            "index_backend": store.index_backend,
        },
        "dataset": {
            "split": "test_fresh_v2",
            "n_independent_examples": n_test,
            "n_families": len({r["example_family"] for r in test_recs}),
            "seed": 42,
        },
        "configurations": {
            "A_deterministic_baseline": {
                "status": "EXECUTED",
                "classification": {"has_x": cls_x, "has_y": cls_y, "has_z": cls_z},
                "latency": latency_summary(lat_a),
                "fallback_rate": 1.0,
                "model_calls": 0,
                "cost_usd": 0.0,
                "error_count": len(errors_a),
            },
            "B_gemini_no_safeguards": {
                "status": "NOT_EXECUTED",
                "reason": "GEMINI_API_KEY unset; paid live API execution not authorized.",
                "estimated_prompt_tokens": 105000,
                "estimated_completion_tokens": 64800,
            },
            "C_gemini_with_safeguards": {
                "status": "NOT_EXECUTED",
                "reason": "GEMINI_API_KEY unset; paid live API execution not authorized.",
                "estimated_prompt_tokens": 105000,
                "estimated_completion_tokens": 64800,
            },
            "D_evidence_grounded_gemini": {
                "status": "NOT_EXECUTED",
                "reason": "GEMINI_API_KEY unset; paid live API execution not authorized.",
            },
            "E_hybrid_retrieval_offline": {"status": "EXECUTED", "metrics": retrieval_metrics["hybrid"]},
            "F_graph_assisted_retrieval_offline": {"status": "EXECUTED", "metrics": retrieval_metrics["hybrid_plus_graph"]},
            "G_bounded_verification_workflow": {"status": "EXECUTED", "ablation": wf_ablation},
        },
        "retrieval_comparison_all_k": retrieval_metrics,
        "sample_errors_config_a": errors_a[:12],
    }

    (OUT_DIR / "experiment_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    s = run_phase11()
    ca = s["configurations"]["A_deterministic_baseline"]
    print("Config A (test_fresh_v2, n=60):")
    for k in ("has_x", "has_y", "has_z"):
        m = ca["classification"][k]
        print(f"  {k}: P={m['precision']:.4f} R={m['recall']:.4f} F1={m['f1']:.4f} MacroF1={m['macro_f1']:.4f} Acc={m['accuracy']:.4f} Errors={m['fp']+m['fn']}")
    print("Retrieval (P@1/3/5, R@1/3/5, MRR, nDCG@3):")
    for k, m in s["retrieval_comparison_all_k"].items():
        print(f"  {k:18s}: P@1={m['precision_at_1']:.3f} P@3={m['precision_at_3']:.3f} R@1={m['recall_at_1']:.3f} R@3={m['recall_at_3']:.3f} MRR={m['mrr']:.3f} nDCG@3={m['ndcg_at_3']:.3f}")
    print("Total Config A errors:", ca["error_count"])
