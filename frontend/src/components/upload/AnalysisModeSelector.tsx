import React from 'react';
import {
  Sparkles,
  Target,
  FileSearch,
  Building,
  Check,
} from 'lucide-react';

interface AnalysisModeSelectorProps {
  selectedMode: 'GENERAL' | 'TARGET_ROLE' | 'JD_MATCH';
  onSelectMode: (mode: 'GENERAL' | 'TARGET_ROLE' | 'JD_MATCH') => void;
  targetRole: string;
  onTargetRoleChange: (role: string) => void;
  jobDescription: string;
  onJobDescriptionChange: (jd: string) => void;
  companyName: string;
  onCompanyNameChange: (name: string) => void;
}

export const AnalysisModeSelector: React.FC<AnalysisModeSelectorProps> = ({
  selectedMode,
  onSelectMode,
  targetRole,
  onTargetRoleChange,
  jobDescription,
  onJobDescriptionChange,
  companyName,
  onCompanyNameChange,
}) => {
  const modes = [
    {
      id: 'GENERAL' as const,
      title: 'General Engineering Review',
      badge: 'Pillar Audit',
      description: 'Evaluates standalone quality, XYZ accomplishment depth, and cross-section skill proofing.',
      icon: Sparkles,
      iconColor: 'text-brand-400 bg-brand-500/10',
    },
    {
      id: 'TARGET_ROLE' as const,
      title: 'Target Role Benchmark',
      badge: 'Archetype Match',
      description: 'Benchmarks hard skills and action verb density against curated software engineering archetypes.',
      icon: Target,
      iconColor: 'text-sky-400 bg-sky-500/10',
    },
    {
      id: 'JD_MATCH' as const,
      title: 'Custom Job Description Match',
      badge: 'Target Alignment',
      description: 'Matches candidate credentials against specific posting requirements and extracts gap analysis.',
      icon: FileSearch,
      iconColor: 'text-purple-400 bg-purple-500/10',
    },
  ];

  const roleOptions = [
    'Data Scientist / AI-ML Engineer',
    'AI/ML Engineer',
    'Backend SWE',
    'Frontend SWE',
    'Data Analyst',
    'Full Stack Engineer',
    'DevOps / SRE Engineer',
  ];

  return (
    <div className="space-y-4">
      <div>
        <label className="text-xs font-semibold text-slate-300 uppercase tracking-wider block">
          Select Operating Analysis Mode
        </label>
        <p className="text-xs text-slate-500 mt-0.5">
          Controls whether the scoring engine runs standalone NLP checks, archetype benchmarks, or semantic JD alignment.
        </p>
      </div>

      {/* 3 Selectable Interactive Radio Cards with Tailwind ring highlights */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        {modes.map((m) => {
          const Icon = m.icon;
          const isSelected = selectedMode === m.id;

          return (
            <div
              key={m.id}
              onClick={() => onSelectMode(m.id)}
              className={`relative rounded-xl p-4 border transition-all duration-150 cursor-pointer flex flex-col justify-between ${
                isSelected
                  ? 'ring-2 ring-brand-500 bg-surface-800 border-brand-500/60 shadow-lg shadow-brand-500/10'
                  : 'bg-surface-900/60 border-surface-800 hover:border-surface-700 hover:bg-surface-900/90'
              }`}
            >
              {/* Selected check circle */}
              <div className="flex items-start justify-between">
                <div className={`w-8 h-8 rounded-lg flex items-center justify-center ${m.iconColor}`}>
                  <Icon className="w-4 h-4" />
                </div>
                <div
                  className={`w-4 h-4 rounded-full border flex items-center justify-center ${
                    isSelected
                      ? 'border-brand-500 bg-brand-500 text-white'
                      : 'border-surface-700 bg-surface-950'
                  }`}
                >
                  {isSelected && <Check className="w-2.5 h-2.5 stroke-[3]" />}
                </div>
              </div>

              <div className="mt-3">
                <div className="flex items-center space-x-1.5">
                  <h4 className="text-xs font-bold text-slate-100">{m.title}</h4>
                </div>
                <p className="text-[11px] text-slate-400 mt-1 leading-relaxed">
                  {m.description}
                </p>
              </div>

              <div className="mt-3 pt-2 border-t border-surface-850/60">
                <span className="text-[10px] font-mono uppercase font-semibold text-brand-400">
                  {m.badge}
                </span>
              </div>
            </div>
          );
        })}
      </div>

      {/* Contextual Input Fields according to active mode */}
      {selectedMode === 'TARGET_ROLE' && (
        <div className="bg-surface-900/80 border border-surface-800 rounded-xl p-4 space-y-2 animate-fadeIn">
          <label className="text-xs font-semibold text-slate-200 block">
            Select Role Benchmark Archetype
          </label>
          <select
            value={targetRole}
            onChange={(e) => onTargetRoleChange(e.target.value)}
            className="w-full bg-surface-950 border border-surface-750 rounded-lg px-3.5 py-2.5 text-xs text-slate-200 focus:outline-none focus:ring-2 focus:ring-brand-500/50"
          >
            {roleOptions.map((role) => (
              <option key={role} value={role} className="bg-surface-900 text-slate-100">
                {role}
              </option>
            ))}
          </select>
          <p className="text-[11px] text-slate-400">
            Benchmarks semantic skill clusters, action verb potency, and bullet impact standards for {targetRole}.
          </p>
        </div>
      )}

      {selectedMode === 'JD_MATCH' && (
        <div className="bg-surface-900/80 border border-surface-800 rounded-xl p-4 space-y-3 animate-fadeIn">
          <div className="space-y-1">
            <label className="text-xs font-semibold text-slate-200 flex items-center space-x-1.5">
              <Building className="w-3.5 h-3.5 text-brand-400" />
              <span>Target Company / Organization (Optional)</span>
            </label>
            <input
              type="text"
              value={companyName}
              onChange={(e) => onCompanyNameChange(e.target.value)}
              placeholder="e.g. Google, Stripe, Datadog..."
              className="w-full bg-surface-950 border border-surface-750 rounded-lg px-3 py-2 text-xs text-slate-100 focus:outline-none focus:ring-2 focus:ring-brand-500/50"
            />
          </div>

          <div className="space-y-1">
            <label className="text-xs font-semibold text-slate-200 block">
              Target Job Description
            </label>
            <textarea
              rows={6}
              value={jobDescription}
              onChange={(e) => onJobDescriptionChange(e.target.value)}
              placeholder="Paste responsibilities, requirements, and tech stack from job posting..."
              className="w-full bg-surface-950/90 border border-surface-750 rounded-lg p-3 text-xs text-slate-200 focus:outline-none focus:ring-2 focus:ring-brand-500/50 resize-none font-sans"
            />
            <p className="text-[11px] text-slate-500">
              The engine performs exact hard skill verification and semantic embedding cosine matching.
            </p>
          </div>
        </div>
      )}
    </div>
  );
};
