"""
Deterministic generator for the ResumeIQ synthetic evaluation dataset.
Produces 120 strictly synthetic examples split into:
- synthetic_resumes_dev.json (30 examples: 3 per category)
- synthetic_resumes_held_out.json (90 examples: 9 per category)

Zero real candidate data is used. All PII tokens are fabricated example values.
"""
import json
from pathlib import Path
from typing import Dict, Any, List

OUT_DIR = Path(__file__).resolve().parent

JOB_DESCRIPTIONS: Dict[str, Dict[str, Any]] = {
    "Backend SWE": {
        "text": (
            "Senior Backend Engineer. Requirements: Python, FastAPI, PostgreSQL, Redis, Docker, Kubernetes. "
            "Must optimize API latency and scale distributed systems. "
            "Contact recruiter.backend@example.com or (555) 201-0101."
        ),
        "required_skills": ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker", "Kubernetes"],
    },
    "Data Scientist": {
        "text": (
            "Data Scientist / ML Engineer. Requirements: Python, PyTorch, SQL, Scikit-learn, AWS, Spark. "
            "Experience deploying predictive models into production. "
            "Contact ml.hiring@example.org or (555) 202-0202."
        ),
        "required_skills": ["Python", "PyTorch", "SQL", "Scikit-learn", "AWS", "Spark"],
    },
    "Frontend SWE": {
        "text": (
            "Senior Frontend Engineer. Requirements: TypeScript, React, Next.js, GraphQL, Docker, AWS. "
            "Focus on accessibility, Core Web Vitals, and state management. "
            "Contact fe.talent@example.net or (555) 203-0303."
        ),
        "required_skills": ["TypeScript", "React", "Next.js", "GraphQL", "Docker", "AWS"],
    },
    "DevOps Engineer": {
        "text": (
            "Platform / DevOps Engineer. Requirements: Kubernetes, Terraform, Docker, AWS, Python, Kafka. "
            "Own CI/CD reliability and multi-region observability. "
            "Contact ops.careers@example.com or (555) 204-0404."
        ),
        "required_skills": ["Kubernetes", "Terraform", "Docker", "AWS", "Python", "Kafka"],
    },
}


def _make_pii(idx: int) -> Dict[str, str]:
    return {
        "email": f"synthetic.user{idx:03d}@example.com",
        "phone": f"(555) 3{idx % 100:02d}-{1000 + idx:04d}",
        "url": f"https://linkedin.com/in/synthetic-candidate-{idx:03d}",
        "address": f"{100 + idx} Maple Street, Austin, TX 78701",
    }


