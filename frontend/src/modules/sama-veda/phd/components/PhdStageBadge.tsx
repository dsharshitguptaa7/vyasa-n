import React from 'react';
import { Badge, BadgeProps } from '@vyasa/ui';
import { PhdWorkflowStage } from '../types/phdTracking';

export const PHD_STAGE_LABELS: Record<PhdWorkflowStage, string> = {
  QC_DRAFT: 'Draft Record',
  SUBMITTED_TO_DEAN: 'Sent for Review',
  RETURNED_BY_DEAN: 'Returned for Clarification',
  REJECTED_BY_DEAN: 'Not Approved (Dean)',
  DEAN_APPROVED: 'Dean Approved',
  VC_EOFFICE_PENDING: 'With VC Office',
  VC_RETURNED: 'Returned by VC Office',
  VC_REJECTED: 'Not Approved (VC)',
  VC_APPROVED: 'VC Approved',
  REPORTS_PENDING: 'Reports Awaited',
  READY_FOR_VIVA: 'Ready for VIVA',
  CLOSED: 'Completed',
  CANCELLED: 'Cancelled',
};

export const ALL_PHD_STAGES: PhdWorkflowStage[] = [
  'QC_DRAFT',
  'SUBMITTED_TO_DEAN',
  'RETURNED_BY_DEAN',
  'REJECTED_BY_DEAN',
  'DEAN_APPROVED',
  'VC_EOFFICE_PENDING',
  'VC_RETURNED',
  'VC_REJECTED',
  'VC_APPROVED',
  'REPORTS_PENDING',
  'READY_FOR_VIVA',
  'CLOSED',
  'CANCELLED',
];

const STAGE_VARIANTS: Record<PhdWorkflowStage, BadgeProps['variant']> = {
  QC_DRAFT: 'neutral',
  SUBMITTED_TO_DEAN: 'info',
  RETURNED_BY_DEAN: 'warning',
  REJECTED_BY_DEAN: 'danger',
  DEAN_APPROVED: 'teal',
  VC_EOFFICE_PENDING: 'gold',
  VC_RETURNED: 'warning',
  VC_REJECTED: 'danger',
  VC_APPROVED: 'teal',
  REPORTS_PENDING: 'saffron',
  READY_FOR_VIVA: 'primary',
  CLOSED: 'success',
  CANCELLED: 'danger',
};

export const PhdStageBadge: React.FC<{ stage: PhdWorkflowStage | string; size?: 'sm' | 'md' }> = ({
  stage,
  size = 'sm',
}) => {
  const key = stage as PhdWorkflowStage;
  return (
    <Badge variant={STAGE_VARIANTS[key] || 'neutral'} size={size}>
      {PHD_STAGE_LABELS[key] || stage}
    </Badge>
  );
};
