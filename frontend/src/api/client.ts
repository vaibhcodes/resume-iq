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
};
