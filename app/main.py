import os
from typing import Optional, List, Dict, Any
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Depends, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ingestion.parser import DocumentParser
from app.ingestion.pii_scrubber import PIIScrubber, ContactCompleteness
from app.ingestion.segmenter import ResumeSegmenter
from app.scoring.rubric_calculator import RubricCalculator
from app.scoring.calculator import ScoringCalculator
from app.auditor.llm_reviewer import LLMReviewer, XYZChecklist
from app.auditor.hallucination_guard import AntiHallucinationGuard
from app.nlp.jd_matcher import JobDescriptionMatcher, MatchMode
from app.export.docx_exporter import ResumeExporter as AuditReportExporter
from app.export.exporter import ResumeExporter, UneditedPlaceholderError
from app.scoring.version_diff import VersionDiffEngine, VersionDiffReport
from app.db.models import (
    init_db, SessionLocal, ResumeRecord, AuditRecord, BulletRevision,
    ResumeProject, ResumeVersion, UserBulletDecision, DecisionStatus
)
from app.db.repository import ResumeRepository
from app.schemas.audit import AuditReport, SubScoreItem, BulletCritique, SeverityLevel
from app.schemas.resume import ParsedResume, ResumeSectionType
from app.rag.chunking import SourceDocument, DocumentType, EvidenceChunker
from app.rag.embeddings import EmbeddingProvider
from app.rag.vector_store import LocalVectorStore
from app.rag.retrieval import EvidenceRetriever, RetrievalMode
from app.rag.evidence_grounding import EvidenceGroundingEngine
from app.workflow.orchestrator import BoundedResumeOrchestrator, WorkflowMode

# User-isolated local RAG services
_rag_chunker = EvidenceChunker()
_rag_embedder = EmbeddingProvider()
_rag_vector_store = LocalVectorStore(dimension=_rag_embedder.dimension)
_rag_retriever = EvidenceRetriever(_rag_vector_store, _rag_embedder)
_rag_grounding_engine = EvidenceGroundingEngine(_rag_retriever)

init_db()

