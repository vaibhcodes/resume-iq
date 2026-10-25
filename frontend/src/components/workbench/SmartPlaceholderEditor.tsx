import React, { useState } from 'react';
import {
  Check,
  RotateCcw,
  AlertTriangle,
  X,
  Sparkles,
  Edit2,
} from 'lucide-react';
import type { DecisionStatus } from '../../types/audit';

interface SmartPlaceholderEditorProps {
  templateText: string;
  currentText: string;
  onChangeText: (text: string) => void;
  onApprove: (text: string) => Promise<void>;
  onReject: () => Promise<void>;
  onReset: () => void;
  status: DecisionStatus;
  isSubmitting: boolean;
}

export const SmartPlaceholderEditor: React.FC<SmartPlaceholderEditorProps> = ({
  templateText,
  currentText,
  onChangeText,
  onApprove,
  onReject,
  onReset,
  status,
  isSubmitting,
}) => {
  const [activeChip, setActiveChip] = useState<string | null>(null);
  const [replacementValue, setReplacementValue] = useState<string>('');

  // Extract all [bracketed placeholders] using regex
  const placeholderRegex = /\[([^\]]+)\]/g;
  const matches = Array.from(currentText.matchAll(placeholderRegex));
  const uniquePlaceholders = Array.from(new Set(matches.map((m) => m[0])));
  const remainingCount = uniquePlaceholders.length;

  const handleOpenChip = (placeholder: string) => {
    setActiveChip(placeholder);
    // Pre-fill cleaner suggestion without outer brackets
    setReplacementValue(placeholder.replace(/^\[|\]$/g, ''));
  };

  const handleApplyReplacement = () => {
    if (!activeChip || !replacementValue.trim()) return;
    const newText = currentText.replaceAll(activeChip, replacementValue.trim());
    onChangeText(newText);
    setActiveChip(null);
    setReplacementValue('');
  };

  return (
    <div className="space-y-3.5">
      {/* Interactive Placeholder Chips Bar */}
      {uniquePlaceholders.length > 0 && (
        <div className="bg-surface-950/70 border border-amber-500/20 rounded-xl p-3 space-y-2">
          <div className="flex items-center justify-between text-[11px]">
            <span className="font-semibold text-amber-300 flex items-center space-x-1.5">
              <Sparkles className="w-3.5 h-3.5 text-amber-400" />
              <span>Interactive Metric Placeholders:</span>
            </span>
            <span className="text-[10px] font-mono text-amber-400/80">
              Click a pill to provide real metrics
            </span>
          </div>

          <div className="flex flex-wrap gap-1.5">
            {uniquePlaceholders.map((ph, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => handleOpenChip(ph)}
                className={`placeholder-pill text-[11px] group cursor-pointer transition-all ${
                  activeChip === ph
                    ? 'ring-2 ring-amber-400 bg-amber-500/30 text-amber-200'
                    : ''
                }`}
                title="Click to replace placeholder"
              >
                <span className="w-1.5 h-1.5 rounded-full bg-amber-400 mr-1.5 animate-pulse inline-block" />
                <span>{ph}</span>
              </button>
            ))}
          </div>

          {/* Quick Replacement Input Popover */}
          {activeChip && (
            <div className="pt-2 border-t border-amber-500/20 flex items-center space-x-2 animate-fadeIn">
              <span className="text-[10px] text-slate-400 font-mono truncate max-w-[140px]">
                Replace {activeChip}:
              </span>
              <input
                type="text"
                autoFocus
                value={replacementValue}
                onChange={(e) => setReplacementValue(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    handleApplyReplacement();
                  } else if (e.key === 'Escape') {
                    setActiveChip(null);
                  }
                }}
                placeholder="Type your concrete metric..."
                className="flex-1 bg-surface-900 border border-amber-500/50 rounded-lg px-2.5 py-1 text-xs text-slate-100 focus:outline-none focus:ring-1 focus:ring-amber-400"
              />
              <button
                type="button"
                onClick={handleApplyReplacement}
                className="px-2.5 py-1 rounded-md text-xs font-semibold bg-amber-500 hover:bg-amber-400 text-slate-950 shadow transition-all"
              >
                Apply
              </button>
              <button
                type="button"
                onClick={() => setActiveChip(null)}
                className="p-1 text-slate-400 hover:text-slate-200"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          )}
        </div>
      )}

      {/* Editor Textarea */}
      <div className="space-y-1">
        <div className="flex items-center justify-between text-[11px] text-slate-400">
          <span className="font-semibold text-slate-300 flex items-center space-x-1">
            <Edit2 className="w-3 h-3 text-brand-400" />
            <span>Suggested Bullet (Editable)</span>
          </span>
          <span className="font-mono text-[10px] text-slate-500">
            {currentText.split(/\s+/).filter(Boolean).length} words
          </span>
        </div>
        <textarea
          rows={3}
          value={currentText}
          onChange={(e) => onChangeText(e.target.value)}
          className="w-full bg-surface-950 border border-surface-750 focus:border-brand-500 rounded-xl p-3 text-xs text-slate-100 font-sans leading-relaxed focus:outline-none focus:ring-1 focus:ring-brand-500 resize-none selection:bg-brand-500/30"
          placeholder="Refine and finalize bullet statement..."
        />
      </div>

      {/* Strict Anti-Hallucination Guardrail Banner */}
      {remainingCount > 0 ? (
        <div className="bg-amber-500/10 border border-amber-500/30 rounded-xl p-3 flex items-start space-x-2 text-xs text-amber-300">
          <AlertTriangle className="w-4 h-4 text-amber-400 flex-shrink-0 mt-0.5" />
          <div className="flex-1">
            <span className="font-semibold block text-amber-200">
              Anti-Hallucination Guardrail Active
            </span>
            <span className="text-[11px] text-amber-300/90 leading-tight">
              Fill in or remove the {remainingCount} remaining placeholder
              {remainingCount > 1 ? 's' : ''} to approve this bullet. We never fabricate metrics.
            </span>
          </div>
        </div>
      ) : (
        <div className="bg-emerald-500/10 border border-emerald-500/30 rounded-xl p-2.5 flex items-center space-x-2 text-xs text-emerald-300">
          <Check className="w-4 h-4 text-emerald-400 flex-shrink-0" />
          <span className="text-[11px]">
            Zero unedited placeholders! This bullet is ready for ATS export.
          </span>
        </div>
      )}

      {/* Action Toolbar */}
      <div className="flex items-center justify-between pt-2 border-t border-surface-800/80">
        <button
          type="button"
          onClick={onReset}
          disabled={isSubmitting || currentText === templateText}
          className="text-xs text-slate-400 hover:text-slate-200 disabled:opacity-40 flex items-center space-x-1 transition-colors"
          title="Reset back to initial AI suggestion"
        >
          <RotateCcw className="w-3.5 h-3.5" />
          <span className="hidden sm:inline">Reset to AI Template</span>
        </button>

        <div className="flex items-center space-x-2">
          <button
            type="button"
            disabled={isSubmitting}
            onClick={onReject}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-all ${
              status === 'REJECTED'
                ? 'bg-rose-500/20 text-rose-300 border-rose-500/40'
                : 'border-surface-800 text-slate-400 hover:text-rose-400 hover:border-rose-500/30'
            }`}
          >
            Keep Original (Reject Suggestion)
          </button>

          {/* Primary Approve Button: strictly disabled if placeholders remain */}
          <button
            type="button"
            disabled={isSubmitting || remainingCount > 0}
            onClick={() => onApprove(currentText)}
            className="px-4 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 active:scale-95 disabled:opacity-40 disabled:cursor-not-allowed disabled:hover:bg-emerald-600 text-white shadow-md shadow-emerald-600/20 transition-all flex items-center space-x-1.5"
            title={
              remainingCount > 0
                ? 'Fill in all [placeholders] first to approve'
                : 'Approve and apply rewrite'
            }
          >
            <Check className="w-3.5 h-3.5" />
            <span>Approve & Apply</span>
          </button>
        </div>
      </div>
    </div>
  );
};
