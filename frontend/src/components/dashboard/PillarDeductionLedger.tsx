import React, { useState } from 'react';
import {
  ChevronDown,
  ChevronUp,
  ArrowRight,
  CheckCircle2,
  HelpCircle,
  FileQuestion,
} from 'lucide-react';
import type { SubScoreItem } from '../../types/audit';

interface PillarDeductionLedgerProps {
  subScores: SubScoreItem[];
  onJumpToBullets?: (pillarCategory?: string) => void;
}

export const PillarDeductionLedger: React.FC<PillarDeductionLedgerProps> = ({
  subScores,
  onJumpToBullets,
}) => {
  // Track open state per pillar index
  const [openPillars, setOpenPillars] = useState<Record<number, boolean>>({
    0: true, // First pillar open by default
  });

  const togglePillar = (index: number) => {
    setOpenPillars((prev) => ({
      ...prev,
      [index]: !prev[index],
    }));
  };

  return (
    <div className="audit-card p-6 shadow-xl space-y-4">
      <div className="flex items-center justify-between pb-3 border-b border-surface-800">
        <div>
          <h3 className="text-sm font-bold text-slate-100 flex items-center space-x-2">
            <HelpCircle className="w-4 h-4 text-brand-400" />
            <span>Pillar Deduction Ledger: "Why did I get this score?"</span>
          </h3>
          <p className="text-xs text-slate-400 mt-0.5">
            100% transparent itemized deduction trail calculated deterministically in Python.
          </p>
        </div>
      </div>

      {/* Expandable Accordion List for all 6 Pillars */}
      <div className="space-y-3">
        {subScores.map((pillar, idx) => {
          const isOpen = !!openPillars[idx];
          const pct = (pillar.earned_points / pillar.max_points) * 100;
          const hasDeductions = pillar.deductions_ledger && pillar.deductions_ledger.length > 0;

          return (
            <div
              key={idx}
              className={`border rounded-xl transition-all overflow-hidden ${
                isOpen
                  ? 'border-surface-750 bg-surface-900/90 shadow-md'
                  : 'border-surface-850 bg-surface-950/60 hover:border-surface-800'
              }`}
            >
              {/* Pillar Header row */}
              <button
                type="button"
                onClick={() => togglePillar(idx)}
                className="w-full p-4 flex items-center justify-between text-left hover:bg-surface-850/40 transition-colors"
              >
                <div className="flex-1 pr-4">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-bold text-slate-200 text-sm">
                      {pillar.category_name}
                    </span>
                    <span className="font-mono text-slate-400 text-xs">
                      <strong className="text-white font-bold text-sm">
                        {pillar.earned_points.toFixed(1)}
                      </strong>{' '}
                      / {pillar.max_points} pts
                    </span>
                  </div>

                  {/* Visual Progress Bar */}
                  <div className="w-full bg-surface-800 h-1.5 rounded-full overflow-hidden mt-2">
                    <div
                      className={`h-full rounded-full transition-all duration-500 ${
                        pct >= 80 ? 'bg-emerald-400' : pct >= 55 ? 'bg-amber-400' : 'bg-rose-400'
                      }`}
                      style={{ width: `${Math.min(100, Math.max(0, pct))}%` }}
                    />
                  </div>
                </div>

                <div className="flex items-center space-x-2 flex-shrink-0">
                  {hasDeductions ? (
                    <span className="px-2 py-0.5 rounded text-[10px] font-mono font-semibold bg-rose-500/10 text-rose-300 border border-rose-500/30">
                      {pillar.deductions_ledger.length} deduction(s)
                    </span>
                  ) : (
                    <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
                      Full Points
                    </span>
                  )}
                  {isOpen ? (
                    <ChevronUp className="w-4 h-4 text-slate-400" />
                  ) : (
                    <ChevronDown className="w-4 h-4 text-slate-400" />
                  )}
                </div>
              </button>

              {/* Accordion Expanded Content */}
              {isOpen && (
                <div className="px-4 pb-4 pt-2 border-t border-surface-800/60 bg-surface-950/40 space-y-3 text-xs">
                  {hasDeductions ? (
                    <div className="space-y-2">
                      <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider block">
                        Itemized Deductions Trail:
                      </span>
                      <div className="space-y-1.5">
                        {pillar.deductions_ledger.map((ded, dIdx) => (
                          <div
                            key={dIdx}
                            className="p-2.5 rounded-lg bg-surface-900/80 border border-surface-800 flex items-start justify-between text-slate-300"
                          >
                            <div className="flex items-start space-x-2 pr-2">
                              <span className="text-rose-400 font-mono font-bold select-none mt-0.5">
                                −
                              </span>
                              <span className="leading-relaxed">{ded}</span>
                            </div>
                          </div>
                        ))}
                      </div>

                      {/* Direct Jump to Flagged Bullets Button */}
                      <div className="pt-2 flex justify-end">
                        <button
                          type="button"
                          onClick={() => onJumpToBullets && onJumpToBullets(pillar.category_name)}
                          className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-brand-600/20 text-brand-300 border border-brand-500/40 hover:bg-brand-600 hover:text-white transition-all flex items-center space-x-1.5 group"
                        >
                          <FileQuestion className="w-3.5 h-3.5 text-brand-400 group-hover:text-white" />
                          <span>Jump to Flagged Bullets</span>
                          <ArrowRight className="w-3 h-3 group-hover:translate-x-0.5 transition-transform" />
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-emerald-300 flex items-center space-x-2">
                      <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0" />
                      <span>
                        Flawless execution! No mathematical point deductions detected on this pillar.
                      </span>
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};
