import React from 'react';
import { AuditWorkbench } from './workbench/AuditWorkbench';
import type {
  UserBulletDecision,
  DecisionStatus,
  BulletCritique,
  XYZChecklist,
  BulletItem,
} from '../types/audit';

interface BulletReviewTabProps {
  decisions: UserBulletDecision[];
  critiques?: BulletCritique[];
  xyzChecklists?: XYZChecklist[];
  parsedBullets?: BulletItem[];
  onUpdateDecision: (
    decisionId: number,
    status: DecisionStatus,
    finalText?: string
  ) => Promise<void>;
  versionId?: number;
}

export const BulletReviewTab: React.FC<BulletReviewTabProps> = ({
  decisions,
  critiques,
  xyzChecklists,
  parsedBullets,
  onUpdateDecision,
}) => {
  return (
    <div className="space-y-6">
      <AuditWorkbench
        decisions={decisions}
        critiques={critiques}
        xyzChecklists={xyzChecklists}
        parsedBullets={parsedBullets}
        onUpdateDecision={onUpdateDecision}
      />
    </div>
  );
};
