import React from 'react';
import {
  FileText,
  ShieldCheck,
  Lock,
  ChevronDown,
  Layers,
  Sparkles,
} from 'lucide-react';
import type { ResumeVersion } from '../types/audit';

interface HeaderProps {
  isBackendConnected: boolean;
  activeFilename?: string;
  versions: ResumeVersion[];
  selectedVersionId?: number;
  onSelectVersion: (versionId: number) => void;
  currentScore?: number;
}

export const Header: React.FC<HeaderProps> = ({
  isBackendConnected,
  activeFilename = 'Alex_Rivera_Resume.pdf',
  versions,
  selectedVersionId,
  onSelectVersion,
  currentScore,
}) => {
  const getScoreBadgeColor = (score?: number) => {
    if (score === undefined) return 'bg-surface-800 text-slate-400 border-surface-700';
    if (score >= 80) return 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30';
    if (score >= 60) return 'bg-amber-500/10 text-amber-400 border-amber-500/30';
    return 'bg-rose-500/10 text-rose-400 border-rose-500/30';
  };

  return (
    <header className="border-b border-surface-800 bg-surface-950/80 backdrop-blur-xl sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        {/* Left: Brand Identity */}
        <div className="flex items-center space-x-3">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-brand-600 via-brand-500 to-sky-400 flex items-center justify-center shadow-lg shadow-brand-500/20 ring-1 ring-white/10">
            <Sparkles className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <span className="text-lg font-extrabold tracking-tight bg-gradient-to-r from-white via-slate-200 to-slate-400 bg-clip-text text-transparent">
                ResumeIQ
              </span>
              <span className="text-[10px] px-2 py-0.5 rounded-full bg-brand-500/10 text-brand-400 border border-brand-500/20 font-bold uppercase tracking-wider">
                Production
              </span>
            </div>
            <p className="text-[11px] text-slate-500 hidden md:block">
              Zero-Hallucination Resume Auditor & Deterministic Optimizer
            </p>
          </div>
        </div>

        {/* Center: Active Document & Version Selector Dropdown */}
        <div className="hidden lg:flex items-center space-x-3 bg-surface-900/60 border border-surface-800 px-3 py-1.5 rounded-xl">
          <div className="flex items-center space-x-2 text-xs text-slate-300">
            <FileText className="w-3.5 h-3.5 text-brand-400" />
            <span className="font-medium max-w-[150px] truncate" title={activeFilename}>
              {activeFilename}
            </span>
          </div>

          <div className="h-4 w-px bg-surface-800" />

          {/* Version Selector Dropdown */}
          <div className="relative flex items-center">
            <Layers className="w-3.5 h-3.5 text-slate-400 mr-1.5" />
            <select
              value={selectedVersionId || ''}
              onChange={(e) => onSelectVersion(Number(e.target.value))}
              disabled={versions.length === 0}
              className="bg-transparent text-xs font-mono font-medium text-slate-200 pr-6 pl-1 py-0.5 appearance-none focus:outline-none cursor-pointer disabled:opacity-50"
            >
              {versions.length > 0 ? (
                versions.map((v) => (
                  <option key={v.id} value={v.id} className="bg-surface-900 text-slate-200">
                    Version #{v.version_number} (Score: {v.composite_score.toFixed(1)})
                  </option>
                ))
              ) : (
                <option value="" className="bg-surface-900 text-slate-400">
                  Version #1 (Draft)
                </option>
              )}
            </select>
            <ChevronDown className="w-3 h-3 text-slate-400 absolute right-0 pointer-events-none" />
          </div>
        </div>

        {/* Right: Guardrails, Score Badge & Backend Status */}
        <div className="flex items-center space-x-3">
          {/* Strict Safety Guardrail Badges */}
          <div className="hidden sm:flex items-center space-x-2">
            <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
              <ShieldCheck className="w-3 h-3 mr-1" />
              Audit, Never Fabricate
            </span>
            <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium bg-sky-500/10 text-sky-400 border border-sky-500/20">
              <Lock className="w-3 h-3 mr-1" />
              Local PII Scrub
            </span>
          </div>

          {/* Current Score Badge */}
          {currentScore !== undefined && (
            <div
              className={`flex items-center space-x-1.5 px-3 py-1 rounded-xl border text-xs font-mono font-bold shadow-sm ${getScoreBadgeColor(
                currentScore
              )}`}
            >
              <span className="text-[10px] font-sans font-medium opacity-80 uppercase tracking-wider">
                Score:
              </span>
              <span>{currentScore.toFixed(1)}</span>
            </div>
          )}

          {/* Backend Connectivity Status */}
          <div className="flex items-center space-x-1.5 pl-2 border-l border-surface-800">
            <span
              className={`w-2 h-2 rounded-full ${
                isBackendConnected ? 'bg-emerald-400 shadow-sm shadow-emerald-400/50' : 'bg-rose-500 animate-ping'
              }`}
            />
            <span className="text-[11px] font-medium text-slate-400 hidden xl:inline">
              {isBackendConnected ? 'API Connected' : 'Offline'}
            </span>
          </div>
        </div>
      </div>
    </header>
  );
};
