import React from 'react';
import {
  ChevronDown,
  ChevronUp,
  ShieldCheck,
  AlertTriangle,
  FileCode,
  Layers,
  Eye,
  CheckCircle2,
} from 'lucide-react';
import type {
  ParsedResume,
  PIIRedactionAudit,
  ContactCompleteness,
} from '../../types/audit';

interface ParserInspectorDrawerProps {
  isOpen: boolean;
  onToggle: () => void;
  parsedResume?: ParsedResume;
  piiAudit?: PIIRedactionAudit;
  contactCompleteness?: ContactCompleteness;
  layoutWarnings?: string[];
  scrubbedPreview?: string;
}

export const ParserInspectorDrawer: React.FC<ParserInspectorDrawerProps> = ({
  isOpen,
  onToggle,
  parsedResume,
  piiAudit,
  contactCompleteness,
  layoutWarnings = [],
  scrubbedPreview,
}) => {
  // Aggregate bullet count per section
  const sectionCounts: Record<string, number> = {
    EXPERIENCE: 0,
    PROJECTS: 0,
    SKILLS: 0,
    EDUCATION: 0,
    OTHER: 0,
  };

  if (parsedResume?.bullets) {
    parsedResume.bullets.forEach((b) => {
      const sec = b.section_type || 'OTHER';
      sectionCounts[sec] = (sectionCounts[sec] || 0) + 1;
    });
  }

  const totalRedacted =
    (piiAudit?.emails?.length || 0) +
    (piiAudit?.phones?.length || 0) +
    (piiAudit?.urls?.length || 0) +
    (piiAudit?.addresses?.length || 0);

  return (
    <div className="audit-card overflow-hidden">
      {/* Header Bar toggles the accordion */}
      <button
        type="button"
        onClick={onToggle}
        className="w-full px-5 py-4 flex items-center justify-between text-left hover:bg-surface-850/50 transition-colors"
      >
        <div className="flex items-center space-x-2.5">
          <div className="w-8 h-8 rounded-lg bg-brand-500/10 text-brand-400 flex items-center justify-center">
            <Eye className="w-4 h-4" />
          </div>
          <div>
            <h4 className="text-xs font-bold text-slate-100 flex items-center space-x-2">
              <span>What the Machine Parser Sees</span>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-surface-800 text-brand-300 border border-surface-700">
                Parser Inspector
              </span>
            </h4>
            <p className="text-[11px] text-slate-400">
              ATS layout hygiene warnings, local Privacy Shield audit, and segmented section counts.
            </p>
          </div>
        </div>

        <div className="flex items-center space-x-3">
          {layoutWarnings.length > 0 && (
            <span className="px-2 py-0.5 rounded-md text-[10px] font-bold bg-amber-500/15 text-amber-300 border border-amber-500/30 flex items-center space-x-1">
              <AlertTriangle className="w-3 h-3" />
              <span>{layoutWarnings.length} Warnings</span>
            </span>
          )}
          {isOpen ? (
            <ChevronUp className="w-4 h-4 text-slate-400" />
          ) : (
            <ChevronDown className="w-4 h-4 text-slate-400" />
          )}
        </div>
      </button>

      {/* Drawer Content */}
      {isOpen && (
        <div className="px-5 pb-5 pt-2 border-t border-surface-800/80 space-y-4 text-xs">
          {/* 1. Layout Hygiene Warnings */}
          <div className="space-y-1.5">
            <span className="text-[11px] font-semibold text-slate-300 uppercase tracking-wider block">
              Layout & Multi-Column Hygiene
            </span>
            {layoutWarnings.length > 0 ? (
              <div className="space-y-1.5">
                {layoutWarnings.map((warn, wIdx) => (
                  <div
                    key={wIdx}
                    className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/20 text-amber-300 flex items-start space-x-2"
                  >
                    <AlertTriangle className="w-4 h-4 flex-shrink-0 mt-0.5 text-amber-400" />
                    <span>{warn}</span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-emerald-300 flex items-center space-x-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                <span>Single-column, linear reading order confirmed. No layout collision detected.</span>
              </div>
            )}
          </div>

          {/* 2. Privacy Shield Summary */}
          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-semibold text-slate-300 uppercase tracking-wider flex items-center space-x-1">
                <ShieldCheck className="w-3.5 h-3.5 text-sky-400" />
                <span>Local Privacy Shield</span>
              </span>
              <span className="text-[10px] text-slate-400 font-mono">
                {totalRedacted} PII field(s) sanitized locally before API transmission
              </span>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center">
              <div className="bg-surface-950/70 border border-surface-800 p-2.5 rounded-lg">
                <span className="text-[10px] text-slate-500 block">Emails Stripped</span>
                <span className="text-sm font-mono font-bold text-sky-400">
                  {piiAudit?.emails?.length || 0}
                </span>
                <span className="text-[9px] text-slate-500 font-mono block mt-0.5">[EMAIL_REDACTED]</span>
              </div>
              <div className="bg-surface-950/70 border border-surface-800 p-2.5 rounded-lg">
                <span className="text-[10px] text-slate-500 block">Phones Stripped</span>
                <span className="text-sm font-mono font-bold text-sky-400">
                  {piiAudit?.phones?.length || 0}
                </span>
                <span className="text-[9px] text-slate-500 font-mono block mt-0.5">[PHONE_REDACTED]</span>
              </div>
              <div className="bg-surface-950/70 border border-surface-800 p-2.5 rounded-lg">
                <span className="text-[10px] text-slate-500 block">URLs Protected</span>
                <span className="text-sm font-mono font-bold text-sky-400">
                  {piiAudit?.urls?.length || 0}
                </span>
                <span className="text-[9px] text-slate-500 font-mono block mt-0.5">[URL_REDACTED]</span>
              </div>
              <div className="bg-surface-950/70 border border-surface-800 p-2.5 rounded-lg">
                <span className="text-[10px] text-slate-500 block">Addresses Cleared</span>
                <span className="text-sm font-mono font-bold text-sky-400">
                  {piiAudit?.addresses?.length || 0}
                </span>
                <span className="text-[9px] text-slate-500 font-mono block mt-0.5">[ADDRESS_REDACTED]</span>
              </div>
            </div>

            {contactCompleteness && (
              <div className="pt-2 flex flex-wrap gap-2 text-[11px] text-slate-400 items-center justify-between border-t border-surface-800/60 mt-2">
                <span>Contact Headers Checked:</span>
                <div className="flex items-center space-x-2.5">
                  <span className={contactCompleteness.has_email ? 'text-emerald-400' : 'text-slate-600'}>
                    ✓ Email
                  </span>
                  <span className={contactCompleteness.has_phone ? 'text-emerald-400' : 'text-slate-600'}>
                    ✓ Phone
                  </span>
                  <span className={contactCompleteness.has_linkedin ? 'text-emerald-400' : 'text-slate-600'}>
                    ✓ LinkedIn
                  </span>
                  <span className={contactCompleteness.has_location ? 'text-emerald-400' : 'text-slate-600'}>
                    ✓ Location
                  </span>
                </div>
              </div>
            )}
          </div>

          {/* 3. Segmented Section Pills */}
          <div className="space-y-1.5 pt-1">
            <span className="text-[11px] font-semibold text-slate-300 uppercase tracking-wider flex items-center space-x-1">
              <Layers className="w-3.5 h-3.5 text-brand-400" />
              <span>Extracted Section Bullets</span>
            </span>

            <div className="flex flex-wrap gap-2">
              <span className="px-3 py-1 rounded-lg text-xs font-medium bg-surface-950 border border-surface-750 text-slate-200">
                <strong className="text-brand-400 font-mono mr-1">
                  {sectionCounts.EXPERIENCE || 0}
                </strong>{' '}
                Experience Bullets
              </span>
              <span className="px-3 py-1 rounded-lg text-xs font-medium bg-surface-950 border border-surface-750 text-slate-200">
                <strong className="text-brand-400 font-mono mr-1">
                  {sectionCounts.PROJECTS || 0}
                </strong>{' '}
                Project Bullets
              </span>
              <span className="px-3 py-1 rounded-lg text-xs font-medium bg-surface-950 border border-surface-750 text-slate-200">
                <strong className="text-brand-400 font-mono mr-1">
                  {sectionCounts.SKILLS || 0}
                </strong>{' '}
                Skills Extracted
              </span>
              {sectionCounts.EDUCATION > 0 && (
                <span className="px-3 py-1 rounded-lg text-xs font-medium bg-surface-950 border border-surface-750 text-slate-200">
                  <strong className="text-brand-400 font-mono mr-1">
                    {sectionCounts.EDUCATION}
                  </strong>{' '}
                  Education Entries
                </span>
              )}
            </div>
          </div>

          {/* 4. Scrubbed Text Preview (Optional Collapsible snippet) */}
          {scrubbedPreview && (
            <div className="space-y-1 pt-1">
              <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider flex items-center space-x-1">
                <FileCode className="w-3.5 h-3.5 text-slate-400" />
                <span>Scrubbed Text Excerpt</span>
              </span>
              <pre className="p-3 rounded-lg bg-surface-950 border border-surface-800 text-[10px] font-mono text-slate-300 max-h-32 overflow-y-auto whitespace-pre-wrap selection:bg-brand-500/20">
                {scrubbedPreview.slice(0, 500)}...
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
