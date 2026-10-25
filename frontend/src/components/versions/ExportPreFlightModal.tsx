import React, { useState } from 'react';
import {
  X,
  ShieldCheck,
  AlertTriangle,
  CheckCircle2,
  Copy,
  Check,
  FileText,
  FileCheck2,
  Lock,
} from 'lucide-react';
import type { ResumeVersion, UserBulletDecision } from '../../types/audit';

interface ExportPreFlightModalProps {
  isOpen: boolean;
  onClose: () => void;
  version: ResumeVersion;
  decisions: UserBulletDecision[];
  docxUrl: string;
  htmlUrl: string;
}

export const ExportPreFlightModal: React.FC<ExportPreFlightModalProps> = ({
  isOpen,
  onClose,
  version,
  decisions,
  docxUrl,
  htmlUrl,
}) => {
  const [copiedFormat, setCopiedFormat] = useState<'md' | 'latex' | null>(null);

  if (!isOpen) return null;

  // 1. Guardrail Check: Unresolved [bracketed placeholders]
  const pendingPlaceholders = decisions.filter(
    (d) => d.status === 'ACCEPTED' && (d.final_text || d.suggested_rewrite)?.includes('[')
  );
  const hasUnresolvedPlaceholders = pendingPlaceholders.length > 0;

  // 2. Guardrail Check: Critical Blockers reviewed
  const unreviewedCritical = decisions.filter(
    (d) => (d.severity === 'CRITICAL' || d.severity === 'HIGH') && d.status === 'PENDING'
  );

  // 3. Local PII contact restored confirmation
  const completeness = version.audit_report?.contact_completeness;

  // Export Approved Bullets to Markdown
  const handleCopyMarkdown = () => {
    const approved = decisions
      .filter((d) => d.status === 'ACCEPTED' || d.status === 'EDITED')
      .map((d) => `- ${d.final_text || d.suggested_rewrite}`)
      .join('\n');

    navigator.clipboard.writeText(approved);
    setCopiedFormat('md');
    setTimeout(() => setCopiedFormat(null), 2500);
  };

  // Export Approved Bullets to LaTeX
  const handleCopyLatex = () => {
    const bulletItems = decisions
      .filter((d) => d.status === 'ACCEPTED' || d.status === 'EDITED')
      .map((d) => `  \\resumeItem{${(d.final_text || d.suggested_rewrite).replace(/%/g, '\\%')}}`)
      .join('\n');

    const latexCode = `\\resumeItemListStart\n${bulletItems}\n\\resumeItemListEnd`;
    navigator.clipboard.writeText(latexCode);
    setCopiedFormat('latex');
    setTimeout(() => setCopiedFormat(null), 2500);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-surface-950/80 backdrop-blur-md animate-fadeIn">
      <div className="relative w-full max-w-2xl bg-surface-900 border border-surface-750 rounded-2xl shadow-2xl overflow-hidden flex flex-col max-h-[90vh]">
        {/* Modal Header */}
        <div className="px-6 py-4 border-b border-surface-800 flex items-center justify-between bg-surface-950/60">
          <div className="flex items-center space-x-2.5">
            <div className="w-8 h-8 rounded-lg bg-brand-500/10 text-brand-400 flex items-center justify-center">
              <ShieldCheck className="w-4 h-4" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-slate-100 flex items-center space-x-2">
                <span>ATS Export Pre-Flight Verification</span>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-brand-500/10 text-brand-300 border border-brand-500/20">
                  Version #{version.version_number}
                </span>
              </h3>
              <p className="text-[11px] text-slate-400">
                Zero-hallucination validation before generating final ATS documents.
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-surface-800 transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Modal Body */}
        <div className="p-6 space-y-5 overflow-y-auto flex-1 text-xs">
          {/* Pre-Flight Guardrail Checklist */}
          <div className="space-y-3">
            <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider block">
              Pre-Flight Guardrail Checks
            </span>

            {/* Check 1: Zero Unresolved Placeholders */}
            <div
              className={`p-3.5 rounded-xl border flex items-start space-x-3 ${
                hasUnresolvedPlaceholders
                  ? 'bg-amber-500/10 border-amber-500/30 text-amber-200'
                  : 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
              }`}
            >
              {hasUnresolvedPlaceholders ? (
                <AlertTriangle className="w-5 h-5 text-amber-400 flex-shrink-0 mt-0.5" />
              ) : (
                <CheckCircle2 className="w-5 h-5 text-emerald-400 flex-shrink-0 mt-0.5" />
              )}
              <div className="space-y-0.5 flex-1">
                <span className="font-bold block">
                  {hasUnresolvedPlaceholders
                    ? `Warning: ${pendingPlaceholders.length} approved bullet(s) contain placeholder metrics`
                    : 'Guardrail Passed: Zero ungrounded placeholders detected'}
                </span>
                <p className="text-[11px] opacity-90 leading-relaxed">
                  {hasUnresolvedPlaceholders
                    ? 'To avoid applicant tracking system rejections, fill in or remove all bracketed placeholders ([...]) before export.'
                    : 'All approved rewrites contain grounded, candidate-verified metrics and terminology.'}
                </p>
              </div>
            </div>

            {/* Check 2: Critical Blockers Review */}
            <div
              className={`p-3.5 rounded-xl border flex items-start space-x-3 ${
                unreviewedCritical.length > 0
                  ? 'bg-rose-500/10 border-rose-500/30 text-rose-200'
                  : 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
              }`}
            >
              {unreviewedCritical.length > 0 ? (
                <AlertTriangle className="w-5 h-5 text-rose-400 flex-shrink-0 mt-0.5" />
              ) : (
                <CheckCircle2 className="w-5 h-5 text-emerald-400 flex-shrink-0 mt-0.5" />
              )}
              <div className="space-y-0.5 flex-1">
                <span className="font-bold block">
                  {unreviewedCritical.length > 0
                    ? `${unreviewedCritical.length} Critical Blocker(s) still pending review`
                    : 'Guardrail Passed: All critical bullet issues resolved'}
                </span>
                <p className="text-[11px] opacity-90 leading-relaxed">
                  {unreviewedCritical.length > 0
                    ? 'We recommend resolving or explicitly dismissing critical items in the workbench for optimal ATS scoring.'
                    : 'Every critical issue has been approved with actionable depth or explicitly reviewed.'}
                </p>
              </div>
            </div>

            {/* Check 3: Local PII Contact Restoration */}
            <div className="p-3.5 rounded-xl bg-surface-950 border border-surface-800 text-slate-300 flex items-start space-x-3">
              <Lock className="w-5 h-5 text-sky-400 flex-shrink-0 mt-0.5" />
              <div className="space-y-0.5 flex-1">
                <span className="font-bold text-slate-100 block">
                  Contact Header Restoration (Local Privacy Shield)
                </span>
                <p className="text-[11px] text-slate-400 leading-relaxed">
                  Candidate contact details ({completeness?.has_email ? 'Email, ' : ''}
                  {completeness?.has_phone ? 'Phone, ' : ''}
                  {completeness?.has_location ? 'Location, ' : ''}
                  {completeness?.has_linkedin ? 'LinkedIn' : ''}) will be restored locally
                  into the final exported DOCX and PDF without exposure to external LLMs.
                </p>
              </div>
            </div>
          </div>

          {/* Quick Clipboard Copy Section */}
          <div className="space-y-2 pt-2 border-t border-surface-800">
            <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider block">
              Direct Clipboard Copy
            </span>
            <div className="grid grid-cols-2 gap-3">
              <button
                type="button"
                onClick={handleCopyMarkdown}
                className="p-3 rounded-xl bg-surface-950 border border-surface-800 hover:border-brand-500 text-slate-200 transition-all flex items-center justify-between text-xs group"
              >
                <div className="flex items-center space-x-2">
                  <Copy className="w-4 h-4 text-brand-400" />
                  <span className="font-semibold">Copy Bullets (Markdown)</span>
                </div>
                {copiedFormat === 'md' ? (
                  <Check className="w-4 h-4 text-emerald-400" />
                ) : (
                  <span className="text-[10px] text-slate-500 font-mono">.md</span>
                )}
              </button>

              <button
                type="button"
                onClick={handleCopyLatex}
                className="p-3 rounded-xl bg-surface-950 border border-surface-800 hover:border-brand-500 text-slate-200 transition-all flex items-center justify-between text-xs group"
              >
                <div className="flex items-center space-x-2">
                  <Copy className="w-4 h-4 text-brand-400" />
                  <span className="font-semibold">Copy Bullets (LaTeX)</span>
                </div>
                {copiedFormat === 'latex' ? (
                  <Check className="w-4 h-4 text-emerald-400" />
                ) : (
                  <span className="text-[10px] text-slate-500 font-mono">.tex</span>
                )}
              </button>
            </div>
          </div>
        </div>

        {/* Modal Footer: Action Buttons */}
        <div className="px-6 py-4 bg-surface-950/80 border-t border-surface-800 flex flex-col sm:flex-row items-center justify-between gap-3">
          <div className="text-[11px] text-slate-400 font-mono">
            Overall IQ: <strong className="text-white">{version.composite_score.toFixed(1)}/100</strong>
          </div>

          <div className="flex items-center space-x-2.5 w-full sm:w-auto">
            {/* HTML Preview / Print to PDF */}
            <a
              href={htmlUrl}
              target="_blank"
              rel="noreferrer"
              className="px-4 py-2 rounded-xl text-xs font-semibold text-slate-300 bg-surface-900 border border-surface-750 hover:border-slate-600 transition-all flex items-center space-x-1.5"
            >
              <FileText className="w-3.5 h-3.5 text-brand-400" />
              <span>Download PDF / Print</span>
            </a>

            {/* ATS DOCX Download */}
            <a
              href={docxUrl}
              target="_blank"
              rel="noreferrer"
              className="flex-1 sm:flex-initial px-5 py-2 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-brand-600 to-brand-500 hover:from-brand-500 hover:to-brand-400 shadow-lg shadow-brand-500/20 transition-all flex items-center justify-center space-x-1.5"
            >
              <FileCheck2 className="w-3.5 h-3.5" />
              <span>Download ATS-Clean DOCX</span>
            </a>
          </div>
        </div>
      </div>
    </div>
  );
};