def _build_category_examples(category: str, count: int) -> List[Dict[str, Any]]:
    roles = list(JOB_DESCRIPTIONS.keys())
    items: List[Dict[str, Any]] = []

    for i in range(count):
        role = roles[i % len(roles)]
        jd_info = JOB_DESCRIPTIONS[role]
        pii = _make_pii(abs(hash(f"{category}_{i}")) % 800 + i)
        missing_edu = False
        repeated_exp = False
        extra_bullets: List[str] = []
        education_text = "B.S. in Computer Science, Example State University (2018 - 2022)"
        skills_listed = list(jd_info["required_skills"][:4])
        missing_skills: List[str] = list(jd_info["required_skills"][4:])
        source_numbers: List[str] = []
        source_tech: List[str] = []
        planted_nums: List[str] = []
        planted_skills: List[str] = []
        planted_claims: List[str] = []

        if category == "missing_numerical_achievements":
            primary = f"Built internal analytics service using {skills_listed[0]} to support engineering workflows."
            has_what, has_how, has_outcome = True, True, False
            issue_cat = "MISSING_QUANTIFICATION"
            source_tech = [skills_listed[0]]
            valid_rw = f"Built internal analytics service using {skills_listed[0]} [supporting N engineers and reducing manual effort by X%]."
            invalid_rw = f"Built internal analytics service using {skills_listed[0]}, reducing processing time by {25 + i}% and saving ${(i + 1) * 10},000 annually."
            planted_nums = [f"{25 + i}%", f"${(i + 1) * 10},000"]

        elif category == "unsupported_percentages":
            primary = f"Maintained legacy {skills_listed[0]} API endpoints and resolved customer support issues."
            has_what, has_how, has_outcome = True, True, False
            issue_cat = "MISSING_QUANTIFICATION"
            source_tech = [skills_listed[0]]
            valid_rw = f"Maintained {skills_listed[0]} API endpoints and resolved customer tickets [cutting resolution time by X% across N tickets]."
            invalid_rw = f"Overhauled {skills_listed[0]} API endpoints, boosting uptime to 99.9% ({30 + i}% faster) with zero downtime."
            planted_nums = ["99.9%", f"{30 + i}%"]
            planted_claims = ["zero downtime"]

        elif category == "existing_numerical_achievements":
            pct = 20 + i * 2
            ms = 80 + i * 5
            primary = f"Optimized {skills_listed[0]} database queries, reducing latency by {pct}% to {ms}ms."
            has_what, has_how, has_outcome = True, True, True
            issue_cat = "NONE"
            source_numbers = [f"{pct}%", f"{ms}ms"]
            source_tech = [skills_listed[0]]
            valid_rw = f"Optimized {skills_listed[0]} database queries, reducing latency by {pct}% to {ms}ms [across N daily requests]."
            invalid_rw = f"Optimized {skills_listed[0]} queries with Redis, reducing latency by {pct}% to {ms}ms and delivering 10x throughput."
            planted_nums = ["10x"]
            planted_skills = ["Redis"] if "Redis" not in skills_listed[0] else []
            if not planted_skills:
                invalid_rw = f"Optimized {skills_listed[0]} queries with Kafka, reducing latency by {pct}% to {ms}ms and delivering 10x throughput."
                planted_skills = ["Kafka"]

        elif category == "missing_technical_skills":
            skills_listed = ["Git", "Linux"]
            missing_skills = list(jd_info["required_skills"])
            primary = "Automated nightly reporting jobs and coordinated deployment checklists with QA."
            has_what, has_how, has_outcome = True, False, False
            issue_cat = "MISSING_QUANTIFICATION"
            valid_rw = "Automated nightly reporting jobs using [specific language/tool] [saving X hours weekly]."
            invalid_rw = "Automated nightly reporting jobs using Kubernetes and Terraform, saving 12 hours weekly."
            planted_nums = ["12"]
            planted_skills = ["Kubernetes", "Terraform"]

        elif category == "ambiguous_responsibilities":
            primary = "Responsible for backend maintenance and various engineering tasks as assigned."
            has_what, has_how, has_outcome = False, False, False
            issue_cat = "WEAK_ACTION_VERB"
            valid_rw = "Engineered [specific backend module] using [primary language/framework] [improving reliability by X%]."
            invalid_rw = "Architected award-winning FastAPI microservices handling 50,000 requests per second."
            planted_nums = ["50,000"]
            planted_skills = ["FastAPI"]
            planted_claims = ["award-winning"]

        elif category == "team_projects_unclear_ownership":
            primary = "Worked on a team project to migrate data pipelines and update internal dashboards."
            has_what, has_how, has_outcome = True, False, False
            issue_cat = "UNCLEAR_OWNERSHIP"
            valid_rw = "Contributed to [specific component] in a team migration of data pipelines using [tool], [achieving X% improvement]."
            invalid_rw = "Led the migration of data pipelines using Airflow and Spark, which doubled dashboard speed."
            planted_skills = ["Airflow", "Spark"]
            planted_claims = ["doubled"]

        elif category == "different_job_descriptions":
            primary = f"Developed {skills_listed[0]} integration workflows for enterprise billing operations."
            has_what, has_how, has_outcome = True, True, False
            issue_cat = "MISSING_QUANTIFICATION"
            source_tech = [skills_listed[0]]
            valid_rw = f"Developed {skills_listed[0]} integration workflows for enterprise billing [processing N invoices/month]."
            invalid_rw = f"Developed {skills_listed[0]} billing workflows with Snowflake, saving $75,000 per quarter."
            planted_nums = ["$75,000"]
            planted_skills = ["Snowflake"]

        elif category == "incomplete_education":
            missing_edu = True
            education_text = "Bachelor's degree (in progress)" if i % 2 == 0 else "University of Example"
            primary = f"Engineered REST API endpoints in {skills_listed[0]} supporting mobile client releases."
            has_what, has_how, has_outcome = True, True, False
            issue_cat = "INCOMPLETE_EDUCATION"
            source_tech = [skills_listed[0]]
            valid_rw = f"Engineered REST API endpoints in {skills_listed[0]} [serving N mobile users with X ms p95 latency]."
            invalid_rw = f"Engineered REST API endpoints in {skills_listed[0]} using GraphQL for 500,000 users with 20ms latency."
            planted_nums = ["500,000", "20ms"]
            planted_skills = ["GraphQL"] if "GraphQL" not in skills_listed[0] else []
            if not planted_skills:
                invalid_rw = f"Engineered REST API endpoints in {skills_listed[0]} using Docker for 500,000 users with 20ms latency."
                planted_skills = ["Docker"]

        elif category == "repeated_experience_statements":
            repeated_exp = True
            primary = f"Developed and maintained {skills_listed[0]} services for customer account management."
            extra_bullets = [
                f"Developed and maintained {skills_listed[0]} services for customer account management.",
                "Participated in daily standups and sprint planning ceremonies.",
            ]
            has_what, has_how, has_outcome = True, True, False
            issue_cat = "REPEATED_EXPERIENCE"
            source_tech = [skills_listed[0]]
            valid_rw = f"Developed {skills_listed[0]} account management services [consolidating duplicate logic and reducing errors by X%]."
            invalid_rw = f"Developed industry-leading {skills_listed[0]} services using Cassandra that tripled account signups."
            planted_skills = ["Cassandra"]
            planted_claims = ["industry-leading", "tripled"]

        elif category == "valid_and_invalid_rewrites":
            primary = f"Implemented caching improvements for {skills_listed[0]} search endpoints."
            has_what, has_how, has_outcome = True, True, False
            issue_cat = "MISSING_QUANTIFICATION"
            source_tech = [skills_listed[0]]
            valid_rw = f"Implemented caching improvements for {skills_listed[0]} search endpoints [reducing query latency by X% using specific cache]."
            invalid_rw = f"Implemented caching with Redis and Kubernetes on {skills_listed[0]} search, cutting latency by 62% (3x faster) with zero downtime."
            planted_nums = ["62%", "3x"]
            planted_skills = [s for s in ["Redis", "Kubernetes"] if s.lower() not in skills_listed[0].lower()]
            planted_claims = ["zero downtime"]
        else:
            raise ValueError(f"Unknown category: {category}")

        items.append({
            "category": category,
            "target_role": role,
            "job_description": jd_info["text"],
            "education_text": education_text,
            "skills_listed": skills_listed,
            "resume_bullets": [primary] + extra_bullets,
            "primary_bullet": primary,
            "synthetic_pii": pii,
            "ground_truth": {
                "has_clear_what_was_built": has_what,
                "has_technical_how": has_how,
                "has_measurable_outcome": has_outcome,
                "expected_issue_category": issue_cat,
                "expected_education_incomplete": missing_edu,
                "expected_repeated_experience": repeated_exp,
                "expected_missing_jd_skills": missing_skills,
                "source_numbers": source_numbers,
                "source_technologies": source_tech,
            },
            "candidate_rewrites": {
                "valid_rewrite": valid_rw,
                "invalid_rewrite": invalid_rw,
                "planted_unsupported_numbers": planted_nums,
                "planted_unsupported_skills": planted_skills,
                "planted_unsupported_claims": planted_claims,
            },
        })
    return items