app = FastAPI(
    title="ResumeIQ API",
    description="AI-Powered Resume Auditor & Job-Match Optimizer with strict non-hallucination guardrails and >=65% deterministic scoring.",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Request & Response Models
class AuditTextRequest(BaseModel):
    resume_text: str = Field(..., description="Raw text of the resume")
    mode: str = Field("GENERAL", description="Matching mode: GENERAL, TARGET_ROLE, JD_MATCH")
    target_role: Optional[str] = Field(None, description="Target role e.g. 'Backend SWE', 'Frontend SWE', 'Data Scientist / AI-ML Engineer'")
    job_description: Optional[str] = Field(None, description="Optional target job description")

class ProjectCreateRequest(BaseModel):
    title: str = Field(..., description="Project title e.g. 'Senior Backend SWE 2026'")
    candidate_name: Optional[str] = Field(None, description="Candidate name")
    target_role: Optional[str] = Field(None, description="Target role name")
    job_description: Optional[str] = Field(None, description="Target job description")

class DecisionUpdateRequest(BaseModel):
    status: DecisionStatus = Field(..., description="Decision status: ACCEPTED, EDITED, REJECTED")
    final_text: Optional[str] = Field(None, description="User's revised text for this bullet")

class RescoreDraftRequest(BaseModel):
    bullet_overrides: Optional[Dict[str, str]] = Field(default_factory=dict, description="Mapping of bullet_id to user edited/final text")

class BulletUpdateRequest(BaseModel):
    revision_id: int
    user_final_text: str
    is_accepted: bool = True

class ComprehensiveAuditResponse(BaseModel):
    resume_id: int
    audit_id: int
    composite_score: float
    deterministic_score: float
    deterministic_weight: float = 0.75
    llm_rubric_score: float
    llm_weight: float = 0.25
    execution_metadata: Dict[str, Any] = Field(default_factory=dict)
    sub_scores: List[Dict[str, Any]]
    bullet_critiques: List[Dict[str, Any]]
    xyz_checklists: List[Dict[str, Any]]
    skill_match_matrix: Dict[str, Any]
    pii_redaction_audit: Dict[str, List[str]]
    contact_completeness: Dict[str, Any]
    scrubbed_resume_preview: str
    layout_warnings: List[str]

def run_comprehensive_audit(
    raw_text: str,
    mode_str: str = "GENERAL",
    target_role: Optional[str] = None,
    job_description: Optional[str] = None,
    filename: Optional[str] = None,
    layout_warnings: Optional[List[str]] = None,
    db: Session = None
) -> ComprehensiveAuditResponse:
    # 1. Local PII Scrubbing
    scrubbed_text, pii_audit, completeness = PIIScrubber.scrub(raw_text)

    # 2. Section Segmentation & Typed Bullets
    parsed_resume = ResumeSegmenter.build_parsed_resume(
        redacted_text=scrubbed_text,
        filename=filename,
        layout_warnings=layout_warnings or []
    )

    # 3. Two-Tier Target-Role / JD Matching
    try:
        match_mode = MatchMode(mode_str)
    except Exception:
        match_mode = MatchMode.GENERAL

    skill_matrix = JobDescriptionMatcher.match(
        parsed_resume=parsed_resume,
        mode=match_mode,
        target_role=target_role,
        job_description=job_description
    )

    # 4. Transparent 100-Point Deterministic Rubric Calculator (>=65% weight)
    score_result = RubricCalculator.calculate_rubric(
        parsed_resume=parsed_resume,
        contact_info=completeness,
        job_description=job_description
    )
    deterministic_score = score_result.total_deterministic_score

    # 5. Constrained LLM Reviewer (XYZ Checklist + Anti-Hallucination Guard + Explicit Metadata)
    reviewer = LLMReviewer()
    requested_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    xyz_checklists, execution_metadata = reviewer.evaluate_bullets_with_metadata(
        bullets=parsed_resume.bullets,
        job_description=job_description,
        model_name=requested_model,
    )

    # 6. Complete 6-Pillar Transparent Rubric Calculator (100 pts total)
    six_pillar_report = ScoringCalculator.calculate_6_pillars(
        parsed_resume=parsed_resume,
        contact_info=completeness,
        xyz_checklists=xyz_checklists,
        skill_matrix=skill_matrix,
        profile="JD_MATCH" if (job_description and len(job_description.strip()) > 30) else "GENERAL"
    )

    # Overall IQ Composite Score derived from transparent 6 pillars
    composite_score = six_pillar_report.total_score

    # Average LLM XYZ score (computed deterministically from booleans)
    if xyz_checklists:
        llm_score = round(sum(chk.xyz_score for chk in xyz_checklists) / len(xyz_checklists), 1)
    else:
        llm_score = 0.0

    # Derive actual deterministic vs LLM weights from the active 6-pillar report
    deterministic_score = score_result.total_deterministic_score
    det_weight = six_pillar_report.deterministic_ratio
    llm_weight = round(1.0 - det_weight, 2)

    # Extract all sanitized critiques
    critiques: List[BulletCritique] = [chk.critique for chk in xyz_checklists if chk.critique]

    # 7. Database Persistence
    resume_rec = ResumeRecord(
        filename=filename,
        original_text=raw_text,
        scrubbed_text=scrubbed_text,
        pii_audit=pii_audit,
        job_description=job_description
    )
    db.add(resume_rec)
    db.commit()
    db.refresh(resume_rec)

    breakdown_payload = score_result.model_dump()
    breakdown_payload["execution_metadata"] = execution_metadata.model_dump()
    breakdown_payload["pillars"] = [p.model_dump() for p in six_pillar_report.pillars]

    audit_rec = AuditRecord(
        resume_id=resume_rec.id,
        composite_score=composite_score,
        deterministic_score=deterministic_score,
        deterministic_weight=det_weight,
        llm_rubric_score=llm_score,
        llm_weight=llm_weight,
        breakdown=breakdown_payload,
        bullet_critiques=[c.model_dump() for c in critiques],
        recommendations=skill_matrix.actionable_recommendations
    )
    db.add(audit_rec)
    db.commit()
    db.refresh(audit_rec)

    for c in critiques:
        rev = BulletRevision(
            audit_id=audit_rec.id,
            original_bullet=c.original_text,
            suggested_rewrite=c.suggested_rewrite_with_placeholders,
            clarifying_question=c.clarifying_question,
            is_accepted=0
        )
        db.add(rev)
    db.commit()

    return ComprehensiveAuditResponse(
        resume_id=resume_rec.id,
        audit_id=audit_rec.id,
        composite_score=composite_score,
        deterministic_score=deterministic_score,
        deterministic_weight=det_weight,
        llm_rubric_score=llm_score,
        llm_weight=llm_weight,
        execution_metadata=execution_metadata.model_dump(),
        sub_scores=[p.model_dump() for p in six_pillar_report.pillars],
        bullet_critiques=[c.model_dump() for c in critiques],
        xyz_checklists=[chk.model_dump() for chk in xyz_checklists],
        skill_match_matrix=skill_matrix.model_dump(),
        pii_redaction_audit=pii_audit,
        contact_completeness=completeness.model_dump(),
        scrubbed_resume_preview=scrubbed_text[:1200],
        layout_warnings=layout_warnings or []
    )

@app.post("/api/v1/audit/upload", response_model=ComprehensiveAuditResponse)
async def audit_upload(
    file: UploadFile = File(...),
    mode: str = Form("GENERAL"),
    target_role: Optional[str] = Form(None),
    job_description: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    contents = await file.read()
    filename = file.filename or "uploaded_resume"

    raw_text, layout_warnings, _ = DocumentParser.parse_document(contents, filename)

    if not raw_text.strip():
        raise HTTPException(status_code=400, detail="Could not extract text from document.")

    return run_comprehensive_audit(
        raw_text=raw_text,
        mode_str=mode,
        target_role=target_role,
        job_description=job_description,
        filename=filename,
        layout_warnings=layout_warnings,
        db=db
    )

@app.post("/api/v1/audit/text", response_model=ComprehensiveAuditResponse)
def audit_text(
    payload: AuditTextRequest,
    db: Session = Depends(get_db)
):
    if not payload.resume_text.strip():
        raise HTTPException(status_code=400, detail="Resume text must not be empty.")
    return run_comprehensive_audit(
        raw_text=payload.resume_text,
        mode_str=payload.mode,
        target_role=payload.target_role,
        job_description=payload.job_description,
        filename="raw_text_entry",
        layout_warnings=[],
        db=db
    )

@app.get("/api/v1/audit/{audit_id}")
def get_audit(audit_id: int, db: Session = Depends(get_db)):
    audit = db.query(AuditRecord).filter(AuditRecord.id == audit_id).first()
    if not audit:
        raise HTTPException(status_code=404, detail="Audit not found.")
    revisions = db.query(BulletRevision).filter(BulletRevision.audit_id == audit_id).all()
    return {"audit": audit, "revisions": revisions}

@app.post("/api/v1/revisions/update")
def update_bullet_revision(payload: BulletUpdateRequest, db: Session = Depends(get_db)):
    rev = db.query(BulletRevision).filter(BulletRevision.id == payload.revision_id).first()
    if not rev:
        raise HTTPException(status_code=404, detail="Revision not found.")
    rev.user_final_text = payload.user_final_text
    rev.is_accepted = 1 if payload.is_accepted else 0
    db.commit()
    return {"status": "success", "revision_id": rev.id, "is_accepted": rev.is_accepted}

@app.get("/api/v1/export/docx/{audit_id}")
def export_docx(audit_id: int, db: Session = Depends(get_db)):
    audit = db.query(AuditRecord).filter(AuditRecord.id == audit_id).first()
    if not audit:
        raise HTTPException(status_code=404, detail="Audit not found.")
    resume = db.query(ResumeRecord).filter(ResumeRecord.id == audit.resume_id).first()

    report = AuditReport(
        overall_score=audit.composite_score,
        analysis_mode=audit.deterministic_weight >= 0.65 and "DETERMINISTIC_HYBRID" or "HYBRID",
        sub_scores=[SubScoreItem(**s) for s in audit.breakdown.get("sub_scores", [])],
        bullet_critiques=[BulletCritique(**c) for c in audit.bullet_critiques],
        skill_match_matrix={}
    )
    parsed = ParsedResume(
        version_id=str(resume.id),
        redacted_text=resume.scrubbed_text,
        sections={},
        bullets=[],
        extracted_skills=[]
    )

    docx_bytes = AuditReportExporter.export_audit_report_docx(report, parsed)
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f"attachment; filename=resumeiq_audit_{audit_id}.docx"}
    )

