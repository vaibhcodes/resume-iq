import React, { useState, useEffect } from 'react';
import {
  FileText,
  BarChart3,
  CheckSquare,
  GitBranch,
  FileSearch,
  AlertCircle,
} from 'lucide-react';
import { Header } from './components/Header';
import { UploadTab } from './components/UploadTab';
import { ScoreMatrixTab } from './components/ScoreMatrixTab';
import { BulletReviewTab } from './components/BulletReviewTab';
import { VersionExportTab } from './components/VersionExportTab';
import { ExecutionStatusBanner } from './components/ExecutionStatusBanner';
import { EvidenceExplorerPanel } from './components/EvidenceExplorerPanel';
import { api } from './api/client';
import type {
  ResumeProject,
  ResumeVersion,
  AuditReport,
  UserBulletDecision,
  DecisionStatus,
} from './types/audit';

const SAMPLE_RESUME_TEXT = `Alex Rivera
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
Python, FastAPI, PostgreSQL, Redis, Kubernetes, Docker, Go, Kafka, Cassandra`;

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'upload' | 'matrix' | 'evidence' | 'workbench' | 'export'>('upload');
  const [isBackendConnected, setIsBackendConnected] = useState<boolean>(false);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [isRescoring, setIsRescoring] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [project, setProject] = useState<ResumeProject | null>(null);
  const [currentVersion, setCurrentVersion] = useState<ResumeVersion | null>(null);
  const [projectVersions, setProjectVersions] = useState<ResumeVersion[]>([]);
  const [auditData, setAuditData] = useState<AuditReport | null>(null);
  const [bulletDecisions, setBulletDecisions] = useState<UserBulletDecision[]>([]);
  const [activeFilename, setActiveFilename] = useState<string>('sample_resume.pdf');

  // Health Check Backend
  useEffect(() => {
    const checkApi = async () => {
      try {
        const data = await api.checkHealth();
        if (data.status === 'ok') {
          setIsBackendConnected(true);
        }
      } catch (err) {
        setIsBackendConnected(false);
      }
    };
    checkApi();
    const interval = setInterval(checkApi, 10000);
    return () => clearInterval(interval);
  }, []);

  // Run Comprehensive Audit
  const handleRunAudit = async (options: {
    file?: File;
    text?: string;
    mode: string;
    targetRole?: string;
    jobDescription?: string;
  }) => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      if (options.file) {
        setActiveFilename(options.file.name);
      } else {
        setActiveFilename('Alex_Rivera_Resume.txt');
      }

      // 1. Create or ensure project
      const proj = await api.createProject({
        title: `${options.targetRole || 'Engineering'} Audit`,
        candidate_name: 'Alex Rivera',
        target_role: options.targetRole,
        job_description: options.jobDescription,
      });
      setProject(proj);

      // 2. Run Version Audit
      let auditResp;
      if (options.file) {
        auditResp = await api.uploadProjectVersion(
          proj.id,
          options.file,
          options.mode,
          options.targetRole,
          options.jobDescription
        );
      } else {
        auditResp = await api.runVersionAudit(proj.id, {
          resume_text: options.text || SAMPLE_RESUME_TEXT,
          mode: options.mode,
          target_role: options.targetRole,
          job_description: options.jobDescription,
        });
      }

      setCurrentVersion(auditResp.version);
      setAuditData(auditResp.audit);
      setBulletDecisions(auditResp.bullet_decisions || []);
      setProjectVersions([auditResp.version]);

      // Automatically transition to Score Matrix tab
      setActiveTab('matrix');
    } catch (err: any) {
      console.error('Audit failed:', err);
      setErrorMessage(
        err.response?.data?.detail || err.message || 'Failed to complete audit with backend.'
      );
    } finally {
      setIsLoading(false);
    }
  };

  // Switch between versions from top navbar dropdown
  const handleSelectVersion = (versionId: number) => {
    const selected = projectVersions.find((v) => v.id === versionId);
    if (selected) {
      setCurrentVersion(selected);
      setAuditData(selected.audit_report);
      setBulletDecisions(selected.bullet_decisions || []);
    }
  };

  // Update bullet decision in workbench
  const handleUpdateDecision = async (
    decisionId: number,
    status: DecisionStatus,
    finalText?: string
  ) => {
    if (!currentVersion) return;
    try {
      const updated = await api.updateBulletDecision(currentVersion.id, decisionId, {
        status,
        final_text: finalText,
      });

      setBulletDecisions((prev) =>
        prev.map((d) => (d.id === decisionId ? { ...d, ...updated } : d))
      );
    } catch (err: any) {
      console.error('Failed to update decision:', err);
      setErrorMessage('Failed to persist bullet decision.');
    }
  };

  // Re-score Draft
  const handleRescore = async () => {
    if (!currentVersion || !project) return;
    setIsRescoring(true);
    setErrorMessage(null);
    try {
      const overrides: Record<string, string> = {};
      bulletDecisions.forEach((d) => {
        if (d.status === 'ACCEPTED' || d.status === 'EDITED') {
          overrides[d.bullet_id] = d.final_text || d.suggested_rewrite;
        } else if (d.status === 'REJECTED') {
          overrides[d.bullet_id] = d.original_text;
        }
      });

      const res = await api.rescoreVersion(currentVersion.id, overrides);
      const newV: ResumeVersion = res.new_version;
      const newAudit: AuditReport = res.audit;

      setCurrentVersion(newV);
      setAuditData(newAudit);
      setBulletDecisions(newV.bullet_decisions || []);
      setProjectVersions((prev) => [...prev, newV]);
    } catch (err: any) {
      console.error('Rescore failed:', err);
      setErrorMessage(
        err.response?.data?.detail || err.message || 'Error occurred while re-scoring draft.'
      );
    } finally {
      setIsRescoring(false);
    }
  };

  const navTabs = [
    { id: 'upload', label: '1. Upload & Configure', icon: FileText, disabled: false },
    { id: 'matrix', label: '2. Score & Skill Matrix', icon: BarChart3, disabled: !auditData },
    { id: 'evidence', label: '3. Evidence Explorer', icon: FileSearch, disabled: !auditData },
    { id: 'workbench', label: '4. Bullet Review', icon: CheckSquare, disabled: !auditData },
    { id: 'export', label: '5. Version Diff & Export', icon: GitBranch, disabled: !currentVersion },
  ];

  return (
    <div className="min-h-screen bg-[#F8FAFC] text-[#0F172A] flex flex-col font-sans">
      {/* Sticky Header */}
      <Header
        isBackendConnected={isBackendConnected}
        activeFilename={activeFilename}
        versions={projectVersions}
        selectedVersionId={currentVersion?.id}
        onSelectVersion={handleSelectVersion}
        currentScore={auditData?.composite_score}
      />

      {/* Main Container */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-5">
        {!isBackendConnected && (
          <div
            role="status"
            className="bg-amber-50 border border-amber-300 rounded-xl px-4 py-3 text-xs text-amber-900"
          >
            Backend API is currently unreachable. Start FastAPI on port 8000 to run audits.
          </div>
        )}

        {/* Error notification banner */}
        {errorMessage && (
          <div
            role="alert"
            className="bg-red-50 border border-red-300 rounded-xl p-4 flex items-center justify-between text-red-900 text-xs"
          >
            <div className="flex items-center space-x-2">
              <AlertCircle className="w-4 h-4 flex-shrink-0 text-red-700" aria-hidden="true" />
              <span>{errorMessage}</span>
            </div>
            <button
              onClick={() => setErrorMessage(null)}
              className="text-red-800 hover:underline text-xs ml-4 font-medium"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* Explicit Execution Mode Banner */}
        {auditData?.execution_metadata && (
          <ExecutionStatusBanner metadata={auditData.execution_metadata} />
        )}

        {/* Accessible Tab Navigation Bar */}
        <nav
          aria-label="ResumeIQ workspace views"
          className="flex border-b border-slate-200 space-x-2 overflow-x-auto pb-2"
        >
          {navTabs.map((tab) => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                aria-current={isActive ? 'page' : undefined}
                disabled={tab.disabled}
                onClick={() => setActiveTab(tab.id as any)}
                className={`flex items-center space-x-2 py-2 px-3.5 rounded-lg text-xs font-semibold whitespace-nowrap transition-colors ${
                  isActive
                    ? 'bg-[#0F172A] text-white'
                    : tab.disabled
                    ? 'opacity-40 cursor-not-allowed text-slate-500'
                    : 'text-[#475569] hover:text-[#0F172A] hover:bg-slate-200/70'
                }`}
              >
                <Icon className="w-4 h-4" aria-hidden="true" />
                <span>{tab.label}</span>
                {tab.id === 'workbench' && bulletDecisions.length > 0 && (
                  <span className="ml-1 px-1.5 py-0.5 rounded-full text-[10px] bg-blue-100 text-blue-800 border border-blue-200">
                    {bulletDecisions.length}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        {/* Tab View Routing */}
        <div className="pt-2">
          {activeTab === 'upload' && (
            <UploadTab
              onRunAudit={handleRunAudit}
              isLoading={isLoading}
              piiAudit={auditData?.pii_redaction_audit}
              contactCompleteness={auditData?.contact_completeness}
              sampleResumeText={SAMPLE_RESUME_TEXT}
              parsedResume={currentVersion?.parsed_json}
              layoutWarnings={auditData?.layout_warnings}
              scrubbedPreview={auditData?.scrubbed_resume_preview}
            />
          )}

          {activeTab === 'matrix' && auditData && (
            <ScoreMatrixTab
              auditData={auditData}
              parsedBullets={currentVersion?.parsed_json?.bullets}
              onJumpToBullets={(_severity) => {
                setActiveTab('workbench');
              }}
            />
          )}

          {activeTab === 'evidence' && auditData && (
            <EvidenceExplorerPanel items={auditData.evidence_grounding} />
          )}

          {activeTab === 'workbench' && (
            <BulletReviewTab
              decisions={bulletDecisions}
              critiques={auditData?.bullet_critiques}
              xyzChecklists={auditData?.xyz_checklists}
              parsedBullets={currentVersion?.parsed_json?.bullets}
              onUpdateDecision={handleUpdateDecision}
              versionId={currentVersion?.id}
            />
          )}

          {activeTab === 'export' && currentVersion && (
            <VersionExportTab
              currentVersion={currentVersion}
              projectVersions={projectVersions}
              onRescore={handleRescore}
              isRescoring={isRescoring}
            />
          )}
        </div>
      </main>
    </div>
  );
};

export default App;