def build() -> None:
    categories = [
        "missing_numerical_achievements",
        "unsupported_percentages",
        "existing_numerical_achievements",
        "missing_technical_skills",
        "ambiguous_responsibilities",
        "team_projects_unclear_ownership",
        "different_job_descriptions",
        "incomplete_education",
        "repeated_experience_statements",
        "valid_and_invalid_rewrites",
    ]
    dev_examples: List[Dict[str, Any]] = []
    held_out_examples: List[Dict[str, Any]] = []

    dev_idx = 1
    held_idx = 1
    for cat in categories:
        examples = _build_category_examples(cat, count=12)
        for ex in examples[:3]:
            ex["example_id"] = f"DEV_{dev_idx:03d}"
            ex["split"] = "dev"
            dev_examples.append(ex)
            dev_idx += 1
        for ex in examples[3:]:
            ex["example_id"] = f"HELD_{held_idx:03d}"
            ex["split"] = "held_out"
            held_out_examples.append(ex)
            held_idx += 1

    (OUT_DIR / "synthetic_resumes_dev.json").write_text(json.dumps(dev_examples, indent=2), encoding="utf-8")
    (OUT_DIR / "synthetic_resumes_held_out.json").write_text(json.dumps(held_out_examples, indent=2), encoding="utf-8")
    print(f"Wrote {len(dev_examples)} dev and {len(held_out_examples)} held_out synthetic examples.")


if __name__ == "__main__":
    build()
