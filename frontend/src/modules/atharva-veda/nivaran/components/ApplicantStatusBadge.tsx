import React from 'react';
import { Badge, BadgeProps } from '@vyasa/ui';
import { ApplicantAccountStatus } from '../types/applicantDirectory';

const STATUS_BADGE_MAP: Record<
  ApplicantAccountStatus,
  { variant: BadgeProps['variant']; label: string }
> = {
  ACTIVE: { variant: 'success', label: 'Active' },
  SUSPENDED: { variant: 'warning', label: 'Suspended' },
  DELETED: { variant: 'danger', label: 'Deleted' },
};

export interface ApplicantStatusBadgeProps {
  status: ApplicantAccountStatus | string;
  size?: 'sm' | 'md';
}

export const ApplicantStatusBadge: React.FC<ApplicantStatusBadgeProps> = ({
  status,
  size = 'sm',
}) => {
  const normalized = (status || 'ACTIVE').toUpperCase() as ApplicantAccountStatus;
  const config = STATUS_BADGE_MAP[normalized] || {
    variant: 'neutral' as const,
    label: status || 'Unknown',
  };

  return (
    <Badge variant={config.variant} size={size}>
      {config.label}
    </Badge>
  );
};
