import React from 'react';
import { ShieldCheck, AlertTriangle } from 'lucide-react';
import type { ExecutionMetadata } from '../types/audit';

interface Props {
  metadata?: ExecutionMetadata;
}

export const ExecutionStatusBanner: React.FC<Props> = ({ metadata }) => {
  if (!metadata) return null;

  const isFallback = metadata.fallback_used;
  const containerClass = isFallback
    ? 'bg-amber-50 border-amber-300 text-amber-900'
    : 'bg-emerald-50 border-emerald-300 text-emerald-900';

  return (
    <section
      aria-label="Analysis execution metadata"
      className={`border rounded-xl px-4 py-3 text-xs flex flex-wrap items-center justify-between gap-2 ${containerClass}`}
    >
      <div className="flex items-center gap-2">
        {isFallback ? (
          <AlertTriangle className="w-4 h-4 shrink-0 text-amber-700" aria-hidden="true" />
        ) : (
          <ShieldCheck className="w-4 h-4 shrink-0 text-emerald-700" aria-hidden="true" />
        )}
        <div>
          <span className="font-semibold">
            Mode: {metadata.actual_execution_mode}
          </span>
          <span className="mx-2 text-slate-400">|</span>
          <span>Provider: {metadata.provider}</span>
          <span className="mx-2 text-slate-400">|</span>
          <span>Model: {metadata.requested_model}</span>
          <span className="mx-2 text-slate-400">|</span>
          <span>
            Coverage: {metadata.bullets_evaluated}/{metadata.bullets_total} bullets ({metadata.batches_processed} batch{metadata.batches_processed === 1 ? '' : 'es'})
          </span>
          {typeof metadata.total_tokens === 'number' && metadata.total_tokens > 0 && (
            <>
              <span className="mx-2 text-slate-400">|</span>
              <span>Tokens: {metadata.total_tokens}</span>
            </>
          )}
        </div>
      </div>

      {metadata.failure_reason && (
        <span className="text-[11px] font-medium">
          Reason: {metadata.failure_reason}
        </span>
      )}
    </section>
  );
};