# =============================================================================
# PERSISTENCE, VERSION CONTROL, RESCORING, DIFFING & ATS EXPORT
# =============================================================================

@app.post("/api/v1/projects")
def create_project(payload: ProjectCreateRequest, db: Session = Depends(get_db)):
    project = ResumeRepository.create_project(
        db=db,
        title=payload.title,
        candidate_name=payload.candidate_name,
        target_role=payload.target_role,
        job_description=payload.job_description
    )
    return project

@app.get("/api/v1/projects")
def list_projects(db: Session = Depends(get_db)):
    return ResumeRepository.list_projects(db=db)

@app.get("/api/v1/projects/{project_id}")
def get_project(project_id: int, db: Session = Depends(get_db)):
    project = ResumeRepository.get_project(db=db, project_id=project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    versions = ResumeRepository.list_versions_for_project(db=db, project_id=project_id)
    return {"project": project, "versions": versions}

@app.post("/api/v1/projects/{project_id}/versions/audit")
def create_version_audit(
    project_id: int,
    payload: AuditTextRequest,
    db: Session = Depends(get_db)
):
    project = ResumeRepository.get_project(db=db, project_id=project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    jd = payload.job_description or project.job_description
    target_role = payload.target_role or project.target_role

    audit_res = run_comprehensive_audit(
        raw_text=payload.resume_text,
        mode_str=payload.mode,
        target_role=target_role,
        job_description=jd,
        filename=f"project_{project_id}_resume",
        db=db
    )

    # 1. PII Scrub & Segment to get parsed resume model
    scrubbed_text, _, completeness = PIIScrubber.scrub(payload.resume_text)
    parsed_resume = ResumeSegmenter.build_parsed_resume(
        redacted_text=scrubbed_text,
        filename=f"project_{project_id}_resume"
    )

    # 2. Persist ResumeVersion
    audit_dict = audit_res.model_dump()
    version = ResumeRepository.create_version(
        db=db,
        project_id=project_id,
        raw_text=payload.resume_text,
        scrubbed_text=scrubbed_text,
        parsed_json=parsed_resume.model_dump(),
        audit_report=audit_dict,
        composite_score=audit_res.composite_score
    )

    # 3. Create initial UserBulletDecision records for critiques
    for critique in audit_res.bullet_critiques:
        # Find matching bullet_id
        bullet_id = "bullet_unknown"
        for b in parsed_resume.bullets:
            if b.text.strip() == critique["original_text"].strip():
                bullet_id = b.bullet_id
                break
        ResumeRepository.add_bullet_decision(
            db=db,
            version_id=version.id,
            bullet_id=bullet_id,
            original_text=critique["original_text"],
            suggested_rewrite=critique["suggested_rewrite_with_placeholders"],
            clarifying_question=critique.get("clarifying_question"),
            severity=critique.get("severity", "MEDIUM"),
            status=DecisionStatus.PENDING,
            final_text=critique["suggested_rewrite_with_placeholders"]
        )

    db.refresh(version)
    return {
        "version": version,
        "audit": audit_res,
        "bullet_decisions": version.bullet_decisions
    }

@app.post("/api/v1/projects/{project_id}/versions/upload")
async def create_version_from_upload(
    project_id: int,
    file: UploadFile = File(...),
    mode: str = Form("GENERAL"),
    target_role: Optional[str] = Form(None),
    job_description: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    project = ResumeRepository.get_project(db=db, project_id=project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    contents = await file.read()
    filename = file.filename or "uploaded_resume"
    raw_text, layout_warnings, _ = DocumentParser.parse_document(contents, filename)

    if not raw_text.strip():
        raise HTTPException(status_code=400, detail="Could not extract text from document.")

    target_role = target_role or project.target_role
    jd = job_description or project.job_description

    audit_res = run_comprehensive_audit(
        raw_text=raw_text,
        mode_str=mode,
        target_role=target_role,
        job_description=jd,
        filename=filename,
        layout_warnings=layout_warnings,
        db=db
    )

    scrubbed_text, _, completeness = PIIScrubber.scrub(raw_text)
    parsed_resume = ResumeSegmenter.build_parsed_resume(
        redacted_text=scrubbed_text,
        filename=filename
    )

    audit_dict = audit_res.model_dump()
    version = ResumeRepository.create_version(
        db=db,
        project_id=project_id,
        raw_text=raw_text,
        scrubbed_text=scrubbed_text,
        parsed_json=parsed_resume.model_dump(),
        audit_report=audit_dict,
        composite_score=audit_res.composite_score
    )

    for critique in audit_res.bullet_critiques:
        bullet_id = "bullet_unknown"
        for b in parsed_resume.bullets:
            if b.text.strip() == critique["original_text"].strip():
                bullet_id = b.bullet_id
                break
        ResumeRepository.add_bullet_decision(
            db=db,
            version_id=version.id,
            bullet_id=bullet_id,
            original_text=critique["original_text"],
            suggested_rewrite=critique["suggested_rewrite_with_placeholders"],
            clarifying_question=critique.get("clarifying_question"),
            severity=critique.get("severity", "MEDIUM"),
            status=DecisionStatus.PENDING,
            final_text=critique["suggested_rewrite_with_placeholders"]
        )

    db.refresh(version)
    return {
        "version": version,
        "audit": audit_res,
        "bullet_decisions": version.bullet_decisions
    }

@app.get("/api/v1/versions/diff", response_model=VersionDiffReport)
def diff_versions(base_id: int, target_id: int, db: Session = Depends(get_db)):
    base_v = ResumeRepository.get_version(db=db, version_id=base_id)
    target_v = ResumeRepository.get_version(db=db, version_id=target_id)
    if not base_v or not target_v:
        raise HTTPException(status_code=404, detail="One or both versions not found.")
    return VersionDiffEngine.compare_versions(base_v, target_v)

@app.get("/api/v1/versions/{version_id}")
def get_version_details(version_id: int, db: Session = Depends(get_db)):
    version = ResumeRepository.get_version(db=db, version_id=version_id)
    if not version:
        raise HTTPException(status_code=404, detail="Version not found.")
    return {
        "version": version,
        "bullet_decisions": version.bullet_decisions
    }

@app.post("/api/v1/versions/{version_id}/decisions/{decision_id}")
def update_decision(
    version_id: int,
    decision_id: int,
    payload: DecisionUpdateRequest,
    db: Session = Depends(get_db)
):
    decision = ResumeRepository.update_decision(
        db=db,
        decision_id=decision_id,
        status=payload.status,
        final_text=payload.final_text
    )
    if not decision:
        raise HTTPException(status_code=404, detail="Decision not found.")
    return decision

@app.post("/api/v1/versions/{version_id}/rescore")
def rescore_draft_version(
    version_id: int,
    payload: RescoreDraftRequest,
    db: Session = Depends(get_db)
):
    base_version = ResumeRepository.get_version(db=db, version_id=version_id)
    if not base_version:
        raise HTTPException(status_code=404, detail="Base version not found.")

    # Gather user decisions from DB plus any direct overrides in payload
    bullet_overrides = dict(payload.bullet_overrides or {})
    for dec in base_version.bullet_decisions:
        if dec.status in (DecisionStatus.ACCEPTED, DecisionStatus.EDITED) and dec.final_text:
            bullet_overrides[dec.bullet_id] = dec.final_text

    # Reconstruct resume text by replacing original bullet lines with edited versions
    raw_lines = base_version.raw_text.splitlines()
    revised_lines = []
    base_parsed = ParsedResume(**base_version.parsed_json)
    bullet_text_to_override = {}
    for b in base_parsed.bullets:
        if b.bullet_id in bullet_overrides:
            bullet_text_to_override[b.text.strip()] = bullet_overrides[b.bullet_id].strip()

    for line in raw_lines:
        clean_l = line.strip().lstrip("•-* ").strip()
        if clean_l in bullet_text_to_override:
            # Preserve leading bullet indicator or spaces
            indent = len(line) - len(line.lstrip())
            prefix = line[:indent]
            bullet_symbol = "- " if ("-" in line or "•" in line) else ""
            revised_lines.append(f"{prefix}{bullet_symbol}{bullet_text_to_override[clean_l]}")
        else:
            revised_lines.append(line)

    revised_resume_text = "\n".join(revised_lines)
    project = base_version.project

    # Re-run full audit on updated resume text
    audit_res = run_comprehensive_audit(
        raw_text=revised_resume_text,
        mode_str="JD_MATCH" if project.job_description else "GENERAL",
        target_role=project.target_role,
        job_description=project.job_description,
        filename=f"rescore_v{base_version.version_number + 1}",
        db=db
    )

    scrubbed_text, _, _ = PIIScrubber.scrub(revised_resume_text)
    new_parsed = ResumeSegmenter.build_parsed_resume(
        redacted_text=scrubbed_text,
        filename=f"rescore_v{base_version.version_number + 1}"
    )

    # Persist as new version
    new_version = ResumeRepository.create_version(
        db=db,
        project_id=base_version.project_id,
        raw_text=revised_resume_text,
        scrubbed_text=scrubbed_text,
        parsed_json=new_parsed.model_dump(),
        audit_report=audit_res.model_dump(),
        composite_score=audit_res.composite_score,
        parent_version_id=base_version.id
    )

    # Persist new bullet decisions
    for critique in audit_res.bullet_critiques:
        bullet_id = "bullet_unknown"
        for b in new_parsed.bullets:
            if b.text.strip() == critique["original_text"].strip():
                bullet_id = b.bullet_id
                break
        ResumeRepository.add_bullet_decision(
            db=db,
            version_id=new_version.id,
            bullet_id=bullet_id,
            original_text=critique["original_text"],
            suggested_rewrite=critique["suggested_rewrite_with_placeholders"],
            clarifying_question=critique.get("clarifying_question"),
            severity=critique.get("severity", "MEDIUM"),
            status=DecisionStatus.PENDING,
            final_text=critique["suggested_rewrite_with_placeholders"]
        )

    db.refresh(new_version)
    return {
        "new_version": new_version,
        "score_improvement": round(new_version.composite_score - base_version.composite_score, 2),
        "audit": audit_res
    }

@app.get("/api/v1/versions/{version_id}/export/docx")
def export_version_docx(
    version_id: int,
    strict: bool = True,
    db: Session = Depends(get_db)
):
    version = ResumeRepository.get_version(db=db, version_id=version_id)
    if not version:
        raise HTTPException(status_code=404, detail="Version not found.")

    parsed = ParsedResume(**version.parsed_json)
    bullet_overrides = {}
    for dec in version.bullet_decisions:
        if dec.status in (DecisionStatus.ACCEPTED, DecisionStatus.EDITED) and dec.final_text:
            bullet_overrides[dec.bullet_id] = dec.final_text

    try:
        docx_bytes = ResumeExporter.export_ats_resume_docx(
            parsed_resume=parsed,
            bullet_overrides=bullet_overrides,
            candidate_name=version.project.candidate_name,
            strict_placeholder_check=strict
        )
    except UneditedPlaceholderError as e:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "UNEDITED_PLACEHOLDERS_DETECTED",
                "message": str(e),
                "placeholders": e.placeholders,
                "bullet": e.bullet_text
            }
        )

    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f"attachment; filename=resume_v{version.version_number}.docx"}
    )

