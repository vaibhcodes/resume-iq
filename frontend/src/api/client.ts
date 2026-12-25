import axios from 'axios';
import type {
  ResumeProject,
  AuditApiResponse,
  UserBulletDecision,
  VersionComparison,
  DecisionStatus,
} from '../types/audit';

// Using relative path so Vite proxy forwards requests to http://localhost:8000
const API_BASE = '';

export const apiClient = axios.create({
  baseURL: API_BASE,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const api = {
  /**
   * Check FastAPI backend connectivity
   */
  checkHealth: async (): Promise<{ status: string; service: string; version: string }> => {
    const res = await apiClient.get('/health');
    return res.data;
  },

  /**
   * Create a new project container
   */
  createProject: async (data: {
    title: string;
    candidate_name?: string;
    target_role?: string;
    job_description?: string;
  }): Promise<ResumeProject> => {
    const res = await apiClient.post('/api/v1/projects', data);
    return res.data;
  },

  /**
   * List all projects
   */
  listProjects: async (): Promise<ResumeProject[]> => {
    const res = await apiClient.get('/api/v1/projects');
    return res.data;
  },

  /**
   * Get project details and all versions
   */
  getProject: async (projectId: number): Promise<{ project: ResumeProject; versions: any[] }> => {
    const res = await apiClient.get(`/api/v1/projects/${projectId}`);
    return res.data;
  },

  /**
   * Upload resume document (PDF or DOCX) for parsing & auditing
   */
  uploadDocumentAudit: async (
    file: File,
    mode: string = 'GENERAL',
    targetRole?: string,
    jobDescription?: string
  ): Promise<any> => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('mode', mode);
    if (targetRole) formData.append('target_role', targetRole);
    if (jobDescription) formData.append('job_description', jobDescription);

    const res = await apiClient.post('/api/v1/audit/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return res.data;
  },

  /**
   * Run a version audit on a project with raw text
   */
  runVersionAudit: async (
    projectId: number,
    data: {
      resume_text: string;
      mode: string;
      target_role?: string;
      job_description?: string;
    }
  ): Promise<AuditApiResponse> => {
    const res = await apiClient.post(`/api/v1/projects/${projectId}/versions/audit`, data);
    return res.data;
  },

  /**
   * Run a version audit on a project by uploading a file
   */
  uploadProjectVersion: async (
    projectId: number,
    file: File,
    mode: string = 'GENERAL',
    targetRole?: string,
    jobDescription?: string
  ): Promise<AuditApiResponse> => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('mode', mode);
    if (targetRole) formData.append('target_role', targetRole);
    if (jobDescription) formData.append('job_description', jobDescription);

    const res = await apiClient.post(`/api/v1/projects/${projectId}/versions/upload`, formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return res.data;
  },

  /**
   * Update bullet decision (ACCEPTED, EDITED, REJECTED)
   */
  updateBulletDecision: async (
    versionId: number,
    decisionId: number,
    data: {
      status: DecisionStatus;
      final_text?: string;
    }
  ): Promise<UserBulletDecision> => {
    const res = await apiClient.post(
      `/api/v1/versions/${versionId}/decisions/${decisionId}`,
      data
    );
    return res.data;
  },

  /**
   * Re-score version draft with user overrides and create new ResumeVersion
   */
  rescoreVersion: async (
    versionId: number,
    bulletOverrides: Record<string, string> = {}
  ): Promise<any> => {
    const res = await apiClient.post(`/api/v1/versions/${versionId}/rescore`, {
      bullet_overrides: bulletOverrides,
    });
    return res.data;
  },

  /**
   * Compare two resume versions (deltas & word diffs)
   */
  compareVersions: async (baseId: number, targetId: number): Promise<VersionComparison> => {
    const res = await apiClient.get(`/api/v1/versions/diff?base_id=${baseId}&target_id=${targetId}`);
    return res.data;
  },

  /**
   * Get direct download link for ATS Resume DOCX
   */
  getExportDocxUrl: (versionId: number, strict: boolean = false): string => {
    return `/api/v1/versions/${versionId}/export/docx?strict=${strict}`;
  },

  /**
   * Get direct download link for Executive Audit Report DOCX
   */
  getAuditReportDocxUrl: (auditId: number): string => {
    return `/api/v1/export/docx/${auditId}`;
  },

  /**
   * Get HTML summary export URL
   */
  getExportHtmlUrl: (versionId: number): string => {
    return `/api/v1/versions/${versionId}/export/html`;
  },

  /**
   * Verify skill-to-evidence alignment against a job description (Phase 04)
   */
  verifySkillEvidence: async (resumeText: string, jobDescription: string = ''): Promise<any> => {
    const res = await apiClient.post('/api/v1/skills/verify-evidence', {
      resume_text: resumeText,
      job_description: jobDescription,
    });
    return res.data;
  },

  /**
   * Ingest candidate-owned supporting evidence document (requires explicit permission)
   */
  ingestEvidenceDocument: async (payload: {
    user_id: string;
    doc_id: string;
    source_name: string;
    doc_type: string;
    pages: Record<number, string>;
    permission_confirmed: boolean;
  }): Promise<any> => {
    const res = await apiClient.post('/api/v1/rag/documents/ingest', payload);
    return res.data;
  },

  /**
   * Retrieve supporting evidence for a bullet or JD requirement
   */
  retrieveEvidence: async (payload: {
    user_id: string;
    query: string;
    top_k?: number;
    mode?: 'exact_alias' | 'keyword' | 'dense' | 'hybrid' | 'rrf';
  }): Promise<any> => {
    const res = await apiClient.post('/api/v1/rag/retrieve', payload);
    return res.data;
  },

  /**
   * Run bounded tool-using workflow with observable execution logs
   */
  runBoundedWorkflow: async (payload: {
    user_id: string;
    resume_text: string;
    job_description?: string;
    mode?: 'orchestrator' | 'fixed_pipeline';
    retrieval_mode?: 'keyword' | 'dense' | 'hybrid';
    max_steps?: number;
  }): Promise<any> => {
    const res = await apiClient.post('/api/v1/workflow/evaluate', payload);
    return res.data;
  },
};
