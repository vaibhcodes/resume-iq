import React from 'react';
import { ScoreBentoGrid } from './dashboard/ScoreBentoGrid';
import { PillarDeductionLedger } from './dashboard/PillarDeductionLedger';
import { SkillVerificationMatrix } from './dashboard/SkillVerificationMatrix';
import type { AuditReport, BulletItem } from '../types/audit';

interface ScoreMatrixTabProps {
  auditData: AuditReport;
  parsedBullets?: BulletItem[];
  onJumpToBullets?: (severity?: string) => void;
}

export const ScoreMatrixTab: React.FC<ScoreMatrixTabProps> = ({
  auditData,
  parsedBullets,
  onJumpToBullets,
}) => {
  return (
    <div className="space-y-6">
      {/* 1. Score Bento Grid: Animated SVG Circular Gauge & 6-Pillar Radar */}
      <ScoreBentoGrid
        overallScore={auditData.composite_score}
        deterministicScore={auditData.deterministic_score}
        llmRubricScore={auditData.llm_rubric_score}
        subScores={auditData.sub_scores}
        bulletCritiques={auditData.bullet_critiques}
        onJumpToBullets={onJumpToBullets}
      />

      {/* 2. Transparent Pillar Deduction Ledger Accordions */}
      <PillarDeductionLedger
        subScores={auditData.sub_scores}
        onJumpToBullets={onJumpToBullets}
      />

      {/* 3. Two-Tier Skill Verification & Job Gap Matrix */}
      {auditData.skill_match_matrix && (
        <SkillVerificationMatrix
          matrix={auditData.skill_match_matrix}
          parsedBullets={parsedBullets}
        />
      )}
    </div>
  );
};
