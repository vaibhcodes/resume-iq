import React from 'react';
import { FileSearch } from 'lucide-react';
import type { EvidenceGroundingItem, VerificationStatus } from '../types/audit';

interface Props {
  items?: EvidenceGroundingItem[];
}

const STATUS_STYLES: Record<VerificationStatus, string> = {
  SUPPORTED: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  CANDIDATE_CONFIRMATION_REQUIRED: 'bg-amber-50 text-amber-800 border-amber-200',
  MISSING_EVIDENCE: 'bg-slate-100 text-slate-700 border-slate-300',
  UNSUPPORTED_CLAIM: 'bg-red-50 text-red-800 border-red-200',
};

export const EvidenceExplorerPanel: React.FC<Props> = ({ items }) => {
  if (!items || items.length === 0) {
    return (
      <div className="audit-card p-6 text-sm text-slate-600">
        No evidence-grounding records returned for this audit.
      </div>
    );
  }

  return (
    <section aria-label="Skill and evidence explorer" className="space-y-3">
      <div className="flex items-center gap-2 text-slate-900 font-semibold text-sm">
        <FileSearch className="w-4 h-4 text-blue-600" aria-hidden="true" />
        <h2>Retrieved Evidence &amp; Verification Status ({items.length})</h2>
      </div>

      {items.map((item) => (
        <details
          key={item.bullet_id}
          className="audit-card p-4 text-xs text-slate-700 group"
        >
          <summary className="cursor-pointer flex flex-wrap items-center justify-between gap-2 font-medium text-slate-900">
            <span className="truncate max-w-xl">{item.recommendation}</span>
            <span
              className={`px-2 py-0.5 rounded-md border text-[11px] font-semibold ${
                STATUS_STYLES[item.verification_status] || STATUS_STYLES.MISSING_EVIDENCE
              }`}
            >
              {item.verification_status}
            </span>
          </summary>
          <div className="mt-3 pt-3 border-t border-slate-200 space-y-2">
            <p>
              <strong>Retrieval Method:</strong> {item.retrieval_method}
            </p>
            <p>
              <strong>Evidence IDs:</strong>{' '}
              {item.evidence_ids.length > 0 ? item.evidence_ids.join(', ') : 'None'}
            </p>
            {item.relevant_source_text && (
              <blockquote className="bg-slate-50 border-l-2 border-teal-600 px-3 py-2 text-slate-700">
                {item.relevant_source_text}
              </blockquote>
            )}
          </div>
        </details>
      ))}
    </section>
  );
};