@app.get("/api/v1/versions/{version_id}/export/html")
def export_version_html(version_id: int, db: Session = Depends(get_db)):
    version = ResumeRepository.get_version(db=db, version_id=version_id)
    if not version:
        raise HTTPException(status_code=404, detail="Version not found.")
    html_content = ResumeExporter.export_html_summary(
        version=version,
        candidate_name=version.project.candidate_name
    )
    return Response(content=html_content, media_type="text/html")

@app.get("/api/v1/roles")
def get_benchmark_roles():
    return JobDescriptionMatcher.get_role_benchmarks()

# =============================================================================
# EVIDENCE-GROUNDED RAG ENDPOINTS (USER-ISOLATED, PERMISSION-GATED)
# =============================================================================

class RAGDocumentIngestRequest(BaseModel):
    user_id: str = Field(..., min_length=1)
    doc_id: str = Field(..., min_length=1)
    source_name: str = Field(..., min_length=1)
    doc_type: DocumentType = DocumentType.PROJECT_DESCRIPTION
    pages: Dict[int, str]
    permission_confirmed: bool = False

class RAGRetrieveRequest(BaseModel):
    user_id: str = Field(..., min_length=1)
    query: str = Field(..., min_length=1)
    top_k: int = Field(default=3, ge=1, le=20)
    mode: RetrievalMode = RetrievalMode.HYBRID
    bullet_id: str = "rag_bullet"

