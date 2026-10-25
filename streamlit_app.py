import streamlit as st
import json
import re
import requests
from typing import Dict, Any, List

st.set_page_config(
    page_title="ResumeIQ — AI Resume Auditor",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom High-End Styling
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', sans-serif;
    }
    
    .stApp {
        background-color: #0b0f17;
        color: #e6edf3;
    }

    .main-header {
        background: linear-gradient(135deg, #131b2e 0%, #0b1120 100%);
        padding: 24px;
        border-radius: 16px;
        border: 1px solid rgba(255, 255, 255, 0.08);
        margin-bottom: 24px;
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.45);
    }
    
    .badge-guardrail {
        display: inline-block;
        padding: 4px 12px;
        background: rgba(56, 189, 248, 0.12);
        color: #38bdf8;
        border: 1px solid rgba(56, 189, 248, 0.3);
        border-radius: 9999px;
        font-size: 12px;
        font-weight: 600;
        margin-right: 8px;
    }

    .score-card {
        background: #111827;
        border: 1px solid #1f2937;
        border-radius: 14px;
        padding: 20px;
        text-align: center;
        transition: transform 0.2s ease, border-color 0.2s ease;
    }
    .score-card:hover {
        border-color: #3b82f6;
        transform: translateY(-2px);
    }
    .score-big {
        font-size: 42px;
        font-weight: 800;
        background: linear-gradient(135deg, #60a5fa, #a855f7);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }
    .score-subtitle {
        font-size: 13px;
        color: #9ca3af;
        margin-top: 4px;
    }

    .diff-card {
        background: #111827;
        border: 1px solid #1f2937;
        border-radius: 12px;
        padding: 18px;
        margin-bottom: 18px;
    }
    .diff-original {
        background: rgba(239, 68, 68, 0.08);
        border-left: 3px solid #ef4444;
        padding: 12px;
        border-radius: 6px;
        margin-bottom: 12px;
        font-size: 14px;
    }
    .diff-suggested {
        background: rgba(34, 197, 94, 0.08);
        border-left: 3px solid #22c55e;
        padding: 12px;
        border-radius: 6px;
        margin-bottom: 12px;
        font-size: 14px;
    }
    .diff-suggested mark {
        background-color: rgba(234, 179, 8, 0.25);
        color: #fde047;
        font-family: 'JetBrains Mono', monospace;
        font-weight: 600;
        padding: 2px 6px;
        border-radius: 4px;
    }
    .clarifying-question {
        background: rgba(168, 85, 247, 0.1);
        border-left: 3px solid #a855f7;
        padding: 10px 14px;
        border-radius: 6px;
        font-size: 13px;
        color: #d8b4fe;
    }
    .tag-strong {
        background: rgba(34, 197, 94, 0.15);
        color: #4ade80;
        border: 1px solid rgba(34, 197, 94, 0.3);
        padding: 3px 10px;
        border-radius: 6px;
        font-size: 12px;
        display: inline-block;
        margin: 3px;
    }
    .tag-unproven {
        background: rgba(234, 179, 8, 0.15);
        color: #facc15;
        border: 1px solid rgba(234, 179, 8, 0.3);
        padding: 3px 10px;
        border-radius: 6px;
        font-size: 12px;
        display: inline-block;
        margin: 3px;
    }
    .tag-missing {
        background: rgba(239, 68, 68, 0.15);
        color: #f87171;
        border: 1px solid rgba(239, 68, 68, 0.3);
        padding: 3px 10px;
        border-radius: 6px;
        font-size: 12px;
        display: inline-block;
        margin: 3px;
    }
</style>
""", unsafe_allow_html=True)

# App Header
st.markdown("""
<div class="main-header">
    <div style="display: flex; align-items: center; justify-content: space-between;">
        <div>
            <h1 style="margin: 0; font-size: 28px; font-weight: 800; letter-spacing: -0.5px;">
                🎯 ResumeIQ <span style="font-size: 16px; font-weight: 500; color: #94a3b8;">— AI Resume Auditor & Optimizer</span>
            </h1>
            <p style="margin: 6px 0 0 0; color: #94a3b8; font-size: 14px;">
                Strict Zero Hallucination • 70% Deterministic Rubric • Two-Tier Job Matching • Local PII Sanitization
            </p>
        </div>
        <div>
            <span class="badge-guardrail">🛡️ Audit, Never Fabricate</span>
            <span class="badge-guardrail">🔒 100% Local PII Scrub</span>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

# Sidebar
with st.sidebar:
    st.markdown("### ⚙️ Operating Mode")
    mode_selection = st.selectbox(
        "Analysis Mode",
        ["TARGET_ROLE", "JD_MATCH", "GENERAL"],
        key="legacy_mode_select",
        help="Target Role: Benchmark against predefined archetypes. JD Match: Compare directly to a pasted Job Description."
    )

    selected_role = None
    if mode_selection == "TARGET_ROLE":
        selected_role = st.selectbox(
            "Select Benchmark Role",
            ["Backend SWE", "Data Scientist / AI-ML Engineer", "Frontend SWE", "Data Analyst"],
            key="legacy_role_select"
        )

    st.markdown("---")
    st.markdown("### 🛡️ Safety Guardrails")
    st.info(
        "**1. Audit, Never Fabricate:** Anti-Hallucination Guard intercepts ungrounded metrics and wraps them as `[VERIFY: ...]`.\n\n"
        "**2. Bracketed Placeholders:** All suggestions strictly require candidate verification (`[latency reduced by X%]`).\n\n"
        "**3. 70% Deterministic Engine:** Mathematical NLP rules, POS verb analysis, and cross-section skill proof."
    )
    api_url = st.text_input("Backend API URL", value="http://127.0.0.1:8000")
    use_sample = st.button("Load Sample Backend Resume")

# Sample Resume Data
sample_resume_text = """Alex Rivera
alex.rivera@example.com | (555) 432-8765 | San Francisco, CA | https://linkedin.com/in/alexrivera-dev

SUMMARY
Staff Backend Engineer with 7+ years of experience architecting distributed microservices and database systems.

WORK EXPERIENCE
Senior Backend Engineer | CloudScale Systems (2022 - Present)
- Responsible for microservice backend written in Python and FastAPI.
- Optimized PostgreSQL database queries, reducing p99 latency by 45% and saving $40,000 annually.
- Automated Kubernetes deployment pipelines and Docker container orchestration.
- Helped mentor junior developers on code reviews.

Software Developer | DataStream Corp (2020 - 2022)
- Built internal analytics dashboards using PostgreSQL and Redis.
- Tasked with bug fixes and maintaining legacy Django services.
- Participated in weekly sprint planning and standups.

SKILLS
Python, FastAPI, PostgreSQL, Redis, Kubernetes, Docker, Go, Kafka, Cassandra"""

sample_jd_text = """Role: Senior Backend Infrastructure Engineer
Requirements:
- 4+ years of professional backend engineering experience with Python and high-performance microservices.
- Demonstrated experience optimizing high-throughput APIs, reducing p99 latency by measurable percentages.
- Hands-on expertise with Kubernetes, Docker, PostgreSQL, and Redis caching.
- Preferred: Experience with Kafka streaming and distributed NoSQL databases."""

# Layout
col_left, col_right = st.columns(2)

with col_left:
    st.markdown("#### 📄 Candidate Resume")
    input_method = st.radio("Input Method", ["Paste Text", "Upload File (PDF/DOCX)"], horizontal=True)
    uploaded_file = None
    resume_text = ""

    if input_method == "Paste Text":
        resume_text = st.text_area(
            "Resume Text (PII will be automatically scrubbed locally):",
            value=sample_resume_text if use_sample else "",
            height=320,
            placeholder="Paste raw resume text here..."
        )
    else:
        uploaded_file = st.file_uploader("Upload PDF or DOCX file", type=["pdf", "docx", "txt"])

with col_right:
    st.markdown("#### 🎯 Target Job Description")
    jd_input = st.text_area(
        "Job Description (Used for Tier 1 Exact and Tier 2 Semantic Alignment):",
        value=sample_jd_text if (use_sample or mode_selection == "JD_MATCH") else "",
        height=355,
        placeholder="Paste target job requirements and responsibilities..."
    )

audit_clicked = st.button("🚀 Run Comprehensive Audit", type="primary", use_container_width=True)

if audit_clicked:
    with st.spinner("Scrubbing PII locally, running deterministic NLP, and evaluating XYZ rubric..."):
        try:
            if uploaded_file:
                files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
                data = {
                    "mode": mode_selection,
                    "target_role": selected_role or "",
                    "job_description": jd_input or ""
                }
                resp = requests.post(f"{api_url}/api/v1/audit/upload", files=files, data=data)
            else:
                if not resume_text.strip():
                    st.error("Please provide resume text or upload a document.")
                    st.stop()
                resp = requests.post(
                    f"{api_url}/api/v1/audit/text",
                    json={
                        "resume_text": resume_text,
                        "mode": mode_selection,
                        "target_role": selected_role,
                        "job_description": jd_input
                    }
                )

            if resp.status_code != 200:
                st.error(f"API Error ({resp.status_code}): {resp.text}")
                st.stop()

            res = resp.json()
            st.session_state["audit_result"] = res
            st.success("✅ Audit completed successfully!")

        except Exception as e:
            st.error(f"Connection Error: {str(e)}")

# Display Results
if "audit_result" in st.session_state:
    data = st.session_state["audit_result"]
    st.markdown("---")

    # 1. Local PII Scrubbing Banner
    pii = data.get("pii_redaction_audit", {})
    total_pii = sum(len(v) for v in pii.values())
    if total_pii > 0:
        st.markdown(f"""
        <div style="background: rgba(239, 68, 68, 0.1); border: 1px solid rgba(239, 68, 68, 0.3); border-radius: 8px; padding: 12px; margin-bottom: 20px;">
            <strong style="color: #f87171;">🔒 Local PII Guardrail Active:</strong>
            Scrubbed <b>{len(pii.get('emails', []))}</b> email(s), <b>{len(pii.get('phones', []))}</b> phone number(s), 
            <b>{len(pii.get('urls', []))}</b> link(s), and <b>{len(pii.get('addresses', []))}</b> address(es) locally before processing.
        </div>
        """, unsafe_allow_html=True)

    # 2. Executive Scorecards
    s1, s2, s3, s4 = st.columns(4)
    with s1:
        st.markdown(f"""
        <div class="score-card">
            <div class="score-big">{data['composite_score']}</div>
            <div style="font-weight: 700; color: #f1f5f9; margin-top: 4px;">Composite IQ Score</div>
            <div class="score-subtitle">70% Deterministic / 30% LLM</div>
        </div>
        """, unsafe_allow_html=True)
    with s2:
        st.markdown(f"""
        <div class="score-card">
            <div class="score-big" style="background: linear-gradient(135deg, #38bdf8, #818cf8); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">
                {data['deterministic_score']}
            </div>
            <div style="font-weight: 700; color: #f1f5f9; margin-top: 4px;">Deterministic Score (70%)</div>
            <div class="score-subtitle">NLP Verbs, Proof & Metrics</div>
        </div>
        """, unsafe_allow_html=True)
    with s3:
        st.markdown(f"""
        <div class="score-card">
            <div class="score-big" style="background: linear-gradient(135deg, #a855f7, #ec4899); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">
                {data['llm_rubric_score']}
            </div>
            <div style="font-weight: 700; color: #f1f5f9; margin-top: 4px;">XYZ Rubric Score (30%)</div>
            <div class="score-subtitle">Google Accomplishment Formula</div>
        </div>
        """, unsafe_allow_html=True)
    with s4:
        s_matrix = data.get("skill_match_matrix", {})
        align_score = s_matrix.get("overall_alignment_score", 0.0)
        st.markdown(f"""
        <div class="score-card">
            <div class="score-big" style="background: linear-gradient(135deg, #34d399, #10b981); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">
                {align_score}%
            </div>
            <div style="font-weight: 700; color: #f1f5f9; margin-top: 4px;">Target Role Alignment</div>
            <div class="score-subtitle">{s_matrix.get('target_role_or_title', 'General')}</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # Tabs
    t1, t2, t3, t4 = st.tabs([
        "⚡ Side-by-Side Diff Cards",
        "🎯 Two-Tier Skill Match Matrix",
        "📊 100-Point Transparent Rubric",
        "📥 Export Report"
    ])

    with t1:
        st.markdown("### ⚡ Side-by-Side Bullet Diff Cards")
        st.caption("Suggested rewrites strictly use `[bracketed placeholders]` and candidate clarifying questions. Anti-Hallucination Guard active.")

        critiques = data.get("bullet_critiques", [])
        if not critiques:
            st.info("No bullet critiques generated.")

        for idx, item in enumerate(critiques):
            orig = item["original_text"]
            rewrite = item["suggested_rewrite_with_placeholders"]
            question = item.get("clarifying_question", "")
            explanation = item.get("auditor_explanation", "")

            # Highlight bracketed placeholders
            highlighted = re.sub(r'(\[[^\]]+\])', r'<mark>\1</mark>', rewrite)

            st.markdown(f"""
            <div class="diff-card">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                    <span style="font-weight: 700; font-size: 15px; color: #e2e8f0;">Bullet #{idx + 1} [{item.get('severity', 'HIGH_IMPACT')}]</span>
                    <span style="font-size: 13px; color: #94a3b8;"><b>Category:</b> {item.get('issue_category', '')}</span>
                </div>
                <div class="diff-original">
                    <span style="color: #ef4444; font-weight: 700; font-size: 12px;">ORIGINAL BULLET:</span><br>
                    {orig}
                </div>
                <div class="diff-suggested">
                    <span style="color: #22c55e; font-weight: 700; font-size: 12px;">SUGGESTED REWRITE (BRACKETED PLACEHOLDERS):</span><br>
                    {highlighted}
                </div>
                <div class="clarifying-question">
                    <b>❓ Clarifying Question:</b> {question}
                </div>
            </div>
            """, unsafe_allow_html=True)

    with t2:
        st.markdown("### 🎯 Two-Tier Skill Match Matrix")
        matrix = data.get("skill_match_matrix", {})

        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown("#### ✅ Strong Matches (Proven in Bullets)")
            strong_list = matrix.get("strong_matches", [])
            if strong_list:
                for s in strong_list:
                    st.markdown(f"<span class='tag-strong'>{s['skill_name']} ({s['match_tier']})</span>", unsafe_allow_html=True)
            else:
                st.write("None detected.")

        with c2:
            st.markdown("#### ⚠️ Unproven Matches (Skills List Only)")
            unproven_list = matrix.get("unproven_matches", [])
            if unproven_list:
                for s in unproven_list:
                    st.markdown(f"<span class='tag-unproven'>{s['skill_name']}</span>", unsafe_allow_html=True)
                    if s.get("recommendation"):
                        st.caption(f"💡 {s['recommendation']}")
            else:
                st.write("None detected.")

        with c3:
            st.markdown("#### ❌ Missing Target Competencies")
            missing_list = matrix.get("missing_skills", [])
            if missing_list:
                for s in missing_list:
                    st.markdown(f"<span class='tag-missing'>{s['skill_name']}</span>", unsafe_allow_html=True)
                    if s.get("recommendation"):
                        st.caption(f"🛡️ {s['recommendation']}")
            else:
                st.write("None detected.")

        st.markdown("---")
        recs = matrix.get("actionable_recommendations", [])
        if recs:
            st.markdown("#### 💡 Actionable Recommendations")
            for r in recs:
                st.write(f"- {r}")

    with t3:
        st.markdown("### 📊 100-Point Transparent Rubric Breakdown")
        sub_scores = data.get("sub_scores", [])
        for sub in sub_scores:
            col_a, col_b = st.columns([1, 2])
            with col_a:
                st.markdown(f"**{sub['category_name']}**")
                st.progress(sub["earned_points"] / sub["max_points"])
                st.write(f"Earned: **{sub['earned_points']} / {sub['max_points']} pts**")
            with col_b:
                ledger = sub.get("deductions_ledger", [])
                if ledger:
                    for d in ledger:
                        st.caption(f"• {d}")
                else:
                    st.caption("✅ Full points awarded.")
            st.markdown("---")

    with t4:
        st.markdown("### 📥 Export Optimized Word Document & ATS Resume")
        audit_id = data.get("audit_id")
        resume_id = data.get("resume_id")

        c_exp1, c_exp2 = st.columns(2)
        with c_exp1:
            st.markdown("#### 📄 Executive Audit Report (DOCX)")
            st.caption("Word document containing complete 6-pillar breakdown, deductions ledger, and side-by-side diff recommendations.")
            if audit_id:
                export_url = f"{api_url}/api/v1/export/docx/{audit_id}"
                st.link_button("📄 Download Audit Report (.docx)", export_url, type="primary", use_container_width=True)

        with c_exp2:
            st.markdown("#### 🎯 Clean ATS-Friendly Resume")
            st.caption("Single-column, 1-inch margins, standard fonts, and approved bullet revisions.")
            # If project/version exists or fallback
            st.info("ℹ️ Guardrail Active: Exports are automatically validated for unedited bracket placeholders `[...]` to guarantee safety.")
