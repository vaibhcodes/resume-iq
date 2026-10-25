import React, { useState, useEffect } from 'react';
import {
  HelpCircle,
  ShieldCheck,
  Check,
  Edit3,
  X,
  Clock,
  Layers,
  ChevronRight,
} from 'lucide-react';
import type {
  UserBulletDecision,
  BulletCritique,
  XYZChecklist,
  BulletItem,
  DecisionStatus,
} from '../../types/audit';
import { SmartPlaceholderEditor } from './SmartPlaceholderEditor';

interface BulletDiffCardProps {
  decision: UserBulletDecision;
  critique?: BulletCritique;
  xyzChecklist?: XYZChecklist;
  bulletItem?: BulletItem;
  onUpdateDecision: (
    decisionId: number,
    status: DecisionStatus,
    finalText?: string
  ) => Promise<void>;
}

export const BulletDiffCard: React.FC<BulletDiffCardProps> = ({
  decision,
  critique,
  xyzChecklist,
  bulletItem,
  onUpdateDecision,
}) => {
  const [editText, setEditText] = useState<string>(
    decision.final_text || decision.suggested_rewrite
  );
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);

  useEffect(() => {
    setEditText(decision.final_text || decision.suggested_rewrite);
  }, [decision]);

  const handleApprove = async (textToApprove: string) => {
    setIsSubmitting(true);
    try {
      await onUpdateDecision(decision.id, 'ACCEPTED', textToApprove);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleReject = async () => {
    setIsSubmitting(true);
    try {
      await onUpdateDecision(decision.id, 'REJECTED', decision.original_text);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleReset = () => {
    setEditText(decision.suggested_rewrite);
  };

  // Determine Primary Issue Category from violated principles
  const getIssueCategory = () => {
    const principles = critique?.violated_principles || [];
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

  const issueCategory = getIssueCategory();

  const getSeverityBadge = (severity: string) => {
    switch (severity?.toUpperCase()) {
      case 'CRITICAL':
        return (
          <span className="px-2 py-0.5 text-[10px] font-bold rounded-md bg-rose-500/15 text-rose-300 border border-rose-500/30 uppercase tracking-wider">
            Critical
          </span>
        );
      case 'HIGH_IMPACT':
      case 'HIGH':
        return (
          <span className="px-2 py-0.5 text-[10px] font-bold rounded-md bg-amber-500/15 text-amber-300 border border-amber-500/30 uppercase tracking-wider">
            High Impact
          </span>
        );
      default:
        return (
          <span className="px-2 py-0.5 text-[10px] font-bold rounded-md bg-sky-500/15 text-sky-300 border border-sky-500/30 uppercase tracking-wider">
            Optional Polish
          </span>
        );
    }
  };

  const getStatusBadge = (status: DecisionStatus) => {
    switch (status) {
      case 'ACCEPTED':
        return (
          <span className="px-2.5 py-0.5 text-xs font-semibold rounded-full bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 flex items-center space-x-1">
            <Check className="w-3 h-3" />
            <span>Approved</span>
          </span>
        );
      case 'EDITED':
        return (
          <span className="px-2.5 py-0.5 text-xs font-semibold rounded-full bg-brand-500/15 text-brand-300 border border-brand-500/30 flex items-center space-x-1">
            <Edit3 className="w-3 h-3" />
            <span>Custom Edited</span>
          </span>
        );
      case 'REJECTED':
        return (
          <span className="px-2.5 py-0.5 text-xs font-semibold rounded-full bg-rose-500/15 text-rose-400 border border-rose-500/30 flex items-center space-x-1">
            <X className="w-3 h-3" />
            <span>Rejected</span>
          </span>
        );
      default:
        return (
          <span className="px-2.5 py-0.5 text-xs font-semibold rounded-full bg-amber-500/15 text-amber-400 border border-amber-500/30 flex items-center space-x-1">
            <Clock className="w-3 h-3" />
            <span>Pending Review</span>
          </span>
        );
    }
  };

  return (
    <div
      id={`diff-card-${decision.id}`}
      className="audit-card p-6 shadow-xl space-y-5 border-surface-750"
    >
      {/* 1. Header Badges & Section Tag */}
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-surface-800">
        <div className="flex flex-wrap items-center gap-2">
          <span className="px-2 py-0.5 text-[11px] font-mono font-semibold rounded-md bg-surface-950 text-slate-300 border border-surface-800 flex items-center space-x-1">
            <Layers className="w-3 h-3 text-brand-400" />
            <span>{bulletItem?.section_type || 'EXPERIENCE'}</span>
          </span>
          {getSeverityBadge(decision.severity)}
          <span className="px-2 py-0.5 text-[10px] font-mono font-semibold rounded-md bg-surface-950 text-brand-300 border border-surface-800">
            {issueCategory}
          </span>
        </div>

        <div>{getStatusBadge(decision.status)}</div>
      </div>

      {/* XYZ Checklist Pills */}
      {xyzChecklist && (
        <div className="flex flex-wrap items-center gap-2 text-[11px]">
          <span className="text-slate-400 text-xs font-medium">Google XYZ Standard:</span>
          <span
            className={`px-2 py-0.5 rounded-md font-mono ${
              xyzChecklist.accomplished_x
                ? 'bg-emerald-500/10 text-emerald-300 border border-emerald-500/30'
                : 'bg-rose-500/10 text-rose-300 border border-rose-500/30 line-through'
            }`}
          >
            [X] What was built
          </span>
          <span
            className={`px-2 py-0.5 rounded-md font-mono ${
              xyzChecklist.measured_y
                ? 'bg-emerald-500/10 text-emerald-300 border border-emerald-500/30'
                : 'bg-rose-500/10 text-rose-300 border border-rose-500/30 line-through'
            }`}
          >
            [Y] Measurable outcome
          </span>
          <span
            className={`px-2 py-0.5 rounded-md font-mono ${
              xyzChecklist.by_doing_z
                ? 'bg-emerald-500/10 text-emerald-300 border border-emerald-500/30'
                : 'bg-rose-500/10 text-rose-300 border border-rose-500/30 line-through'
            }`}
          >
            [Z] Technical method
          </span>
        </div>
      )}

      {/* 2. Original Statement Box with Weak Phrases Highlight */}
      <div className="bg-rose-950/15 border-l-2 border-rose-500 rounded-r-xl p-4 space-y-1.5">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-bold text-rose-400 uppercase tracking-wider block">
            Original Resume Statement
          </span>
          <span className="text-[10px] font-mono text-slate-500">
            {decision.original_text.split(/\s+/).filter(Boolean).length} words
          </span>
        </div>
        <p className="text-xs text-slate-300 font-sans leading-relaxed">
          {decision.original_text}
        </p>
      </div>

      {/* 3. Auditor Critique & Socratic Clarifying Prompt Box */}
      <div className="bg-brand-950/20 border-l-2 border-brand-500 rounded-r-xl p-4 space-y-2 text-xs">
        <div className="flex items-center space-x-1.5 text-brand-300 font-semibold">
          <ShieldCheck className="w-4 h-4 text-brand-400" />
          <span>Auditor Critique & Diagnostics</span>
        </div>

        {critique?.violated_principles && critique.violated_principles.length > 0 && (
          <ul className="space-y-1 text-slate-400 text-[11px]">
            {critique.violated_principles.map((pr, pIdx) => (
              <li key={pIdx} className="flex items-start space-x-1.5">
                <ChevronRight className="w-3 h-3 text-brand-400 flex-shrink-0 mt-0.5" />
                <span>{pr}</span>
              </li>
            ))}
          </ul>
        )}

        {decision.clarifying_question && (
          <div className="bg-surface-950/80 border border-brand-500/30 rounded-xl p-3 flex items-start space-x-2.5 text-indigo-200 mt-2">
            <HelpCircle className="w-4 h-4 text-brand-400 flex-shrink-0 mt-0.5" />
            <div className="space-y-0.5">
              <span className="font-semibold text-brand-300 text-[11px] block">
                Socratic Question for Metric Grounding:
              </span>
              <p className="text-xs leading-relaxed text-indigo-100/90 font-medium">
                {decision.clarifying_question}
              </p>
            </div>
          </div>
        )}
      </div>

      {/* 4. Smart Interactive Placeholder Editor */}
      <div className="pt-2 border-t border-surface-800">
        <SmartPlaceholderEditor
          templateText={decision.suggested_rewrite}
          currentText={editText}
          onChangeText={setEditText}
          onApprove={handleApprove}
          onReject={handleReject}
          onReset={handleReset}
          status={decision.status}
          isSubmitting={isSubmitting}
        />
      </div>
    </div>
  );
};