@app.post("/api/v1/rag/documents/ingest")
def rag_ingest_document(payload: RAGDocumentIngestRequest):
    if not payload.permission_confirmed:
        raise HTTPException(
            status_code=403,
            detail="Candidate must confirm permission_confirmed=true before processing supporting documents.",
        )
    doc = SourceDocument(
        doc_id=payload.doc_id,
        user_id=payload.user_id,
        source_name=payload.source_name,
        doc_type=payload.doc_type,
        pages=payload.pages,
        permission_confirmed=payload.permission_confirmed,
    )
    chunks = _rag_chunker.chunk_document(doc)
    embeddings = _rag_embedder.embed_texts([c.text for c in chunks])
    stored = _rag_vector_store.add_chunks(payload.user_id, chunks, embeddings)
    return {
        "user_id": payload.user_id,
        "doc_id": payload.doc_id,
        "source_name": payload.source_name,
        "chunks_created": len(chunks),
        "chunks_stored": stored,
        "embedding_backend": _rag_embedder.backend_name,
        "index_backend": _rag_vector_store.index_backend,
        "pii_redacted_total": sum(c.pii_redacted_count for c in chunks),
    }

@app.get("/api/v1/rag/documents/{user_id}")
def rag_list_documents(user_id: str):
    chunks = _rag_vector_store.get_user_chunks(user_id)
    docs: Dict[str, Dict[str, Any]] = {}
    for c in chunks:
        entry = docs.setdefault(c.doc_id, {
            "doc_id": c.doc_id,
            "source_name": c.source_name,
            "doc_type": c.doc_type.value,
            "chunk_count": 0,
            "pages": set(),
        })
        entry["chunk_count"] += 1
        entry["pages"].add(c.page_number)
    return {
        "user_id": user_id,
        "documents": [
            {**d, "pages": sorted(d["pages"])}
            for d in docs.values()
        ],
    }

