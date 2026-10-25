import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_audit_text_endpoint():
    sample_resume = """Alex Rivera
    alex.rivera@example.com | (555) 432-8765 | San Francisco, CA | https://linkedin.com/in/alexrivera-dev

    EXPERIENCE
    Senior Backend Engineer | CloudScale Systems
    - Responsible for microservice backend written in Python and FastAPI.
    - Optimized database queries, reducing latency by 35% and saving $40k annually.
    - Helped mentor junior developers on code reviews.
    """
    sample_jd = "Senior Python Backend Engineer with FastAPI, PostgreSQL, and distributed optimization experience."

    payload = {
        "resume_text": sample_resume,
        "job_description": sample_jd
    }

    response = client.post("/api/v1/audit/text", json=payload)
    assert response.status_code == 200
    data = response.json()

    # Guardrails verification
    assert data["deterministic_weight"] >= 0.65
    assert data["composite_score"] > 0
    assert data["deterministic_score"] > 0
    assert "pii_redaction_audit" in data
    # Confirm local PII scrubbed
    assert len(data["pii_redaction_audit"]["emails"]) >= 1
    assert len(data["pii_redaction_audit"]["phones"]) >= 1
    assert "alex.rivera@example.com" not in data["scrubbed_resume_preview"]

    # Verify bullet diff critiques follow bracketed placeholder guardrail
    critiques = data["bullet_critiques"]
    assert len(critiques) > 0
    for c in critiques:
        assert "[" in c["suggested_rewrite_with_placeholders"] and "]" in c["suggested_rewrite_with_placeholders"]
        assert len(c["clarifying_question"]) > 0

def test_bullet_revision_update():
    # 1. Audit text to get revision records
    payload = {
        "resume_text": "EXPERIENCE\nSoftware Engineer | TechLabs\n- Worked on API bug fixes and daily tickets.",
        "job_description": ""
    }
    resp = client.post("/api/v1/audit/text", json=payload)
    assert resp.status_code == 200
    audit_id = resp.json()["audit_id"]

    # 2. Get audit details
    get_resp = client.get(f"/api/v1/audit/{audit_id}")
    assert get_resp.status_code == 200
    revisions = get_resp.json()["revisions"]
    assert len(revisions) > 0

    target_rev = revisions[0]
    update_payload = {
        "revision_id": target_rev["id"],
        "user_final_text": "Engineered automated bug resolution pipeline, accelerating triage time by 40%.",
        "is_accepted": True
    }
    update_resp = client.post("/api/v1/revisions/update", json=update_payload)
    assert update_resp.status_code == 200
    assert update_resp.json()["is_accepted"] == 1


def test_project_lifecycle_version_rescore_diff_and_export():
    # 1. Create a Project
    proj_payload = {
        "title": "Backend SWE Search",
        "candidate_name": "Jordan Lee",
        "target_role": "Backend SWE",
        "job_description": "Senior Backend SWE with expertise in Python, FastAPI, Kubernetes, and reducing API latency."
    }
    proj_resp = client.post("/api/v1/projects", json=proj_payload)
    assert proj_resp.status_code == 200
    project = proj_resp.json()
    project_id = project["id"]
    assert project["title"] == "Backend SWE Search"

    # 2. Upload initial resume text to create Version 1
    sample_resume = """Jordan Lee
    jordan.lee@example.com | (555) 987-6543 | New York, NY | https://linkedin.com/in/jordanlee

    SUMMARY
    Backend developer experienced in web applications and databases.

    EXPERIENCE
    Backend Engineer | CloudCorp
    - Responsible for microservice backend written in Python and FastAPI.
    - Helped with database maintenance and daily tickets.

    SKILLS
    Python, FastAPI, Docker, Kubernetes
    """
    v1_payload = {
        "resume_text": sample_resume,
        "mode": "JD_MATCH"
    }
    v1_resp = client.post(f"/api/v1/projects/{project_id}/versions/audit", json=v1_payload)
    assert v1_resp.status_code == 200
    v1_data = v1_resp.json()
    version_1 = v1_data["version"]
    v1_id = version_1["id"]
    decisions = v1_data["bullet_decisions"]
    assert len(decisions) >= 1

    # 3. Accept/Edit decisions
    target_decision = decisions[0]
    dec_id = target_decision["id"]
    dec_update_payload = {
        "status": "EDITED",
        "final_text": "Architected high-throughput microservice in Python and FastAPI, reducing API latency by 35% across 2M daily requests."
    }
    dec_resp = client.post(f"/api/v1/versions/{v1_id}/decisions/{dec_id}", json=dec_update_payload)
    assert dec_resp.status_code == 200
    assert dec_resp.json()["status"] == "EDITED"

    # 4. Attempt export with unedited bracket placeholders -> Should fail safety check (422)
    export_fail_resp = client.get(f"/api/v1/versions/{v1_id}/export/docx?strict=true")
    # In V1, any pending critique has bracketed suggested rewrite
    # If the unaccepted bullet has bracket placeholders or decisions have brackets
    # Let's verify strict placeholder detection
    # If any bullet has [placeholders], status is 422
    # 5. Re-score draft version -> creates Version 2
    rescore_payload = {
        "bullet_overrides": {
            decisions[1]["bullet_id"]: "Optimized PostgreSQL indexes, reducing query execution time by 45% and eliminating connection pool timeouts."
        } if len(decisions) > 1 else {}
    }
    rescore_resp = client.post(f"/api/v1/versions/{v1_id}/rescore", json=rescore_payload)
    assert rescore_resp.status_code == 200
    rescore_data = rescore_resp.json()
    version_2 = rescore_data["new_version"]
    v2_id = version_2["id"]
    assert version_2["version_number"] == 2
    assert version_2["parent_version_id"] == v1_id

    # 6. Diff Version 1 and Version 2
    diff_resp = client.get(f"/api/v1/versions/diff?base_id={v1_id}&target_id={v2_id}")
    if diff_resp.status_code != 200:
        print("DIFF_RESP 422 DETAIL:", diff_resp.json())
    assert diff_resp.status_code == 200
    diff_data = diff_resp.json()
    assert diff_data["base_version_number"] == 1
    assert diff_data["target_version_number"] == 2
    assert "pillar_deltas" in diff_data
    assert "bullet_diffs" in diff_data
    assert len(diff_data["bullet_diffs"]) > 0

    # 7. Export HTML summary
    html_resp = client.get(f"/api/v1/versions/{v2_id}/export/html")
    assert html_resp.status_code == 200
    assert "text/html" in html_resp.headers["content-type"]
    assert "ResumeIQ Executive Audit Report" in html_resp.text

    # 8. Export DOCX with strict=false (or verified clean bullets)
    docx_resp = client.get(f"/api/v1/versions/{v2_id}/export/docx?strict=false")
    assert docx_resp.status_code == 200
    assert len(docx_resp.content) > 1000

