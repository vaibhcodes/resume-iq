import React, { useState } from 'react';
import {
  FileText,
  Search,
} from 'lucide-react';
import type {
  UserBulletDecision,
  BulletCritique,
  XYZChecklist,
  BulletItem,
  DecisionStatus,
} from '../../types/audit';
import { BulletDiffCard } from './BulletDiffCard';

interface AuditWorkbenchProps {
  decisions: UserBulletDecision[];
  critiques?: BulletCritique[];
  xyzChecklists?: XYZChecklist[];
  parsedBullets?: BulletItem[];
  onUpdateDecision: (
    decisionId: number,
    status: DecisionStatus,
    finalText?: string
  ) => Promise<void>;
}

export const AuditWorkbench: React.FC<AuditWorkbenchProps> = ({
  decisions,
  critiques = [],
  xyzChecklists = [],
  parsedBullets = [],
  onUpdateDecision,
}) => {
  const [selectedBulletId, setSelectedBulletId] = useState<number>(
    decisions.length > 0 ? decisions[0].id : 0
  );
  const [severityFilter, setSeverityFilter] = useState<string>('ALL');
  const [categoryFilter, setCategoryFilter] = useState<string>('ALL');
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [searchQuery, setSearchQuery] = useState<string>('');

  // Helper to determine Issue Category for filtering
  const getCategoryForDecision = (d: UserBulletDecision) => {
    const matchedCritique = critiques.find(
      (c) => c.original_text.trim() === d.original_text.trim()
    );
    const principles = matchedCritique?.violated_principles || [];
    if (principles.some((p) => p.toLowerCase().includes('metric') || p.toLowerCase().includes('quantif'))) {
      return 'Missing Metric';
    }
    if (principles.some((p) => p.toLowerCase().includes('verb') || p.toLowerCase().includes('passive'))) {
      return 'Passive Verb';
    }
    if (principles.some((p) => p.toLowerCase().includes('skill') || p.toLowerCase().includes('claim'))) {
      return 'Unproven Skill';
    }
    return 'Vague Claim';
  };

  // Filter decisions
  const filteredDecisions = decisions.filter((d) => {
    // Severity Filter
    if (severityFilter !== 'ALL') {
      if (severityFilter === 'CRITICAL' && d.severity !== 'CRITICAL' && d.severity !== 'HIGH') return false;
      if (severityFilter === 'HIGH_IMPACT' && d.severity !== 'HIGH_IMPACT' && d.severity !== 'MEDIUM') return false;
      if (severityFilter === 'OPTIONAL_POLISH' && d.severity !== 'OPTIONAL_POLISH' && d.severity !== 'LOW') return false;
    }

    // Status Filter
    if (statusFilter !== 'ALL' && d.status !== statusFilter) return false;

    // Issue Category Filter
    if (categoryFilter !== 'ALL') {
      const cat = getCategoryForDecision(d);
      if (cat !== categoryFilter) return false;
    }

    // Search query filter
    if (searchQuery.trim()) {
      const query = searchQuery.toLowerCase();
      const inOrig = d.original_text.toLowerCase().includes(query);
      const inRewrite = (d.final_text || d.suggested_rewrite).toLowerCase().includes(query);
      if (!inOrig && !inRewrite) return false;
    }

    return true;
  });

  // Group bullets by section
  const sectionGroups: Record<string, UserBulletDecision[]> = {};
  filteredDecisions.forEach((d) => {
    const matchedBullet = parsedBullets.find((b) => b.text.trim() === d.original_text.trim());
    const sec = matchedBullet?.section_type || 'EXPERIENCE';
    if (!sectionGroups[sec]) {
      sectionGroups[sec] = [];
    }
    sectionGroups[sec].push(d);
  });

  const getStatusDotColor = (d: UserBulletDecision) => {
    if (d.status === 'ACCEPTED' || d.status === 'EDITED') {
      return 'bg-emerald-400 shadow-sm shadow-emerald-400/50';
    }
    switch (d.severity?.toUpperCase()) {
      case 'CRITICAL':
      case 'HIGH':
        return 'bg-rose-500 shadow-sm shadow-rose-500/50';
      case 'HIGH_IMPACT':
      case 'MEDIUM':
        return 'bg-amber-400 shadow-sm shadow-amber-400/50';
      default:
        return 'bg-sky-400';
    }
  };

  const handleSelectBullet = (decisionId: number) => {
    setSelectedBulletId(decisionId);
    // Smooth scroll right pane card into view
    const cardEl = document.getElementById(`diff-card-${decisionId}`);
    if (cardEl) {
      cardEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  };

  return (
    <div className="space-y-4">
      {/* Top Filter Bar */}
      <div className="audit-card p-4 shadow-lg flex flex-wrap items-center justify-between gap-3">
        {/* Search Input */}
        <div className="relative flex-1 min-w-[200px] max-w-sm">
          <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search within bullets..."
            className="w-full bg-surface-950 border border-surface-800 rounded-xl pl-8 pr-3 py-1.5 text-xs text-slate-200 placeholder:text-slate-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
          />
        </div>

        {/* Filter Chips */}
        <div className="flex flex-wrap items-center gap-2">
          {/* Severity Filter */}
          <div className="flex items-center space-x-1 bg-surface-950 p-1 rounded-xl border border-surface-800 text-xs">
            {['ALL', 'CRITICAL', 'HIGH_IMPACT', 'OPTIONAL_POLISH'].map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => setSeverityFilter(s)}
                className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold transition-all ${
                  severityFilter === s
                    ? 'bg-brand-600 text-white shadow'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {s === 'ALL' ? 'All Severities' : s.replace('_', ' ')}
              </button>
            ))}
          </div>

          {/* Issue Category Dropdown */}
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="bg-surface-950 border border-surface-800 rounded-xl px-3 py-1.5 text-xs text-slate-300 focus:outline-none focus:ring-1 focus:ring-brand-500"
          >
            <option value="ALL">All Categories</option>
            <option value="Missing Metric">Missing Metric</option>
            <option value="Passive Verb">Passive Verb</option>
            <option value="Unproven Skill">Unproven Skill</option>
            <option value="Vague Claim">Vague Claim</option>
          </select>

          {/* Status Dropdown */}
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="bg-surface-950 border border-surface-800 rounded-xl px-3 py-1.5 text-xs text-slate-300 focus:outline-none focus:ring-1 focus:ring-brand-500"
          >
            <option value="ALL">All Statuses</option>
            <option value="PENDING">Pending</option>
            <option value="ACCEPTED">Approved</option>
            <option value="REJECTED">Rejected</option>
          </select>
        </div>
      </div>

      {/* Two-Pane IDE Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Left Pane (35% width / 4-5 cols): Document Outline with Status Dots */}
        <div className="lg:col-span-4 audit-card p-4 shadow-xl sticky top-20 max-h-[calc(100vh-120px)] flex flex-col">
          <div className="flex items-center justify-between pb-3 border-b border-surface-800">
            <span className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center space-x-1.5">
              <FileText className="w-3.5 h-3.5 text-brand-400" />
              <span>Document Outline</span>
            </span>
            <span className="text-[11px] font-mono text-slate-400">
              {filteredDecisions.length} / {decisions.length} bullets
            </span>
          </div>

          {/* Scrollable Outline List */}
          <div className="mt-3 space-y-4 overflow-y-auto pr-1 flex-1">
            {Object.keys(sectionGroups).length === 0 ? (
              <p className="text-xs text-slate-500 italic p-3 text-center">
                No bullets match filter criteria.
              </p>
            ) : (
              Object.entries(sectionGroups).map(([section, bList]) => (
                <div key={section} className="space-y-1.5">
                  <span className="text-[10px] font-mono font-bold uppercase tracking-wider text-brand-400/90 px-1">
                    {section} ({bList.length})
                  </span>

                  <div className="space-y-1">
                    {bList.map((d) => {
                      const isSelected = selectedBulletId === d.id;
                      const hasPlaceholders = (d.final_text || d.suggested_rewrite)?.includes('[');

                      return (
                        <div
                          key={d.id}
                          onClick={() => handleSelectBullet(d.id)}
                          className={`p-2.5 rounded-xl border text-xs transition-all cursor-pointer flex items-start space-x-2.5 ${
                            isSelected
                              ? 'bg-brand-500/15 border-brand-500 text-slate-100 ring-1 ring-brand-500/40 shadow-md'
                              : 'bg-surface-950/60 border-surface-850 text-slate-400 hover:border-surface-750 hover:bg-surface-900/60 hover:text-slate-200'
                          }`}
                        >
                          {/* Color-coded status dot */}
                          <span
                            className={`w-2 h-2 rounded-full mt-1.5 flex-shrink-0 ${getStatusDotColor(
                              d
                            )}`}
                          />

                          <div className="flex-1 truncate">
                            <p className="truncate font-sans leading-tight">
                              {d.original_text}
                            </p>
                            <div className="flex items-center space-x-2 mt-1 text-[10px] text-slate-500 font-mono">
                              <span>ID: {d.bullet_id}</span>
                              {hasPlaceholders && (
                                <span className="text-amber-400">[placeholders]</span>
                              )}
                            </div>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Right Pane (65% width / 7-8 cols): Rich Bullet Diff Cards */}
        <div className="lg:col-span-8 space-y-4">
          {filteredDecisions.length === 0 ? (
            <div className="audit-card p-12 text-center">
              <p className="text-sm text-slate-400">
                No bullets matching the active filter criteria. Clear filters to see all critiques.
              </p>
            </div>
          ) : (
            filteredDecisions.map((d, idx) => {
              const matchedCritique = critiques.find(
                (c) => c.original_text.trim() === d.original_text.trim()
              );
              const matchedChecklist = xyzChecklists[idx % (xyzChecklists.length || 1)];
              const matchedBullet = parsedBullets.find(
                (b) => b.text.trim() === d.original_text.trim()
              );

              return (
                <BulletDiffCard
                  key={d.id}
                  decision={d}
                  critique={matchedCritique}
                  xyzChecklist={matchedChecklist}
                  bulletItem={matchedBullet}
                  onUpdateDecision={onUpdateDecision}
                />
              );
            })
          )}
        </div>
      </div>
    </div>
  );
};
