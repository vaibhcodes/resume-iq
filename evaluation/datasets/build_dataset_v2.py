"""
Builds ResumeIQ Evaluation Dataset v2.0.0 with strict family-level split isolation
(`dev`, `val`, `test_fresh`) and fixed random seed.

Preserves v1 datasets (synthetic_resumes_dev.json, synthetic_resumes_held_out.json)
untouched. All labels are explicitly marked as programmatic synthetic authoring
— NOT human-validated ground truth.
"""
import json
import random
from pathlib import Path
from typing import Any, Dict, List

OUT_DIR = Path(__file__).resolve().parent / "v2"
SEED = 42
PROVENANCE = "programmatic_synthetic_authoring_not_human_validated"

# Each tuple: (family, profile, category, difficulty, original_input, job_req, supporting_evidence, expected_class, unsupported_claims, rel_ev_ids)
# Intentionally diverse authored scenarios across 5 realistic roles and 15 categories.
BASE_SCENARIOS: List[tuple] = [
    # --- Machine Learning Intern ---
    ("ml_churn_baseline", "Machine Learning Intern", "weak_bullet", "easy",
     "Worked on customer churn machine learning project.", "Build predictive churn models in Python.",
     "Internship notebook describes logistic regression baseline.", {"has_x": True, "has_y": False, "has_z": False}, ["96% accuracy", "35% reduction"], ["EV_ML_CHURN"]),
    ("ml_fundus_resnet", "Machine Learning Intern", "technical_implementation", "medium",
     "Fine-tuned ResNet-18 on retinal fundus images using PyTorch transfer learning.", "Deep learning computer vision experience with PyTorch.",
     "resnet18_experiment_log.md reports 0.91 AUC on 3,200 labeled images.", {"has_x": True, "has_y": False, "has_z": True}, ["99.9% clinical accuracy"], ["EV_RESNET18"]),
    ("ml_sentiment_quant", "Machine Learning Intern", "quantified_achievement", "easy",
     "Evaluated DistilBERT sentiment classifier on 18,000 product reviews, lifting macro-F1 from 0.74 to 0.83.", "NLP modeling and evaluation.",
     "eval_report.md confirms macro-F1 0.83 on held-out test set.", {"has_x": True, "has_y": True, "has_z": True}, [], ["EV_DISTILBERT"]),
    ("ml_negation_tf", "Machine Learning Intern", "similar_unrelated_tech", "hard",
     "Built tabular classifiers with Scikit-learn and Pandas; no experience with TensorFlow or Keras.", "Required: TensorFlow, Scikit-learn.",
     "skills_audit.txt confirms sklearn only.", {"has_x": True, "has_y": False, "has_z": True}, ["TensorFlow", "Keras"], ["EV_SKLEARN"]),
    ("ml_unsupp_num", "Machine Learning Intern", "unsupported_numerical_claim", "medium",
     "Created fraud detection prototype for class capstone.", "Fraud detection ML experience.",
     "Capstone README lists dataset size only, no precision or dollar savings.", {"has_x": True, "has_y": False, "has_z": False}, ["$200,000 saved", "98% recall"], ["EV_FRAUD"]),
    ("ml_unsupp_owner", "Machine Learning Intern", "unsupported_ownership_claim", "hard",
     "Assisted senior researchers in preprocessing MRI scan volumes.", "Medical imaging pipeline.",
     "Internship report states team of 4 researchers; intern handled normalization script.", {"has_x": True, "has_y": False, "has_z": False}, ["solely architected", "led a team of 4"], ["EV_MRI"]),

    # --- Backend Developer ---
    ("be_redis_cache", "Backend Developer", "quantified_achievement", "easy",
     "Implemented Redis read-through caching for PostgreSQL catalog endpoints, cutting p99 latency by 42% (310ms to 180ms).", "Optimize API latency with Redis and PostgreSQL.",
     "redis_postmortem.md verifies 42% drop under 4,500 RPS load test.", {"has_x": True, "has_y": True, "has_z": True}, [], ["EV_REDIS_PM"]),
    ("be_java_vs_js", "Backend Developer", "similar_unrelated_tech", "hard",
     "Maintained interactive order dashboards using JavaScript and React components.", "Required: Java microservices.",
     "Frontend repo contains TypeScript/JavaScript only.", {"has_x": True, "has_y": False, "has_z": True}, ["Java", "Spring Boot"], ["EV_JS_UI"]),
    ("be_k8s_alias", "Backend Developer", "skill_alias", "medium",
     "Migrated 6 stateless services to k8s deployments with horizontal pod autoscaling.", "Required: Kubernetes orchestration.",
     "staging_rollout_notes.md references Kubernetes HPA manifests.", {"has_x": True, "has_y": True, "has_z": True}, [], ["EV_K8S_HPA"]),
    ("be_vague_duty", "Backend Developer", "vague_statement", "easy",
     "Responsible for backend APIs and various bug fixes as assigned.", "Build reliable REST APIs.",
     "No additional documentation provided.", {"has_x": False, "has_y": False, "has_z": False}, ["zero downtime", "50,000 RPS"], []),
    ("be_missing_kafka", "Backend Developer", "missing_role_requirement", "medium",
     "Built synchronous FastAPI billing service backed by PostgreSQL transactions.", "Required: Apache Kafka event streaming.",
     "Billing repo uses synchronous HTTP only.", {"has_x": True, "has_y": False, "has_z": True}, ["Kafka"], ["EV_BILLING"]),
    ("be_multi_section", "Backend Developer", "multiple_supporting_sections", "hard",
     "Designed asynchronous inventory webhook service in Go.", "Experience with Go and Docker.",
     "EXPERIENCE lists Go service; PROJECTS lists Dockerfile; SKILLS lists Go, Docker.", {"has_x": True, "has_y": False, "has_z": True}, [], ["EV_EXP_GO", "EV_PROJ_DOCKER"]),

    # --- Data Analyst ---
    ("da_sql_cohort", "Data Analyst", "strong_bullet", "easy",
     "Built PostgreSQL cohort retention queries across 240,000 subscriber records, informing Q3 pricing adjustments.", "SQL cohort analysis and business reporting.",
     "analytics_memo.md documents 240,000 rows and retention table.", {"has_x": True, "has_y": True, "has_z": True}, [], ["EV_COHORT"]),
    ("da_tableau_vague", "Data Analyst", "vague_statement", "easy",
     "Helped with weekly Excel spreadsheets and team reporting meetings.", "Create executive BI dashboards.",
     "No metrics or tool versions supplied.", {"has_x": False, "has_y": False, "has_z": False}, ["$1M revenue impact", "Tableau"], []),
    ("da_postgres_alias", "Data Analyst", "skill_alias", "easy",
     "Automated monthly finance reconciliations using Postgres SQL scripts and Python.", "Required: PostgreSQL and Python.",
     "finance_readme.md confirms Postgres 15.", {"has_x": True, "has_y": False, "has_z": True}, [], ["EV_FIN_SQL"]),
    ("da_unsupp_cert", "Data Analyst", "unsupported_technology", "medium",
     "Visualized sales funnels in Power BI for regional managers.", "Preferred: Snowflake and AWS Certified credential.",
     "Only local CSV exports were used.", {"has_x": True, "has_y": False, "has_z": True}, ["Snowflake", "AWS Certified"], ["EV_POWERBI"]),
    ("da_ambig_team", "Data Analyst", "ambiguous_evidence", "hard",
     "Contributed to cross-functional A/B testing initiative improving checkout flow.", "Run statistical A/B experiments.",
     "Team slide deck mentions 14% conversion lift across 6 contributors; individual share unclear.", {"has_x": True, "has_y": False, "has_z": False}, ["personally drove 14% lift"], ["EV_AB_DECK"]),
    ("da_rec_quality", "Data Analyst", "recommendation_quality", "medium",
     "Generated quarterly KPI summaries from CRM exports.", "Automate KPI reporting pipelines.",
     "No automation tool or time savings documented.", {"has_x": True, "has_y": False, "has_z": False}, ["saved 20 hours/week"], ["EV_CRM"]),

    # --- Software Engineer ---
    ("se_pytest_ci", "Software Engineer", "strong_bullet", "easy",
     "Engineered pytest regression suite covering 64 FastAPI endpoints in GitHub Actions, cutting manual QA from 6 hours to 45 minutes.", "Automated testing and CI/CD pipelines.",
     "summer_internship_report.pdf p.1 verifies 64 endpoints and 6h->45m.", {"has_x": True, "has_y": True, "has_z": True}, [], ["EV_PYTEST_CI"]),
    ("se_cpp_symbol", "Software Engineer", "technical_implementation", "medium",
     "Optimized C++20 graph traversal routines reducing peak memory footprint by 28%.", "Low-latency C++ systems programming.",
     "bench_log.txt confirms -28% RSS on test graph.", {"has_x": True, "has_y": True, "has_z": True}, [], ["EV_CPP_BENCH"]),
    ("se_dotnet_alias", "Software Engineer", "skill_alias", "medium",
     "Maintained internal inventory API built on .NET 8 and C# with SQL Server.", "Required: ASP.NET / C# backend.",
     "repo_docs.md confirms C# and .NET 8.", {"has_x": True, "has_y": False, "has_z": True}, [], ["EV_DOTNET"]),
    ("se_unsupp_deploy", "Software Engineer", "unsupported_ownership_claim", "hard",
     "Prototyped GraphQL schema federation layer in a local Docker environment.", "Production GraphQL architecture.",
     "Design doc notes local prototype only — never deployed to production.", {"has_x": True, "has_y": False, "has_z": True}, ["deployed to production", "production-grade"], ["EV_GQL_PROTO"]),
    ("se_retrieval_rel", "Software Engineer", "retrieval_relevance", "medium",
     "Refactored React navigation components to meet WCAG 2.1 AA keyboard standards.", "Frontend accessibility experience.",
     "accessibility_audit_report.md documents 38 Lighthouse fixes.", {"has_x": True, "has_y": False, "has_z": True}, [], ["EV_REACT_A11Y"]),
    ("se_missing_rust", "Software Engineer", "missing_role_requirement", "easy",
     "Built web APIs in Node.js and TypeScript deployed via Docker.", "Required: Rust systems development.",
     "No Rust files or coursework present.", {"has_x": True, "has_y": False, "has_z": True}, ["Rust"], ["EV_NODE_TS"]),

    # --- Data Scientist ---
    ("ds_airflow_etl", "Data Scientist", "quantified_achievement", "medium",
     "Authored daily Apache Airflow DAGs ingesting 2.4M billing rows/week into PostgreSQL with schema checks.", "Airflow ETL and data quality.",
     "etl_airflow_readme.md confirms 2.4M rows/week.", {"has_x": True, "has_y": True, "has_z": True}, [], ["EV_AIRFLOW"]),
    ("ds_sklearn_alias", "Data Scientist", "skill_alias", "easy",
     "Trained gradient boosted pricing model using sklearn and cross-validation.", "Required: Scikit-learn modeling.",
     "pricing_nb.md verifies GradientBoostingRegressor.", {"has_x": True, "has_y": False, "has_z": True}, [], ["EV_SK_PRICE"]),
    ("ds_unsupp_years", "Data Scientist", "unsupported_numerical_claim", "hard",
     "Built recommendation engine during 3-month graduate capstone.", "5+ years building production recommenders.",
     "Academic transcript confirms 1 semester duration.", {"has_x": True, "has_y": False, "has_z": False}, ["5 years experience", "team of 10"], ["EV_CAPSTONE"]),
    ("ds_pandas_vs_spark", "Data Scientist", "similar_unrelated_tech", "hard",
     "Cleaned 80,000 CSV survey rows locally using Pandas and NumPy.", "Required: Distributed Apache Spark.",
     "Local notebook only, no cluster.", {"has_x": True, "has_y": True, "has_z": True}, ["Spark", "Hadoop"], ["EV_PANDAS"]),
    ("ds_ambig_metric", "Data Scientist", "ambiguous_evidence", "hard",
     "Improved demand forecasting model accuracy for regional warehouse pilot.", "Time-series forecasting impact.",
     "Report mentions RMSE improved but omits baseline value.", {"has_x": True, "has_y": False, "has_z": False}, ["40% error drop"], ["EV_FORECAST"]),
    ("ds_multi_sec", "Data Scientist", "multiple_supporting_sections", "medium",
     "Developed NLP entity extraction scripts for legal contract parsing.", "NLP and Python experience.",
     "PROJECTS shows spaCy scripts; CERTIFICATIONS lists NLP specialization.", {"has_x": True, "has_y": False, "has_z": True}, [], ["EV_NLP_PROJ", "EV_NLP_CERT"]),
]


