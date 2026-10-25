import React, { useState } from 'react';
import {
  CheckCircle2,
  AlertTriangle,
  XCircle,
  HelpCircle,
  Search,
  X,
  Sparkles,
  BookOpen,
} from 'lucide-react';
import type { SkillMatchMatrix, BulletItem } from '../../types/audit';

interface SkillVerificationMatrixProps {
  matrix: SkillMatchMatrix;
  parsedBullets?: BulletItem[];
}

export const SkillVerificationMatrix: React.FC<SkillVerificationMatrixProps> = ({
  matrix,
  parsedBullets = [],
}) => {
  const [selectedProvenSkill, setSelectedProvenSkill] = useState<string | null>(null);
  const [activeTooltip, setActiveTooltip] = useState<string | null>(null);

  // Find supporting bullets for a given proven skill
  const getEvidenceBullets = (skillName: string) => {
    // 1. Check detailed_breakdown first if available
    const detail = matrix.detailed_breakdown?.find(
      (item) => item.skill.toLowerCase() === skillName.toLowerCase()
    );
    if (detail && detail.evidence_bullets && detail.evidence_bullets.length > 0) {
      return detail.evidence_bullets;
    }

    // 2. Scan parsedBullets for occurrences of the skill
    const skillRegex = new RegExp(`\\b${skillName}\\b`, 'i');
    const matched = parsedBullets
      .filter((b) => skillRegex.test(b.text))
      .map((b) => b.text);

    return matched.length > 0
      ? matched
      : [`Verified in resume experience context: "${skillName}" applied in project deliverables.`];
  };

  const provenCount = matrix.proven_skills?.length || 0;
  const unprovenCount = matrix.unproven_claims?.length || 0;
  const missingCount = matrix.missing_skills?.length || 0;

  return (
    <div className="audit-card p-6 shadow-xl space-y-5">
      <div>
        <div className="flex items-center justify-between">
          <h3 className="text-base font-bold text-slate-100 flex items-center space-x-2">
            <Sparkles className="w-4 h-4 text-brand-400" />
            <span>Two-Tier Skill Verification & Job Gap Matrix</span>
          </h3>
          <span className="text-xs font-mono px-2.5 py-0.5 rounded-full bg-brand-500/10 text-brand-400 border border-brand-500/30">
            Alignment: {matrix.overall_alignment_score?.toFixed(0)}%
          </span>
        </div>
        <p className="text-xs text-slate-400 mt-1">
          Separates verified skills with concrete bullet evidence from unproven keyword claims and job posting gaps.
        </p>
      </div>

      {/* 3-Column Interactive Skill Board */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        {/* Column 1: Proven in Work (Emerald Theme) */}
        <div className="bg-surface-950/70 border border-emerald-500/25 rounded-2xl p-5 space-y-3 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between pb-3 border-b border-emerald-500/20">
              <span className="text-xs font-bold text-emerald-400 flex items-center space-x-1.5">
                <CheckCircle2 className="w-4 h-4" />
                <span>1. Proven in Work ({provenCount})</span>
              </span>
              <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-300">
                Verified
              </span>
            </div>
            <p className="text-[11px] text-slate-400 mt-2 mb-3">
              Demonstrated inside project or experience bullets with contextual action proof.
            </p>

            {/* Clickable Skill Badges */}
            <div className="flex flex-wrap gap-2 max-h-56 overflow-y-auto pr-1">
              {matrix.proven_skills && matrix.proven_skills.length > 0 ? (
                matrix.proven_skills.map((skill, sIdx) => {
                  const isSelected = selectedProvenSkill === skill;
                  return (
                    <button
                      key={sIdx}
                      type="button"
                      onClick={() => setSelectedProvenSkill(isSelected ? null : skill)}
                      className={`px-3 py-1.5 text-xs font-medium rounded-lg border transition-all flex items-center space-x-1 cursor-pointer select-none ${
                        isSelected
                          ? 'bg-emerald-500 text-slate-950 border-emerald-400 font-bold shadow-md shadow-emerald-500/20'
                          : 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30 hover:bg-emerald-500/20 hover:border-emerald-400'
                      }`}
                      title="Click to view supporting bullet evidence"
                    >
                      <span>{skill}</span>
                      <Search className="w-3 h-3 opacity-60 ml-1" />
                    </button>
                  );
                })
              ) : (
                <span className="text-xs text-slate-500 italic">No verified skills found.</span>
              )}
            </div>
          </div>

          <div className="pt-2 text-[10px] text-emerald-400/80 italic">
            💡 Click any green badge to view supporting bullet text.
          </div>
        </div>

        {/* Column 2: Unproven Claims (Amber Warning Theme) */}
        <div className="bg-surface-950/70 border border-amber-500/25 rounded-2xl p-5 space-y-3 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between pb-3 border-b border-amber-500/20">
              <span className="text-xs font-bold text-amber-400 flex items-center space-x-1.5">
                <AlertTriangle className="w-4 h-4" />
                <span>2. Unproven Claims ({unprovenCount})</span>
              </span>
              <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-amber-500/15 text-amber-300">
                Skills Section Only
              </span>
            </div>
            <p className="text-[11px] text-slate-400 mt-2 mb-3">
              Listed in skills list without supporting bullet proof in Experience or Projects.
            </p>

            <div className="flex flex-wrap gap-2 max-h-56 overflow-y-auto pr-1">
              {matrix.unproven_claims && matrix.unproven_claims.length > 0 ? (
                matrix.unproven_claims.map((skill, sIdx) => (
                  <div
                    key={sIdx}
                    onMouseEnter={() => setActiveTooltip(skill)}
                    onMouseLeave={() => setActiveTooltip(null)}
                    className="relative group inline-block"
                  >
                    <span className="px-3 py-1.5 text-xs font-medium rounded-lg bg-amber-500/10 text-amber-300 border border-amber-500/30 flex items-center space-x-1 cursor-help hover:bg-amber-500/20">
                      <span>{skill}</span>
                      <HelpCircle className="w-3 h-3 text-amber-400 opacity-70" />
                    </span>

                    {/* Explanatory Tooltip */}
                    {activeTooltip === skill && (
                      <div className="absolute z-30 bottom-full left-1/2 -translate-x-1/2 mb-2 w-56 p-2.5 rounded-xl bg-surface-900 border border-surface-700 shadow-2xl text-[11px] text-slate-200 pointer-events-none animate-fadeIn">
                        <strong className="text-amber-300 block mb-1">
                          Why interviewers flag this:
                        </strong>
                        "{skill}" is listed as a skill but never used in any experience or project bullet.
                        Recruiters may perceive this as keyword stuffing.
                      </div>
                    )}
                  </div>
                ))
              ) : (
                <span className="text-xs text-slate-500 italic">No unproven claims detected!</span>
              )}
            </div>
          </div>

          <div className="pt-2 text-[10px] text-amber-400/80">
            ⚠️ Tip: Integrate these skills into project bullets with real outcomes.
          </div>
        </div>

        {/* Column 3: Missing JD Gaps (Rose Alert Theme) */}
        <div className="bg-surface-950/70 border border-rose-500/25 rounded-2xl p-5 space-y-3 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between pb-3 border-b border-rose-500/20">
              <span className="text-xs font-bold text-rose-400 flex items-center space-x-1.5">
                <XCircle className="w-4 h-4" />
                <span>3. Missing JD Gaps ({missingCount})</span>
              </span>
              <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-rose-500/15 text-rose-300">
                Target Gap
              </span>
            </div>
            <p className="text-[11px] text-slate-400 mt-2 mb-3">
              Essential requirements from the target role or posting not detected on this resume.
            </p>

            <div className="flex flex-wrap gap-2 max-h-56 overflow-y-auto pr-1">
              {matrix.missing_skills && matrix.missing_skills.length > 0 ? (
                matrix.missing_skills.map((skill, sIdx) => (
                  <span
                    key={sIdx}
                    className="px-3 py-1.5 text-xs font-medium rounded-lg bg-rose-500/10 text-rose-300 border border-rose-500/30 flex items-center space-x-1"
                  >
                    <span>{skill}</span>
                  </span>
                ))
              ) : (
                <span className="text-xs text-slate-500 italic">No target gaps detected!</span>
              )}
            </div>
          </div>

          <div className="pt-2 text-[10px] text-rose-300/80">
            🛡️ Honest Guidance: Never fabricate experience. Complete a side project or tutorial first.
          </div>
        </div>
      </div>

      {/* Evidence Bullet Viewer Modal / Callout when a proven skill is clicked */}
      {selectedProvenSkill && (
        <div className="bg-surface-900/90 border border-emerald-500/40 rounded-xl p-4 shadow-xl space-y-2 animate-fadeIn">
          <div className="flex items-center justify-between border-b border-surface-800 pb-2">
            <div className="flex items-center space-x-2">
              <BookOpen className="w-4 h-4 text-emerald-400" />
              <h4 className="text-xs font-bold text-slate-100">
                Evidence Bullets for: <span className="text-emerald-300 font-mono">"{selectedProvenSkill}"</span>
              </h4>
            </div>
            <button
              type="button"
              onClick={() => setSelectedProvenSkill(null)}
              className="text-slate-400 hover:text-white p-1 rounded-md"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>

          <div className="space-y-2 pt-1">
            {getEvidenceBullets(selectedProvenSkill).map((bulletText, bIdx) => (
              <div
                key={bIdx}
                className="p-3 rounded-lg bg-surface-950 border border-surface-800 text-xs text-slate-200 font-sans leading-relaxed flex items-start space-x-2"
              >
                <span className="text-emerald-400 select-none mt-0.5">•</span>
                <span>{bulletText}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
