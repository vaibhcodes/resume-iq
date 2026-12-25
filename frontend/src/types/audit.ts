export type ResumeSectionType =
  | 'CONTACT'
  | 'SUMMARY'
  | 'EXPERIENCE'
  | 'PROJECTS'
  | 'SKILLS'
  | 'EDUCATION'
  | 'OTHER';

export type SeverityLevel =
  | 'CRITICAL'
  | 'HIGH_IMPACT'
  | 'OPTIONAL_POLISH'
  | 'HIGH'
  | 'MEDIUM'
  | 'LOW';

export type DecisionStatus = 'PENDING' | 'ACCEPTED' | 'EDITED' | 'REJECTED';

export interface BulletItem {
  bullet_id: string;
  section_type: ResumeSectionType;
  text: string;
  word_count: number;
  has_metrics: boolean;
  action_verb?: string;
  parent_header?: string;
}

export interface ParsedResume {
  version_id: string;
  redacted_text: string;
  sections: Record<string, string>;
  bullets: BulletItem[];
  detected_skills: string[];
  reading_order_valid: boolean;
  layout_warnings: string[];
}

export interface SubScoreItem {
  category_name: string;
  max_points: number;
  earned_points: number;
  deductions_ledger: string[];
}

export interface BulletCritique {
  bullet_id?: string;
  original_text: string;
  suggested_rewrite_with_placeholders: string;
  clarifying_question: string;
  severity: SeverityLevel;
  violated_principles: string[];
  suggested_verb?: string;
  confidence_score?: number;
}

export interface XYZChecklist {
  accomplished_x: boolean;
  measured_y: boolean;
  by_doing_z: boolean;
  explanation: string;
}

export interface ProvenSkillItem {
  skill: string;
  status: 'PROVEN' | 'CLAIMED_ONLY' | 'MISSING';
  evidence_bullets: string[];
  recommendation?: string;
}

export interface SkillMatchMatrix {
  target_role_or_title: string;
  match_mode: string;
  overall_alignment_score: number;
  proven_skills: string[];
  unproven_claims: string[];
  missing_skills: string[];
  detailed_breakdown: ProvenSkillItem[];
}

export interface ContactCompleteness {
  has_email: boolean;
  has_phone: boolean;
  has_location: boolean;
  has_linkedin: boolean;
  has_github: boolean;
  missing_critical_fields: string[];
  raw_detected_name?: string;
}

export interface PIIRedactionAudit {
  emails: string[];
  phones: string[];
  urls: string[];
  addresses: string[];
}

export type ExecutionMode =
  | 'DETERMINISTIC'
  | 'LIVE_LLM'
  | 'HYBRID'
  | 'FALLBACK'
  | 'FAILED'
  | 'PARTIAL_FALLBACK'
  | 'OFFLINE_FALLBACK'
  | 'OFFLINE_NO_CLIENT';

export interface ExecutionMetadata {
  provider: string;
  requested_model: string;
  actual_execution_mode: ExecutionMode;
  fallback_used: boolean;
  failure_reason?: string | null;
  error_category?: string | null;
  retries_used?: number;
  timeout_seconds?: number | null;
  prompt_tokens?: number;
  completion_tokens?: number;
  total_tokens?: number;
  injection_signals_detected?: number;
  batch_size: number;
  batches_processed: number;
  failed_batches: number;
  bullets_total: number;
  bullets_evaluated: number;
  complete_coverage: boolean;
}

export type VerificationStatus =
  | 'SUPPORTED'
  | 'MISSING_EVIDENCE'
  | 'CANDIDATE_CONFIRMATION_REQUIRED'
  | 'UNSUPPORTED_CLAIM';

export interface EvidenceGroundingItem {
  bullet_id: string;
  recommendation: string;
  supporting_evidence: Array<Record<string, any>>;
  evidence_ids: string[];
  retrieval_method: string;
  relevant_source_text: string;
  verification_status: VerificationStatus;
  citation_validation?: {
    cited_ids: string[];
    valid_ids: string[];
    invalid_ids: string[];
    citation_correctness: number;
    all_valid: boolean;
  };
}

export interface AuditReport {
  resume_id?: number;
  audit_id?: number;
  overall_score?: number;
  composite_score: number;
  deterministic_score: number;
  deterministic_weight: number;
  llm_rubric_score: number;
  llm_weight: number;
  execution_metadata?: ExecutionMetadata;
  evidence_grounding?: EvidenceGroundingItem[];
  sub_scores: SubScoreItem[];
  bullet_critiques: BulletCritique[];
  xyz_checklists: XYZChecklist[];
  skill_match_matrix: SkillMatchMatrix;
  pii_redaction_audit: PIIRedactionAudit;
  contact_completeness: ContactCompleteness;
  scrubbed_resume_preview?: string;
  layout_warnings: string[];
}

export interface UserBulletDecision {
  id: number;
  version_id: number;
  bullet_id: string;
  original_text: string;
  suggested_rewrite: string;
  clarifying_question?: string;
  severity: string;
  status: DecisionStatus;
  final_text?: string;
  created_at?: string;
}

export interface ResumeVersion {
  id: number;
  project_id: number;
  version_number: number;
  raw_text: string;
  scrubbed_text: string;
  parsed_json: ParsedResume;
  audit_report: AuditReport;
  composite_score: number;
  created_at: string;
  bullet_decisions?: UserBulletDecision[];
}

export interface ResumeProject {
  id: number;
  title: string;
  candidate_name?: string;
  target_role?: string;
  job_description?: string;
  created_at: string;
  updated_at: string;
  versions?: ResumeVersion[];
}

export interface BulletWordDiff {
  original_text: string;
  revised_text: string;
  has_changes: boolean;
}

export interface PillarScoreDelta {
  pillar_name: string;
  base_score: number;
  target_score: number;
  delta: number;
}

export interface VersionComparison {
  base_version_id: number;
  base_version_number: number;
  base_overall_score: number;
  target_version_id: number;
  target_version_number: number;
  target_overall_score: number;
  overall_score_delta: number;
  pillar_deltas: PillarScoreDelta[];
  bullet_diffs: BulletWordDiff[];
  resolved_critiques_count: number;
  remaining_critiques_count: number;
}

export interface AuditApiResponse {
  version: ResumeVersion;
  audit: AuditReport;
  bullet_decisions: UserBulletDecision[];
}
