import json
import requests
from app.ingestion.parser import DocumentParser

# 1. Parse PDF Fixture
with open('tests/fixtures/sample_student_resume.pdf', 'rb') as f:
    pdf_bytes = f.read()

text, warnings, _ = DocumentParser.parse_document(pdf_bytes, 'sample_student_resume.pdf')
print(f"Extracted Text Length: {len(text)} characters")
print(f"Layout Warnings: {warnings}")

# 2. Create Project
proj_payload = {
    "title": "AI/ML Graduate Search",
    "candidate_name": "Samir Patel",
    "target_role": "Data Scientist / AI-ML Engineer",
    "job_description": "AI/ML Engineer specializing in deep learning, PyTorch, computer vision, and LLM systems."
}
proj_res = requests.post("http://127.0.0.1:8000/api/v1/projects", json=proj_payload)
project = proj_res.json()
project_id = project["id"]
print(f"Project Created - ID: {project_id}, Title: {project['title']}")

# 3. Audit Version 1
audit_payload = {
    "resume_text": text,
    "mode": "TARGET_ROLE",
    "target_role": "Data Scientist / AI-ML Engineer"
}
v_res = requests.post(f"http://127.0.0.1:8000/api/v1/projects/{project_id}/versions/audit", json=audit_payload)
v1_data = v_res.json()
v1 = v1_data["version"]
v1_id = v1["id"]
audit = v1_data["audit"]
decisions = v1_data["bullet_decisions"]

print(f"\n--- VERSION 1 AUDIT RESULTS ---")
print(f"Version ID: {v1_id}")
print(f"Composite IQ Score: {v1['composite_score']} / 100")
det_pct = int(round(audit.get("deterministic_weight", 0.75) * 100))
llm_pct = int(round(audit.get("llm_weight", 0.25) * 100))
print(f"Deterministic Score ({det_pct}%): {audit['deterministic_score']}")
print(f"LLM Rubric Score ({llm_pct}%): {audit['llm_rubric_score']}")

print("\n6-Pillar Score Breakdown:")
for p in audit["sub_scores"]:
    print(f"  * {p['category_name']}: {p['earned_points']} / {p['max_points']} pts")
    if p.get("deductions_ledger"):
        for d in p["deductions_ledger"]:
            safe_d = d.encode('ascii', 'replace').decode('ascii')
            print(f"      deduction: {safe_d}")

matrix = audit.get("skill_match_matrix", {})
print(f"\nTarget Role Alignment: {matrix.get('overall_alignment_score')}%")
print(f"Proven Skills: {[s['skill_name'] for s in matrix.get('strong_matches', [])]}")
print(f"Unproven Skills: {[s['skill_name'] for s in matrix.get('unproven_matches', [])]}")
print(f"Missing Skills: {[s['skill_name'] for s in matrix.get('missing_skills', [])]}")

# 4. Approve Edit on a Project Bullet
target_dec = decisions[0]
target_dec_id = target_dec["id"]
print(f"\nTarget Flagged Bullet: {target_dec['original_text']}")
print(f"Suggested Rewrite: {target_dec['suggested_rewrite']}")
print(f"Clarifying Question: {target_dec['clarifying_question']}")

revised_bullet_text = (
    "Engineered high-performance computer vision pipeline using YOLOv8 and TensorRT, "
    "achieving 94.2% mAP latency reduction across 12,000 test images."
)
edit_res = requests.post(
    f"http://127.0.0.1:8000/api/v1/versions/{v1_id}/decisions/{target_dec_id}",
    json={"status": "EDITED", "final_text": revised_bullet_text}
)
print(f"Decision Status Updated: {edit_res.json()['status']}")

# 5. Re-score to Version 2
rescore_res = requests.post(f"http://127.0.0.1:8000/api/v1/versions/{v1_id}/rescore", json={})
v2_data = rescore_res.json()
v2 = v2_data["new_version"]
v2_id = v2["id"]
improvement = v2_data["score_improvement"]
print(f"\n--- VERSION 2 RE-SCORE RESULTS ---")
print(f"Version ID: {v2_id} (Parent: {v2['parent_version_id']})")
print(f"New Composite IQ Score: {v2['composite_score']} / 100")
print(f"Score Improvement: +{improvement} pts")

# 6. Diff Version 1 and Version 2
diff_res = requests.get(f"http://127.0.0.1:8000/api/v1/versions/diff?base_id={v1_id}&target_id={v2_id}")
diff = diff_res.json()
print(f"\n--- VERSION DIFF BREAKDOWN ---")
print(f"Overall Delta: +{diff['overall_score_delta']} pts")
print(f"Pillar Deltas:")
for pd in diff["pillar_deltas"]:
    print(f"  • {pd['pillar_name']}: {pd['base_score']} -> {pd['target_score']} (Delta: {pd['delta']})")

print(f"Resolved Critiques: {diff['resolved_critiques_count']}")
modified_bullets = [b for b in diff["bullet_diffs"] if b["has_changes"]]
print(f"Modified Bullets Count: {len(modified_bullets)}")
for mb in modified_bullets:
    print(f"  Original: {mb['original_text']}")
    print(f"  Revised:  {mb['revised_text']}")

# 7. Test Export DOCX
export_res = requests.get(f"http://127.0.0.1:8000/api/v1/versions/{v2_id}/export/docx?strict=false")
print(f"\nDOCX Export Status: {export_res.status_code}, Bytes: {len(export_res.content)}")
