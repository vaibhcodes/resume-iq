"""
Compares:
  A. Fixed sequential pipeline (WorkflowMode.FIXED_PIPELINE)
  B. Bounded tool-using AI orchestrator (WorkflowMode.ORCHESTRATOR)

Measures:
  - Task completion rate
  - Correct tool selection rate (F1 against scenario expected_tools)
  - Unnecessary tool calls (total and per-task)
  - Unsupported recommendations rate
  - Execution latency (median & p95 ms)
  - Model request count
  - Token usage & estimated cost
"""
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.auditor.llm_reviewer import LLMReviewer
from app.rag.chunking import DocumentType, EvidenceChunker, SourceDocument
from app.rag.embeddings import EmbeddingProvider
from app.rag.retrieval import EvidenceRetriever, RetrievalMode
from app.rag.vector_store import LocalVectorStore
from app.workflow.orchestrator import BoundedResumeOrchestrator, WorkflowMode
from evaluation.metrics import latency_summary


def _build_scenarios() -> List[Dict[str, Any]]:
    return [
        {
            "scenario_id": "S1_full_jd_and_evidence",
            "user_id": "wf_user_with_ev",
            "resume_text": (
                "Alex Rivera\nalex@example.com | (555) 123-4567\n\n"
                "EXPERIENCE\nBackend Engineer | CloudCorp (2022 - Present)\n"
                "- Built Redis caching layer for PostgreSQL APIs.\n\n"
                "SKILLS\nPython, PostgreSQL, Redis"
            ),
            "job_description": "Senior Backend SWE requiring Python, FastAPI, PostgreSQL, Redis, Docker.",
            "expected_tools": {
                "extract_resume_sections",
                "analyze_job_requirements",
                "retrieve_candidate_evidence",
                "evaluate_resume_bullets",
                "validate_supported_claims",
                "calculate_skill_coverage",
                "generate_clarification_questions",
                "produce_final_report",
            },
        },
        {
            "scenario_id": "S2_resume_only_no_jd_no_evidence",
            "user_id": "wf_user_empty",
            "resume_text": (
                "EXPERIENCE\nEngineer | Acme (2021 - Present)\n"
                "- Optimized SQL queries reducing latency by 35% using PostgreSQL.\n\n"
                "SKILLS\nPostgreSQL, Python"
            ),
            "job_description": None,
            "expected_tools": {
                "extract_resume_sections",
                "evaluate_resume_bullets",
                "calculate_skill_coverage",
                "produce_final_report",
            },
        },
        {
            "scenario_id": "S3_jd_no_evidence",
            "user_id": "wf_user_empty",
            "resume_text": (
                "EXPERIENCE\nEngineer | Beta (2020 - Present)\n"
                "- Worked on backend services and maintained API endpoints.\n\n"
                "SKILLS\nPython, Docker"
            ),
            "job_description": "Backend Engineer requiring Python, Kubernetes, Docker.",
            "expected_tools": {
                "extract_resume_sections",
                "analyze_job_requirements",
                "evaluate_resume_bullets",
                "validate_supported_claims",
                "calculate_skill_coverage",
                "generate_clarification_questions",
                "produce_final_report",
            },
        },
        {
            "scenario_id": "S4_minimal_resume_no_skills",
            "user_id": "wf_user_empty",
            "resume_text": (
                "EXPERIENCE\nDeveloper | Gamma (2023 - Present)\n"
                "- Deployed automated pipeline reducing release duration by 40% using CI/CD."
            ),
            "job_description": None,
            "expected_tools": {
                "extract_resume_sections",
                "evaluate_resume_bullets",
                "produce_final_report",
            },
        },
        {
            "scenario_id": "S5_evidence_and_no_jd",
            "user_id": "wf_user_with_ev",
            "resume_text": (
                "EXPERIENCE\nBackend Engineer | Delta (2022 - Present)\n"
                "- Maintained Redis caching layer for product catalog endpoints.\n\n"
                "SKILLS\nRedis, PostgreSQL"
            ),
            "job_description": None,
            "expected_tools": {
                "extract_resume_sections",
                "retrieve_candidate_evidence",
                "evaluate_resume_bullets",
                "validate_supported_claims",
                "calculate_skill_coverage",
                "generate_clarification_questions",
                "produce_final_report",
            },
        },
    ]


