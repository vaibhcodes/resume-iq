import React, { useState } from 'react';
import {
  GitCompare,
  TrendingUp,
  CheckCircle2,
  Clock,
  Columns,
  Rows,
  Layers,
} from 'lucide-react';
import type { ResumeVersion, VersionComparison } from '../../types/audit';

interface VersionDiffViewProps {
  versions: ResumeVersion[];
  currentVersion: ResumeVersion;
  diffReport: VersionComparison | null;
  onRunDiff: (baseId: number, targetId: number) => Promise<void>;
  isDiffing: boolean;
}

export const VersionDiffView: React.FC<VersionDiffViewProps> = ({
  versions,
  currentVersion,
  diffReport,
  onRunDiff,
  isDiffing,
}) => {
  const [baseId, setBaseId] = useState<number>(
    versions.length > 1 ? versions[0].id : currentVersion.id
  );
  const [targetId, setTargetId] = useState<number>(currentVersion.id);
  const [diffLayout, setDiffLayout] = useState<'unified' | 'split'>('unified');

  const handleCompare = () => {
    onRunDiff(baseId, targetId);
  };

  const delta = diffReport?.overall_score_delta || 0;
  const isPositive = delta >= 0;

  return (
    <div className="audit-card p-6 shadow-xl space-y-6">
      {/* Header & Layout Mode Toggle */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-surface-800">
        <div>
          <h3 className="text-base font-bold text-slate-100 flex items-center space-x-2">
            <GitCompare className="w-4 h-4 text-brand-400" />
            <span>Version Comparison & Metric Deltas</span>
          </h3>
          <p className="text-xs text-slate-400 mt-0.5">
            Compare any two iterations to verify score improvements and line-by-line bullet rewrites.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          {/* Unified / Split Toggle */}
          <div className="flex items-center bg-surface-950 p-1 rounded-xl border border-surface-800">
            <button
              type="button"
              onClick={() => setDiffLayout('unified')}
              className={`px-2.5 py-1 text-xs font-semibold rounded-lg transition-all flex items-center space-x-1 ${
                diffLayout === 'unified'
                  ? 'bg-brand-600 text-white shadow'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Rows className="w-3.5 h-3.5" />
              <span>Unified</span>
            </button>
            <button
              type="button"
              onClick={() => setDiffLayout('split')}
              className={`px-2.5 py-1 text-xs font-semibold rounded-lg transition-all flex items-center space-x-1 ${
                diffLayout === 'split'
                  ? 'bg-brand-600 text-white shadow'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Columns className="w-3.5 h-3.5" />
              <span>Split</span>
            </button>
          </div>

          <button
            type="button"
            onClick={handleCompare}
            disabled={isDiffing || versions.length < 2}
            className="px-3.5 py-1.5 rounded-xl text-xs font-semibold bg-brand-600/20 text-brand-300 border border-brand-500/40 hover:bg-brand-600 hover:text-white disabled:opacity-40 transition-all flex items-center space-x-1.5 shadow-sm"
          >
            <TrendingUp className="w-3.5 h-3.5 text-brand-400" />
            <span>{isDiffing ? 'Comparing...' : 'Run Diff'}</span>
          </button>
        </div>
      </div>

      {/* Snapshot Dropdown Selectors */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div className="space-y-1.5">
          <label className="text-xs font-semibold text-slate-400 uppercase tracking-wider block">
            Base Snapshot (Before)
          </label>
          <div className="relative">
            <select
              value={baseId}
              onChange={(e) => setBaseId(Number(e.target.value))}
              className="w-full bg-surface-950 border border-surface-750 rounded-xl px-3.5 py-2.5 text-xs text-slate-100 font-mono focus:outline-none focus:ring-1 focus:ring-brand-500"
            >
              {versions.map((v) => (
                <option key={v.id} value={v.id} className="bg-surface-900 text-slate-100">
                  v{v.version_number} — Score: {v.composite_score.toFixed(1)}/100 ({new Date(v.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })})
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="space-y-1.5">
          <label className="text-xs font-semibold text-slate-400 uppercase tracking-wider block">
            Target Snapshot (After)
          </label>
          <div className="relative">
            <select
              value={targetId}
              onChange={(e) => setTargetId(Number(e.target.value))}
              className="w-full bg-surface-950 border border-surface-750 rounded-xl px-3.5 py-2.5 text-xs text-slate-100 font-mono focus:outline-none focus:ring-1 focus:ring-brand-500"
            >
              {versions.map((v) => (
                <option key={v.id} value={v.id} className="bg-surface-900 text-slate-100">
                  v{v.version_number} — Score: {v.composite_score.toFixed(1)}/100 ({new Date(v.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })})
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {/* Score Delta Banner */}
      {diffReport && (
        <div className="space-y-5 animate-fadeIn">
          <div className="bg-surface-950/90 border border-surface-800 rounded-2xl p-5 shadow-xl">
            <div className="grid grid-cols-1 sm:grid-cols-4 gap-4 text-center divide-y sm:divide-y-0 sm:divide-x divide-surface-800">
              <div className="pt-2 sm:pt-0">
                <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider block">
                  Base v{diffReport.base_version_number}
                </span>
                <span className="text-2xl font-bold font-mono text-slate-300 mt-0.5 block">
                  {diffReport.base_overall_score.toFixed(1)}
                </span>
                <span className="text-[10px] text-slate-500">Initial Baseline</span>
              </div>

              <div className="pt-2 sm:pt-0">
                <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider block">
                  Target v{diffReport.target_version_number}
                </span>
                <span className="text-2xl font-bold font-mono text-slate-100 mt-0.5 block">
                  {diffReport.target_overall_score.toFixed(1)}
                </span>
                <span className="text-[10px] text-emerald-400">Current Iteration</span>
              </div>

              <div className="pt-2 sm:pt-0">
                <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider block">
                  Net IQ Delta
                </span>
                <span
                  className={`text-2xl font-black font-mono mt-0.5 block ${
                    isPositive ? 'text-emerald-400' : 'text-rose-400'
                  }`}
                >
                  {isPositive ? '+' : ''}
                  {delta.toFixed(1)} pts
                </span>
                <span className="text-[10px] text-slate-400">Mathematical Gain</span>
              </div>

              <div className="pt-2 sm:pt-0">
                <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider block">
                  Resolved Critiques
                </span>
                <span className="text-2xl font-bold font-mono text-brand-400 mt-0.5 block">
                  {diffReport.resolved_critiques_count || 0}
                </span>
                <span className="text-[10px] text-slate-400">Issues Overcome</span>
              </div>
            </div>

            {/* Per-Pillar Deltas Row */}
            {diffReport.pillar_deltas && diffReport.pillar_deltas.length > 0 && (
              <div className="mt-4 pt-4 border-t border-surface-800">
                <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider block mb-2">
                  Individual Pillar Gains
                </span>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                  {diffReport.pillar_deltas.map((pd, pIdx) => {
                    const pPos = pd.delta >= 0;
                    return (
                      <div
                        key={pIdx}
                        className="p-2 rounded-xl bg-surface-900/80 border border-surface-800/80 flex items-center justify-between text-xs"
                      >
                        <span className="text-slate-300 truncate pr-2" title={pd.pillar_name}>
                          {pd.pillar_name.replace(/Pillar \d+:\s*/, '')}
                        </span>
                        <span
                          className={`font-mono font-bold ${
                            pPos ? 'text-emerald-400' : 'text-rose-400'
                          }`}
                        >
                          {pPos ? '+' : ''}
                          {pd.delta.toFixed(1)}
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>

          {/* GitHub-Style Modified Bullet Diff Table */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-300 flex items-center space-x-1.5">
                <Layers className="w-3.5 h-3.5 text-brand-400" />
                <span>Line-by-Line Bullet Word Diffs</span>
              </h4>
              <span className="text-[11px] font-mono text-slate-400">
                {diffReport.bullet_diffs?.filter((b) => b.has_changes).length || 0} modified bullet(s)
              </span>
            </div>

            {diffReport.bullet_diffs &&
            diffReport.bullet_diffs.some((b) => b.has_changes) ? (
              <div className="space-y-3">
                {diffReport.bullet_diffs
                  .filter((b) => b.has_changes)
                  .map((bd, bIdx) => {
                    return (
                      <div
                        key={bIdx}
                        className="audit-card p-4 rounded-xl border border-surface-800 text-xs space-y-2 overflow-hidden"
                      >
                        {diffLayout === 'unified' ? (
                          /* Unified Diff View */
                          <div className="space-y-1.5 font-sans">
                            <p className="diff-removed font-normal flex items-start space-x-2">
                              <span className="font-mono select-none font-bold text-rose-400">−</span>
                              <span>{bd.original_text}</span>
                            </p>
                            <p className="diff-added font-normal flex items-start space-x-2">
                              <span className="font-mono select-none font-bold text-emerald-400">+</span>
                              <span>{bd.revised_text}</span>
                            </p>
                          </div>
                        ) : (
                          /* Split Side-by-Side Diff View */
                          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 font-sans">
                            <div className="diff-removed">
                              <span className="text-[10px] font-mono uppercase font-bold text-rose-400 block mb-1">
                                Base (v{diffReport.base_version_number})
                              </span>
                              <span>{bd.original_text}</span>
                            </div>
                            <div className="diff-added">
                              <span className="text-[10px] font-mono uppercase font-bold text-emerald-400 block mb-1">
                                Target (v{diffReport.target_version_number})
                              </span>
                              <span>{bd.revised_text}</span>
                            </div>
                          </div>
                        )}
                      </div>
                    );
                  })}
              </div>
            ) : (
              <div className="audit-card p-8 text-center">
                <CheckCircle2 className="w-6 h-6 text-emerald-400 mx-auto mb-2" />
                <p className="text-xs text-slate-300">
                  No line-by-line differences detected between these two snapshots.
                </p>
              </div>
            )}
          </div>
        </div>
      )}

      {!diffReport && (
        <div className="audit-card p-10 text-center">
          <Clock className="w-8 h-8 text-slate-500 mx-auto mb-2" />
          <h4 className="text-sm font-semibold text-slate-300">Compare Resume Snapshots</h4>
          <p className="text-xs text-slate-500 mt-1 max-w-sm mx-auto">
            Select any two versions above and click <strong>"Run Diff"</strong> to view exact metric gains and line-by-line bullet rewrites.
          </p>
        </div>
      )}
    </div>
  );
};
