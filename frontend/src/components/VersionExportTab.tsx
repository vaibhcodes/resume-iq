import React, { useState } from 'react';
import {
  Download,
  FileCheck,
  FileText,
  Globe,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import type { ResumeVersion, VersionComparison } from '../types/audit';
import { api } from '../api/client';
import { VersionDiffView } from './versions/VersionDiffView';
import { ExportPreFlightModal } from './versions/ExportPreFlightModal';

interface VersionExportTabProps {
  currentVersion: ResumeVersion;
  projectVersions: ResumeVersion[];
  onRescore: () => Promise<void>;
  isRescoring: boolean;
}

export const VersionExportTab: React.FC<VersionExportTabProps> = ({
  currentVersion,
  projectVersions,
  onRescore,
  isRescoring,
}) => {
  const [diffReport, setDiffReport] = useState<VersionComparison | null>(null);
  const [isDiffing, setIsDiffing] = useState<boolean>(false);
  const [isPreFlightOpen, setIsPreFlightOpen] = useState<boolean>(false);

  const handleRunDiff = async (baseId: number, targetId: number) => {
    setIsDiffing(true);
    try {
      const data = await api.compareVersions(baseId, targetId);
      setDiffReport(data);
    } catch (err) {
      console.error('Diff error:', err);
    } finally {
      setIsDiffing(false);
    }
  };

  const decisions = currentVersion.bullet_decisions || [];

  return (
    <div className="space-y-6">
      {/* 1. Re-score Hero Action Banner */}
      <div className="audit-card p-6 shadow-xl flex flex-col md:flex-row items-center justify-between gap-6 border-brand-500/20">
        <div className="space-y-1">
          <div className="flex items-center space-x-2">
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-brand-500/10 text-brand-400 border border-brand-500/30">
              Active Draft: Version #{currentVersion.version_number}
            </span>
            <span className="text-xs text-slate-400">
              Current IQ Score:{' '}
              <strong className="text-white font-mono text-sm">
                {currentVersion.composite_score.toFixed(1)}/100
              </strong>
            </span>
          </div>
          <h3 className="text-base font-bold text-slate-100 flex items-center space-x-2">
            <Sparkles className="w-4 h-4 text-brand-400" />
            <span>Re-Score Revised Draft with Approved Bullets</span>
          </h3>
          <p className="text-xs text-slate-400 max-w-xl">
            Saves your approved rewrites and recalculates the 6-pillar rubric deterministically in Python to verify score progression.
          </p>
        </div>

        <button
          type="button"
          onClick={onRescore}
          disabled={isRescoring}
          className="w-full md:w-auto px-6 py-3.5 rounded-xl font-bold text-xs uppercase tracking-wider text-white bg-gradient-to-r from-brand-600 via-brand-500 to-sky-500 hover:from-brand-500 hover:to-sky-400 active:scale-95 disabled:opacity-50 shadow-lg shadow-brand-500/20 flex items-center justify-center space-x-2 flex-shrink-0 transition-all cursor-pointer"
        >
          <RefreshCw className={`w-4 h-4 ${isRescoring ? 'animate-spin' : ''}`} />
          <span>{isRescoring ? 'Re-scoring Draft...' : 'Save & Re-Score Draft'}</span>
        </button>
      </div>

      {/* 2. Version Comparison View */}
      <VersionDiffView
        versions={projectVersions}
        currentVersion={currentVersion}
        diffReport={diffReport}
        onRunDiff={handleRunDiff}
        isDiffing={isDiffing}
      />

      {/* 3. Export Launch Bar */}
      <div className="audit-card p-6 shadow-xl space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h3 className="text-sm font-bold text-slate-100 flex items-center space-x-2">
              <ShieldCheck className="w-4 h-4 text-brand-400" />
              <span>ATS Resume & Executive Report Export</span>
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Strict ATS single-column Word document, PDF view, and executive rubric report.
            </p>
          </div>

          <button
            type="button"
            onClick={() => setIsPreFlightOpen(true)}
            className="px-5 py-2.5 rounded-xl text-xs font-bold uppercase tracking-wider text-white bg-emerald-600 hover:bg-emerald-500 active:scale-95 shadow-md shadow-emerald-600/20 flex items-center justify-center space-x-2 transition-all cursor-pointer"
          >
            <Download className="w-4 h-4" />
            <span>Launch Pre-Flight Safe Export</span>
          </button>
        </div>

        {/* Quick Links */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2">
          <div className="p-4 rounded-xl bg-surface-950/70 border border-surface-800 space-y-2 flex flex-col justify-between">
            <div>
              <div className="w-7 h-7 rounded-lg bg-brand-500/10 text-brand-400 flex items-center justify-center mb-1.5">
                <FileCheck className="w-3.5 h-3.5" />
              </div>
              <h4 className="text-xs font-bold text-slate-200">ATS Resume (.docx)</h4>
              <p className="text-[11px] text-slate-400">Single-column Word doc for ATS parsers.</p>
            </div>
            <a
              href={api.getExportDocxUrl(currentVersion.id, false)}
              target="_blank"
              rel="noreferrer"
              className="w-full py-2 px-3 rounded-lg text-xs font-semibold text-center text-white bg-brand-600 hover:bg-brand-500 transition-all flex items-center justify-center space-x-1"
            >
              <Download className="w-3 h-3" />
              <span>Download Word Doc</span>
            </a>
          </div>

          <div className="p-4 rounded-xl bg-surface-950/70 border border-surface-800 space-y-2 flex flex-col justify-between">
            <div>
              <div className="w-7 h-7 rounded-lg bg-sky-500/10 text-sky-400 flex items-center justify-center mb-1.5">
                <FileText className="w-3.5 h-3.5" />
              </div>
              <h4 className="text-xs font-bold text-slate-200">Audit Report (.docx)</h4>
              <p className="text-[11px] text-slate-400">Itemized deductions & 6-pillar score sheet.</p>
            </div>
            <a
              href={api.getAuditReportDocxUrl(currentVersion.audit_report?.audit_id || 1)}
              target="_blank"
              rel="noreferrer"
              className="w-full py-2 px-3 rounded-lg text-xs font-semibold text-center text-slate-300 bg-surface-900 border border-surface-750 hover:border-surface-600 transition-all flex items-center justify-center space-x-1"
            >
              <Download className="w-3 h-3" />
              <span>Download Report</span>
            </a>
          </div>

          <div className="p-4 rounded-xl bg-surface-950/70 border border-surface-800 space-y-2 flex flex-col justify-between">
            <div>
              <div className="w-7 h-7 rounded-lg bg-emerald-500/10 text-emerald-400 flex items-center justify-center mb-1.5">
                <Globe className="w-3.5 h-3.5" />
              </div>
              <h4 className="text-xs font-bold text-slate-200">Web Preview</h4>
              <p className="text-[11px] text-slate-400">Clean HTML format ready for browser print.</p>
            </div>
            <a
              href={api.getExportHtmlUrl(currentVersion.id)}
              target="_blank"
              rel="noreferrer"
              className="w-full py-2 px-3 rounded-lg text-xs font-semibold text-center text-slate-300 bg-surface-900 border border-surface-750 hover:border-surface-600 transition-all flex items-center justify-center space-x-1"
            >
              <Globe className="w-3 h-3" />
              <span>View HTML Summary</span>
            </a>
          </div>
        </div>
      </div>

      {/* Pre-Flight Modal */}
      <ExportPreFlightModal
        isOpen={isPreFlightOpen}
        onClose={() => setIsPreFlightOpen(false)}
        version={currentVersion}
        decisions={decisions}
        docxUrl={api.getExportDocxUrl(currentVersion.id, false)}
        htmlUrl={api.getExportHtmlUrl(currentVersion.id)}
      />
    </div>
  );
};