def run_workflow_evaluation() -> Dict[str, Any]:
    embedder = EmbeddingProvider()
    store = LocalVectorStore(dimension=embedder.dimension)
    chunker = EvidenceChunker()
    doc = SourceDocument(
        doc_id="ev_redis_doc",
        user_id="wf_user_with_ev",
        source_name="redis_postmortem.md",
        doc_type=DocumentType.TECHNICAL_DOC,
        pages={1: "REDIS CACHE\nBuilt Redis caching layer for PostgreSQL catalog API reducing p99 latency by 42%."},
        permission_confirmed=True,
    )
    chunks = chunker.chunk_document(doc)
    store.add_chunks("wf_user_with_ev", chunks, embedder.embed_texts([c.text for c in chunks]))
    retriever = EvidenceRetriever(store, embedder)
    orchestrator = BoundedResumeOrchestrator(reviewer=LLMReviewer(api_key=""), retriever=retriever)

    scenarios = _build_scenarios()
    summary_modes: Dict[str, Any] = {}

    for mode in (WorkflowMode.FIXED_PIPELINE, WorkflowMode.ORCHESTRATOR):
        completed = 0
        correct_f1s: List[float] = []
        unnecessary_calls = 0
        unsupported_recs = 0
        latencies: List[float] = []
        model_requests = 0
        per_scenario: List[Dict[str, Any]] = []

        for sc in scenarios:
            res = orchestrator.run(
                user_id=sc["user_id"],
                resume_text=sc["resume_text"],
                job_description=sc["job_description"],
                retrieval_mode=RetrievalMode.HYBRID,
                mode=mode,
            )
            if res.completed:
                completed += 1
            called = set(res.tools_called)
            expected = sc["expected_tools"]
            tp = len(called & expected)
            extra = len(called - expected)
            missed = len(expected - called)
            prec = tp / (tp + extra) if (tp + extra) else 1.0
            rec = tp / (tp + missed) if (tp + missed) else 1.0
            f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
            correct_f1s.append(f1)
            unnecessary_calls += extra
            latencies.append(res.total_latency_ms)
            model_requests += res.model_request_count
            if res.report and res.report.flagged_bullet_ids:
                unsupported_recs += len(res.report.flagged_bullet_ids)

            per_scenario.append({
                "scenario_id": sc["scenario_id"],
                "completed": res.completed,
                "tools_called": res.tools_called,
                "tools_skipped": res.tools_skipped,
                "expected_count": len(expected),
                "unnecessary_calls": extra,
                "selection_f1": round(f1, 4),
                "latency_ms": res.total_latency_ms,
                "human_confirmation_required": res.human_confirmation_required,
            })

        n = len(scenarios)
        summary_modes[mode.value] = {
            "n_scenarios": n,
            "task_completion_rate": round(completed / n, 4),
            "avg_tool_selection_f1": round(sum(correct_f1s) / n, 4),
            "total_unnecessary_tool_calls": unnecessary_calls,
            "avg_unnecessary_calls_per_task": round(unnecessary_calls / n, 2),
            "unsupported_recommendations": unsupported_recs,
            "model_request_count": model_requests,
            "token_usage": 0,
            "estimated_cost_usd": 0.0,
            "latency": latency_summary(latencies),
            "per_scenario": per_scenario,
        }

    out = {"configurations": summary_modes}
    out_path = ROOT / "results" / "workflow_evaluation_summary.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    result = run_workflow_evaluation()
    for name, m in result["configurations"].items():
        print(
            f"{name:15s} | Complete={m['task_completion_rate']:.2f} | "
            f"ToolF1={m['avg_tool_selection_f1']:.4f} | "
            f"ExtraCalls={m['total_unnecessary_tool_calls']} | "
            f"Unsupp={m['unsupported_recommendations']} | "
            f"MedLat={m['latency']['median_ms']:.2f}ms | "
            f"P95Lat={m['latency']['p95_ms']:.2f}ms | "
            f"ModelReqs={m['model_request_count']}"
        )