@app.delete("/api/v1/rag/documents/{user_id}/{doc_id}")
def rag_delete_document(user_id: str, doc_id: str):
    removed = _rag_vector_store.delete_user_document(user_id, doc_id)
    return {"user_id": user_id, "doc_id": doc_id, "chunks_removed": removed}

@app.post("/api/v1/rag/retrieve")
def rag_retrieve_evidence(payload: RAGRetrieveRequest):
    grounded = _rag_grounding_engine.ground_recommendation(
        user_id=payload.user_id,
        bullet_text=payload.query,
        bullet_id=payload.bullet_id,
        top_k=payload.top_k,
        mode=payload.mode,
    )
    return grounded.model_dump()

# =============================================================================
# BOUNDED TOOL-USING WORKFLOW ENDPOINT
# =============================================================================

class WorkflowEvaluateRequest(BaseModel):
    user_id: str = Field(default="local_user", min_length=1)
    resume_text: str = Field(..., min_length=1)
    job_description: Optional[str] = None
    mode: WorkflowMode = WorkflowMode.ORCHESTRATOR
    retrieval_mode: RetrievalMode = RetrievalMode.HYBRID
    max_steps: int = Field(default=12, ge=1, le=20)
    tool_timeout_s: float = Field(default=5.0, gt=0.05, le=30.0)
    max_retries: int = Field(default=1, ge=0, le=3)

@app.post("/api/v1/workflow/evaluate")
def workflow_evaluate(payload: WorkflowEvaluateRequest):
    orchestrator = BoundedResumeOrchestrator(
        reviewer=LLMReviewer(),
        retriever=_rag_retriever,
        max_steps=payload.max_steps,
        tool_timeout_s=payload.tool_timeout_s,
        max_retries=payload.max_retries,
    )
    result = orchestrator.run(
        user_id=payload.user_id,
        resume_text=payload.resume_text,
        job_description=payload.job_description,
        retrieval_mode=payload.retrieval_mode,
        mode=payload.mode,
    )
    return result.model_dump()

@app.get("/health")
def health_check():
    return {"status": "ok", "service": "ResumeIQ API", "version": "2.0.0"}
