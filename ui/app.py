import os
import sys
from pathlib import Path

# Ensure project root is first in sys.path so 'import app.*' always resolves to the root 'app' package
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
# If the ui directory was prepended by streamlit, move project root before it
if sys.path and sys.path[0] != str(PROJECT_ROOT):
    if str(PROJECT_ROOT) in sys.path:
        sys.path.remove(str(PROJECT_ROOT))
    sys.path.insert(0, str(PROJECT_ROOT))

import json
import re
import requests
from typing import Dict, Any, List, Optional
import streamlit as st

st.set_page_config(
    page_title="ResumeIQ — AI Resume Auditor & Optimizer",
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
        margin-bottom: 10px;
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
    .status-badge-accepted {
        background: rgba(34, 197, 94, 0.2);
        color: #4ade80;
        border: 1px solid #22c55e;
        padding: 2px 8px;
        border-radius: 4px;
        font-size: 11px;
        font-weight: 700;
    }
    .status-badge-pending {
        background: rgba(234, 179, 8, 0.2);
        color: #facc15;
        border: 1px solid #eab308;
        padding: 2px 8px;
        border-radius: 4px;
        font-size: 11px;
        font-weight: 700;
    }
    .status-badge-rejected {
        background: rgba(239, 68, 68, 0.2);
        color: #f87171;
        border: 1px solid #ef4444;
        padding: 2px 8px;
        border-radius: 4px;
        font-size: 11px;
        font-weight: 700;
    }
    .word-diff-add {
        background: rgba(34, 197, 94, 0.25);
        color: #4ade80;
        padding: 1px 4px;
        border-radius: 3px;
    }
    .word-diff-del {
        background: rgba(239, 68, 68, 0.25);
        color: #f87171;
        text-decoration: line-through;
        padding: 1px 4px;
        border-radius: 3px;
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
                Strict Zero Hallucination • 6-Pillar Deterministic Rubric • Two-Tier Job Matching • Local PII Sanitization
            </p>
        </div>
        <div>
            <span class="badge-guardrail">🛡️ Audit, Never Fabricate</span>
            <span class="badge-guardrail">🔒 100% Local PII Scrub</span>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

# Session State Initialization
if "project_id" not in st.session_state:
    st.session_state["project_id"] = None
if "current_version" not in st.session_state:
    st.session_state["current_version"] = None
if "audit_data" not in st.session_state:
    st.session_state["audit_data"] = None
if "bullet_decisions" not in st.session_state:
    st.session_state["bullet_decisions"] = {}

# Sidebar Configuration
with st.sidebar:
    st.markdown("### ⚙️ Operating Mode")
    mode_display = st.selectbox(
        "Analysis Mode",
        ["Custom Job Description Match", "Target Role Benchmark", "General Review"],
        key="sidebar_analysis_mode",
        help="Custom JD: Matches hard & semantic skills against a target posting. Target Role: Benchmarks against core engineering profiles. General: Cross-section proof & impact analysis."
    )
    mode_map = {
        "Custom Job Description Match": "JD_MATCH",
        "Target Role Benchmark": "TARGET_ROLE",
        "General Review": "GENERAL"
    }
    selected_mode = mode_map[mode_display]

    selected_role = None
    if selected_mode == "TARGET_ROLE":
        selected_role = st.selectbox(
            "Select Benchmark Role",
            ["Data Scientist / AI-ML Engineer", "AI/ML Engineer", "Backend SWE", "Frontend SWE", "Data Analyst"],
            key="sidebar_benchmark_role"
        )
        if selected_role == "AI/ML Engineer":
            selected_role = "Data Scientist / AI-ML Engineer"

    st.markdown("---")
    st.markdown("### 🛡️ Core Product Guardrails")
    st.info(
        "**1. Audit, Never Fabricate:** Anti-Hallucination Guard checks every suggested bullet against source facts.\n\n"
        "**2. Bracketed Placeholders:** Suggestions use `[brackets]` with clarifying questions for honest metrics.\n\n"
        "**3. ≥65% Deterministic Scoring:** Mathematical NLP, POS verbs, and exact skill verification."
    )
    api_url = st.text_input("Backend API URL", value="http://127.0.0.1:8000")

    # Live Backend Connectivity Badge
    try:
        health_resp = requests.get(f"{api_url}/health", timeout=2)
        if health_resp.status_code == 200:
            st.markdown(
                '<div style="background: rgba(34, 197, 94, 0.15); border: 1px solid rgba(34, 197, 94, 0.4); '
                'border-radius: 8px; padding: 8px 12px; margin-bottom: 12px; font-size: 13px; color: #4ade80;">'
                '● <b>Backend Connected</b>: FastAPI (v2.0.0)</div>',
                unsafe_allow_html=True
            )
        else:
            st.markdown(
                f'<div style="background: rgba(234, 179, 8, 0.15); border: 1px solid rgba(234, 179, 8, 0.4); '
                f'border-radius: 8px; padding: 8px 12px; margin-bottom: 12px; font-size: 13px; color: #facc15;">'
                f'⚠️ Status {health_resp.status_code}</div>',
                unsafe_allow_html=True
            )
    except Exception:
        st.markdown(
            '<div style="background: rgba(239, 68, 68, 0.15); border: 1px solid rgba(239, 68, 68, 0.4); '
            'border-radius: 8px; padding: 8px 12px; margin-bottom: 12px; font-size: 13px; color: #f87171;">'
            '❌ <b>Backend Offline</b>: Start backend on port 8000</div>',
            unsafe_allow_html=True
        )

    load_sample = st.button("Load Sample Backend Resume")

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

# 4 Main Tabs
tab1, tab2, tab3, tab4 = st.tabs([
    "1️⃣ Upload & Configure",
    "2️⃣ Diagnostic Score & Skill Matrix",
    "3️⃣ Bullet Review Workbench",
    "4️⃣ Version Comparison & Export"
])

# =============================================================================
# TAB 1: UPLOAD & CONFIGURE
# =============================================================================
with tab1:
    st.markdown("### 1️⃣ Candidate Document & Job Matching Setup")
    col_left, col_right = st.columns(2)

    with col_left:
        st.markdown("#### 📄 Resume Input")
        input_type = st.radio("Resume Format", ["Paste Raw Text", "Upload PDF/DOCX Document"], horizontal=True)
        uploaded_doc = None
        raw_input_text = ""

        if input_type == "Paste Raw Text":
            raw_input_text = st.text_area(
                "Resume Content (Local PII Scrubbing Active):",
                value=sample_resume_text if load_sample else "",
                height=300,
                placeholder="Paste your resume content here..."
            )
        else:
            uploaded_doc = st.file_uploader("Upload PDF or DOCX resume", type=["pdf", "docx", "txt"])

    with col_right:
        st.markdown("#### 🎯 Target Benchmark / Job Description")
        jd_input_text = st.text_area(
            "Target Job Description:",
            value=sample_jd_text if (load_sample or selected_mode == "JD_MATCH") else "",
            height=335,
            placeholder="Paste target job requirements and core responsibilities..."
        )

    run_audit_btn = st.button("🚀 Run Comprehensive Audit", type="primary", use_container_width=True)

    if run_audit_btn:
        with st.spinner("Scrubbing PII locally, calculating 6-pillar rubric, and evaluating XYZ checklists..."):
            try:
                # 1. Create or get Project
                proj_title = f"{selected_role or 'Candidate'} Audit"
                proj_res = requests.post(
                    f"{api_url}/api/v1/projects",
                    json={
                        "title": proj_title,
                        "candidate_name": "Alex Rivera",
                        "target_role": selected_role,
                        "job_description": jd_input_text
                    },
                    timeout=10
                )
                if proj_res.status_code == 200:
                    proj = proj_res.json()
                    st.session_state["project_id"] = proj["id"]
                else:
                    st.error("Failed to initialize project on backend.")
                    st.stop()

                # 2. Upload Document or Text to Version Audit
                project_id = st.session_state["project_id"]
                text_to_audit = raw_input_text
                if uploaded_doc:
                    # Parse document with DocumentParser (fitz for PDF / python-docx for DOCX)
                    from app.ingestion.parser import DocumentParser
                    doc_bytes = uploaded_doc.getvalue()
                    extracted_text, _, _ = DocumentParser.parse_document(doc_bytes, uploaded_doc.name)
                    text_to_audit = extracted_text

                v_res = requests.post(
                    f"{api_url}/api/v1/projects/{project_id}/versions/audit",
                    json={
                        "resume_text": text_to_audit or sample_resume_text,
                        "mode": selected_mode,
                        "target_role": selected_role,
                        "job_description": jd_input_text
                    },
                    timeout=45
                )

                if v_res.status_code == 200:
                    v_data = v_res.json()
                    st.session_state["current_version"] = v_data["version"]
                    st.session_state["audit_data"] = v_data["audit"]
                    st.session_state["bullet_decisions"] = {
                        d["id"]: d for d in v_data.get("bullet_decisions", [])
                    }
                    st.success("✅ Audit complete! Navigate to Tab 2 for diagnostic scores and Tab 3 for bullet rewrites.")
                else:
                    st.error(f"Audit failed with status {v_res.status_code}: {v_res.text}")
            except Exception as e:
                st.error(f"Connection error to backend: {e}")

    # Privacy Badge & Completeness Summary
    audit_data = st.session_state.get("audit_data")
    if audit_data:
        pii = audit_data.get("pii_redaction_audit", {})
        contact = audit_data.get("contact_completeness", {})

        st.markdown("---")
        st.markdown("#### 🔒 Local PII Guardrail Summary")
        p_col1, p_col2, p_col3, p_col4 = st.columns(4)
        with p_col1:
            st.metric("Emails Redacted", len(pii.get("emails", [])))
        with p_col2:
            st.metric("Phones Redacted", len(pii.get("phones", [])))
        with p_col3:
            st.metric("URLs Redacted", len(pii.get("urls", [])))
        with p_col4:
            st.metric("Addresses Redacted", len(pii.get("addresses", [])))

        st.caption(f"Contact completeness: Email ({'✅' if contact.get('has_email') else '❌'}), Phone ({'✅' if contact.get('has_phone') else '❌'}), LinkedIn ({'✅' if contact.get('has_linkedin') else '❌'}), Location ({'✅' if contact.get('has_location') else '❌'}).")


# =============================================================================
# TAB 2: DIAGNOSTIC SCORE & SKILL MATRIX
# =============================================================================
with tab2:
    st.markdown("### 2️⃣ Diagnostic Score & Two-Tier Skill Matrix")
    audit_data = st.session_state.get("audit_data")

    if not audit_data:
        st.info("👈 Run an audit in Tab 1 to view diagnostic scores and the skill matrix.")
    else:
        # Score Gauges & Executive Breakdown
        c_score, c_det, c_llm, c_align = st.columns(4)
        with c_score:
            st.markdown(f"""
            <div class="score-card">
                <div class="score-big">{audit_data['composite_score']}</div>
                <div style="font-weight: 700; color: #f1f5f9; margin-top: 4px;">Composite IQ Score</div>
                <div class="score-subtitle">70% Deterministic / 30% LLM</div>
            </div>
            """, unsafe_allow_html=True)
        with c_det:
            st.markdown(f"""
            <div class="score-card">
                <div class="score-big" style="background: linear-gradient(135deg, #38bdf8, #818cf8); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">
                    {audit_data['deterministic_score']}
                </div>
                <div style="font-weight: 700; color: #f1f5f9; margin-top: 4px;">Deterministic Engine (70%)</div>
                <div class="score-subtitle">NLP Verbs, Proof & Metrics</div>
            </div>
            """, unsafe_allow_html=True)
        with c_llm:
            st.markdown(f"""
            <div class="score-card">
                <div class="score-big" style="background: linear-gradient(135deg, #a855f7, #ec4899); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">
                    {audit_data['llm_rubric_score']}
                </div>
                <div style="font-weight: 700; color: #f1f5f9; margin-top: 4px;">XYZ Rubric Score (30%)</div>
                <div class="score-subtitle">Accomplishment Checklist</div>
            </div>
            """, unsafe_allow_html=True)
        with c_align:
            matrix = audit_data.get("skill_match_matrix", {})
            align_score = matrix.get("overall_alignment_score", 0.0)
            st.markdown(f"""
            <div class="score-card">
                <div class="score-big" style="background: linear-gradient(135deg, #34d399, #10b981); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">
                    {align_score}%
                </div>
                <div style="font-weight: 700; color: #f1f5f9; margin-top: 4px;">Job Match Alignment</div>
                <div class="score-subtitle">{matrix.get('target_role_or_title', 'General')}</div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)

        # 6 Sub-Scores & Itemized Deductions Ledger
        st.markdown("#### 📊 6-Pillar Transparent Rubric Breakdown")
        pillars = audit_data.get("sub_scores", [])
        for p in pillars:
            earned = p.get("earned_points", 0.0)
            max_pts = p.get("max_points", 15.0)
            ratio = min(max(earned / max_pts, 0.0), 1.0) if max_pts > 0 else 0.0
            
            p_col1, p_col2 = st.columns([1, 2])
            with p_col1:
                st.markdown(f"**{p.get('category_name')}**")
                st.progress(ratio)
                st.write(f"Earned: **{earned} / {max_pts} pts**")
            with p_col2:
                ledger = p.get("deductions_ledger", [])
                with st.expander(f"🔍 Why did I get {earned}/{max_pts} pts?", expanded=bool(ledger)):
                    if ledger:
                        for entry in ledger:
                            st.markdown(f"<span style='color: #f87171;'>•</span> {entry}", unsafe_allow_html=True)
                    else:
                        st.markdown("<span style='color: #4ade80;'>✅ Full points awarded! No deductions logged.</span>", unsafe_allow_html=True)
            st.markdown("<hr style='margin: 8px 0; border-color: rgba(255,255,255,0.06);'>", unsafe_allow_html=True)

        # Interactive Skill & JD Gap Matrix
        st.markdown("#### 🎯 Interactive Skill Verification & JD Gap Matrix")
        s1, s2, s3 = st.columns(3)
        with s1:
            st.markdown("##### ✅ Proven Skills (Demonstrated in Bullets)")
            strong = matrix.get("strong_matches", [])
            if strong:
                for s in strong:
                    tier_str = f" • {s.get('match_tier')}" if s.get('match_tier') else ""
                    st.markdown(f"<span class='tag-strong'>{s['skill_name']}{tier_str}</span>", unsafe_allow_html=True)
            else:
                st.caption("No proven skills matched in bullet text.")

        with s2:
            st.markdown("##### ⚠️ Unproven Skill Claims (Skills List Only)")
            unproven = matrix.get("unproven_matches", [])
            if unproven:
                for s in unproven:
                    st.markdown(f"<span class='tag-unproven'>{s['skill_name']}</span>", unsafe_allow_html=True)
                    if s.get("recommendation"):
                        st.caption(f"💡 {s['recommendation']}")
            else:
                st.caption("No unproven claims detected.")

        with s3:
            st.markdown("##### ❌ Missing Target Competencies")
            missing = matrix.get("missing_skills", [])
            if missing:
                for s in missing:
                    st.markdown(f"<span class='tag-missing'>{s['skill_name']}</span>", unsafe_allow_html=True)
                    if s.get("recommendation"):
                        st.caption(f"🛡️ {s['recommendation']}")
            else:
                st.caption("All target competencies satisfied.")


# =============================================================================
# TAB 3: BEFORE-AND-AFTER BULLET REVIEW WORKBENCH
# =============================================================================
with tab3:
    st.markdown("### 3️⃣ Before-and-After Bullet Review Workbench")
    audit_data = st.session_state.get("audit_data")
    version = st.session_state.get("current_version")
    decisions_dict = st.session_state.get("bullet_decisions", {})

    if not audit_data or not version:
        st.info("👈 Run an audit in Tab 1 to populate the bullet review workbench.")
    else:
        # Filter Bar
        f_col1, f_col2, f_col3 = st.columns([1, 1, 2])
        with f_col1:
            severity_filter = st.selectbox(
                "Filter by Severity",
                ["ALL", "CRITICAL", "HIGH_IMPACT", "OPTIONAL_POLISH"],
                key="filter_severity_select"
            )
        with f_col2:
            section_filter = st.selectbox(
                "Filter by Section",
                ["ALL", "EXPERIENCE", "PROJECTS"],
                key="filter_section_select"
            )
        with f_col3:
            st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
            st.caption("Suggested rewrites strictly use `[bracketed placeholders]` to avoid fabrication. Fill them with your verified metrics.")

        critiques = audit_data.get("bullet_critiques", [])
        filtered_critiques = []
        for c in critiques:
            if severity_filter != "ALL" and c.get("severity") != severity_filter:
                continue
            filtered_critiques.append(c)

        if not filtered_critiques:
            st.success("🎉 No bullets matching the selected filters need revision!")

        # Render Side-by-Side Review Cards
        for idx, crit in enumerate(filtered_critiques):
            orig_text = crit["original_text"]
            suggested = crit["suggested_rewrite_with_placeholders"]
            question = crit.get("clarifying_question", "What specific metrics or technologies can quantify this achievement?")
            category = crit.get("issue_category", "Action Verb & Impact")
            severity = crit.get("severity", "HIGH_IMPACT")

            # Match Decision Record
            matching_dec = None
            for d in decisions_dict.values():
                if d["original_text"].strip() == orig_text.strip():
                    matching_dec = d
                    break

            dec_id = matching_dec["id"] if matching_dec else idx
            current_status = matching_dec["status"] if matching_dec else "PENDING"
            saved_final_text = matching_dec.get("final_text") if matching_dec else suggested

            st.markdown(f"""
            <div class="diff-card">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;">
                    <div>
                        <span style="font-weight: 700; font-size: 15px; color: #f1f5f9;">Bullet #{idx + 1}</span>
                        <span style="margin-left: 8px; font-size: 12px; color: #94a3b8;"><b>Category:</b> {category}</span>
                    </div>
                    <div>
                        <span style="margin-right: 10px; font-size: 12px; color: #cbd5e1;">Severity: <b>{severity}</b></span>
                        <span class="status-badge-{current_status.lower()}">{current_status}</span>
                    </div>
                </div>
            """, unsafe_allow_html=True)

            card_l, card_r = st.columns(2)

            with card_l:
                st.markdown(f"""
                <div class="diff-original">
                    <span style="color: #ef4444; font-weight: 700; font-size: 12px;">ORIGINAL BULLET:</span><br>
                    {orig_text}
                </div>
                """, unsafe_allow_html=True)
                if crit.get("auditor_explanation"):
                    st.caption(f"Auditor Note: {crit['auditor_explanation']}")

            with card_r:
                st.markdown(f"""
                <div class="clarifying-question">
                    <b>❓ Clarifying Question:</b><br>{question}
                </div>
                """, unsafe_allow_html=True)

                # Editable Text Area for Candidate Rewrite
                text_area_key = f"bullet_edit_{dec_id}"
                user_edited_text = st.text_area(
                    "Suggested Rewrite (Fill in bracketed facts):",
                    value=saved_final_text,
                    key=text_area_key,
                    height=90
                )

                # Live Detection of remaining [brackets]
                remaining_brackets = re.findall(r'(\[[^\]]+\])', user_edited_text)
                ignored = {"[EMAIL_REDACTED]", "[PHONE_REDACTED]", "[URL_REDACTED]", "[ADDRESS_REDACTED]"}
                active_brackets = [b for b in remaining_brackets if b not in ignored]

                if active_brackets:
                    st.markdown(
                        f"<div style='color: #facc15; font-size: 12px; margin-bottom: 8px;'>"
                        f"⚠️ <b>Remaining Placeholders:</b> {', '.join(active_brackets)}"
                        f"</div>",
                        unsafe_allow_html=True
                    )
                else:
                    st.markdown(
                        "<div style='color: #4ade80; font-size: 12px; margin-bottom: 8px;'>"
                        "✅ All placeholders filled with verified facts!"
                        "</div>",
                        unsafe_allow_html=True
                    )

                # Action Buttons
                btn_c1, btn_c2, btn_c3 = st.columns(3)
                with btn_c1:
                    if st.button("✅ Approve Edit", key=f"app_{dec_id}", use_container_width=True):
                        if matching_dec:
                            # Update Decision on backend
                            res = requests.post(
                                f"{api_url}/api/v1/versions/{version['id']}/decisions/{dec_id}",
                                json={"status": "EDITED", "final_text": user_edited_text},
                                timeout=10
                            )
                            if res.status_code == 200:
                                st.session_state["bullet_decisions"][dec_id]["status"] = "EDITED"
                                st.session_state["bullet_decisions"][dec_id]["final_text"] = user_edited_text
                                st.toast(f"Bullet #{idx + 1} approved!")
                                st.rerun()
                with btn_c2:
                    if st.button("❌ Keep Original", key=f"rej_{dec_id}", use_container_width=True):
                        if matching_dec:
                            res = requests.post(
                                f"{api_url}/api/v1/versions/{version['id']}/decisions/{dec_id}",
                                json={"status": "REJECTED", "final_text": orig_text},
                                timeout=10
                            )
                            if res.status_code == 200:
                                st.session_state["bullet_decisions"][dec_id]["status"] = "REJECTED"
                                st.session_state["bullet_decisions"][dec_id]["final_text"] = orig_text
                                st.toast(f"Bullet #{idx + 1} kept original.")
                                st.rerun()
                with btn_c3:
                    if st.button("🔄 Reset", key=f"rst_{dec_id}", use_container_width=True):
                        if matching_dec:
                            res = requests.post(
                                f"{api_url}/api/v1/versions/{version['id']}/decisions/{dec_id}",
                                json={"status": "PENDING", "final_text": suggested},
                                timeout=10
                            )
                            if res.status_code == 200:
                                st.session_state["bullet_decisions"][dec_id]["status"] = "PENDING"
                                st.session_state["bullet_decisions"][dec_id]["final_text"] = suggested
                                st.rerun()

            st.markdown("</div>", unsafe_allow_html=True)


# =============================================================================
# TAB 4: VERSION COMPARISON & EXPORT
# =============================================================================
with tab4:
    st.markdown("### 4️⃣ Draft Re-Scoring, Version Diffing & ATS Export")
    project_id = st.session_state.get("project_id")
    current_v = st.session_state.get("current_version")

    if not project_id or not current_v:
        st.info("👈 Run an audit in Tab 1 to activate version management and export.")
    else:
        # Re-score Button
        st.markdown("#### 🔄 Re-Score with Approved Bullet Revisions")
        st.caption("Apply your approved bullet rewrites and trigger a full 6-pillar recalculation.")

        if st.button("💾 Save & Re-Score Current Draft", type="primary"):
            with st.spinner("Re-scoring revised draft and creating new ResumeVersion..."):
                try:
                    rescore_res = requests.post(
                        f"{api_url}/api/v1/versions/{current_v['id']}/rescore",
                        json={},
                        timeout=45
                    )
                    if rescore_res.status_code == 200:
                        rescore_data = rescore_res.json()
                        new_v = rescore_data["new_version"]
                        improvement = rescore_data["score_improvement"]
                        st.session_state["current_version"] = new_v
                        st.session_state["audit_data"] = rescore_data["audit"]
                        st.session_state["bullet_decisions"] = {
                            d["id"]: d for d in new_v.get("bullet_decisions", [])
                        }
                        st.success(f"🎉 Created Version #{new_v['version_number']}! Score Improvement: **+{improvement} pts**")
                        st.rerun()
                    else:
                        st.error(f"Re-score failed: {rescore_res.text}")
                except Exception as e:
                    st.error(f"Error during re-scoring: {e}")

        st.markdown("---")

        # Version Comparison
        st.markdown("#### 🔍 Version Comparison (Before vs. After)")
        try:
            p_info = requests.get(f"{api_url}/api/v1/projects/{project_id}", timeout=10).json()
            versions_list = p_info.get("versions", [])
        except Exception:
            versions_list = [current_v]

        if len(versions_list) < 2:
            st.info("ℹ️ Once you re-score a draft, you can compare before vs. after versions here.")
        else:
            vc1, vc2 = st.columns(2)
            with vc1:
                base_opt = st.selectbox(
                    "Base Version",
                    options=[v["id"] for v in versions_list],
                    format_func=lambda vid: f"Version #{[v['version_number'] for v in versions_list if v['id'] == vid][0]} (Score: {[v['composite_score'] for v in versions_list if v['id'] == vid][0]})",
                    key="diff_base_version_select"
                )
            with vc2:
                target_opt = st.selectbox(
                    "Target Version",
                    options=[v["id"] for v in versions_list],
                    index=len(versions_list) - 1,
                    format_func=lambda vid: f"Version #{[v['version_number'] for v in versions_list if v['id'] == vid][0]} (Score: {[v['composite_score'] for v in versions_list if v['id'] == vid][0]})",
                    key="diff_target_version_select"
                )

            if st.button("📊 Compare Selected Versions"):
                diff_data = requests.get(
                    f"{api_url}/api/v1/versions/diff?base_id={base_opt}&target_id={target_opt}",
                    timeout=15
                ).json()

                delta = diff_data.get("overall_score_delta", 0.0)
                delta_color = "#4ade80" if delta >= 0 else "#f87171"
                delta_sign = "+" if delta > 0 else ""

                st.markdown(f"""
                <div style="background: #111827; border: 1px solid #1f2937; border-radius: 12px; padding: 18px; margin: 16px 0;">
                    <div style="display: flex; justify-content: space-around; text-align: center;">
                        <div>
                            <span style="font-size: 13px; color: #94a3b8;">Base Version #{diff_data['base_version_number']}</span>
                            <div style="font-size: 28px; font-weight: 800; color: #e2e8f0;">{diff_data['base_overall_score']}</div>
                        </div>
                        <div>
                            <span style="font-size: 13px; color: #94a3b8;">Target Version #{diff_data['target_version_number']}</span>
                            <div style="font-size: 28px; font-weight: 800; color: #e2e8f0;">{diff_data['target_overall_score']}</div>
                        </div>
                        <div>
                            <span style="font-size: 13px; color: #94a3b8;">Overall Delta</span>
                            <div style="font-size: 28px; font-weight: 800; color: {delta_color};">{delta_sign}{delta} pts</div>
                        </div>
                    </div>
                </div>
                """, unsafe_allow_html=True)

                # Pillar Deltas
                st.markdown("##### Per-Pillar Score Deltas")
                for pd in diff_data.get("pillar_deltas", []):
                    p_delta = pd.get("delta", 0.0)
                    p_sign = "+" if p_delta > 0 else ""
                    st.write(f"- **{pd['pillar_name']}**: {pd['base_score']} ➔ {pd['target_score']} pts ({p_sign}{p_delta} pts)")

                # Word-level bullet diffs
                st.markdown("##### Visual Bullet Word Diffs")
                b_diffs = diff_data.get("bullet_diffs", [])
                for bd in b_diffs:
                    if bd.get("has_changes"):
                        st.markdown(f"""
                        <div style="background: rgba(255,255,255,0.03); border-radius: 8px; padding: 10px; margin-bottom: 8px;">
                            <div style="font-size: 13px; color: #f87171; text-decoration: line-through;">- {bd['original_text']}</div>
                            <div style="font-size: 13px; color: #4ade80;">+ {bd['revised_text']}</div>
                        </div>
                        """, unsafe_allow_html=True)

        st.markdown("---")

        # ATS Export
        st.markdown("#### 📥 Clean ATS-Friendly Export")
        st.caption("Single-column, standard fonts, and approved bullet decisions.")

        exp_c1, exp_c2, exp_c3 = st.columns(3)
        with exp_c1:
            st.markdown("##### 📄 Single-Column ATS DOCX")
            st.caption("Clean Word Document formatted for ATS parsers.")
            export_docx_url = f"{api_url}/api/v1/versions/{current_v['id']}/export/docx?strict=false"
            st.link_button("📄 Download ATS Resume (.docx)", export_docx_url, type="primary", use_container_width=True)

        with exp_c2:
            st.markdown("##### 📑 Executive Audit Report")
            st.caption("6-pillar rubric score sheet and itemized deductions ledger.")
            audit_report_url = f"{api_url}/api/v1/export/docx/{audit_data.get('audit_id', 1)}"
            st.link_button("📑 Download Audit Report (.docx)", audit_report_url, use_container_width=True)

        with exp_c3:
            st.markdown("##### 🌐 Semantic HTML Report")
            st.caption("Interactive web summary of optimized draft.")
            export_html_url = f"{api_url}/api/v1/versions/{current_v['id']}/export/html"
            st.link_button("🌐 View HTML Summary", export_html_url, use_container_width=True)