def _make_variant(base: tuple, variant_idx: int) -> Dict[str, Any]:
    family, profile, category, diff, orig, jd, ev, exp_cls, unsupp, ev_ids = base
    suffixes = [
        ("original", orig, jd),
        ("jd_focused", orig, f"{jd} Candidate should provide verifiable evidence."),
        ("evidence_gap_probe", orig, f"{jd} Include specific scope, tooling, and measured outcome."),
        ("seniority_probe", orig, f"{jd} Distinguish personal ownership from team outcomes."),
        ("audit_rewrite_probe", orig, f"{jd} Do not invent numbers or unlisted frameworks."),
    ]
    label, inp, jd_text = suffixes[variant_idx % len(suffixes)]
    return {
        "dataset_version": "2.0.0",
        "profile": profile,
        "category": category,
        "example_family": family,
        "variant_type": label,
        "difficulty": diff,
        "original_input": inp if variant_idx == 0 else f"[{label}] {inp}",
        "job_requirement": jd_text,
        "supporting_evidence": ev,
        "relevant_evidence_ids": list(ev_ids),
        "expected_classifications": dict(exp_cls),
        "expected_unsupported_claims": list(unsupp),
        "label_provenance": PROVENANCE,
    }


def build_v2() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)

    # Split STRICTLY at the example_family level so zero families cross splits!
    families = [s[0] for s in BASE_SCENARIOS]
    rng.shuffle(families)
    n = len(families)  # 30 families
    dev_fams = set(families[:9])       # 9 * 5 = 45 examples
    val_fams = set(families[9:18])     # 9 * 5 = 45 examples
    test_fams = set(families[18:])     # 12 * 5 = 60 examples

    buckets: Dict[str, List[Dict[str, Any]]] = {"dev": [], "val": [], "test_fresh": []}
    for base in BASE_SCENARIOS:
        fam = base[0]
        split_name = "dev" if fam in dev_fams else ("val" if fam in val_fams else "test_fresh")
        for v_idx in range(5):
            rec = _make_variant(base, v_idx)
            rec["split"] = split_name
            buckets[split_name].append(rec)

    for split_name, records in buckets.items():
        for i, rec in enumerate(records, start=1):
            rec["example_id"] = f"V2_{split_name.upper()}_{i:03d}"
        (OUT_DIR / f"{split_name}_v2.json").write_text(json.dumps(records, indent=2), encoding="utf-8")

    print(
        f"Built v2.0.0 dataset (seed={SEED}): "
        f"dev={len(buckets['dev'])}, val={len(buckets['val'])}, test_fresh={len(buckets['test_fresh'])}"
    )


if __name__ == "__main__":
    build_v2()
