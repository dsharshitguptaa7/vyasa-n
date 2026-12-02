import React from 'react';
import { Button, AppIcon } from '@vyasa/ui';
import { ApplicantDirectoryItem } from '../types/applicantDirectory';
import { ApplicantStatusBadge } from './ApplicantStatusBadge';

export interface ApplicantDirectoryTableProps {
  items: ApplicantDirectoryItem[];
  onSelectApplicant: (applicant: ApplicantDirectoryItem) => void;
  renderActions?: (applicant: ApplicantDirectoryItem) => React.ReactNode;
}

export const formatApplicantDate = (isoDate?: string | null): string => {
  if (!isoDate) return '—';
  const parsed = new Date(isoDate);
  if (Number.isNaN(parsed.getTime())) return '—';
  return parsed.toLocaleDateString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  });
};

export const ApplicantDirectoryTable: React.FC<ApplicantDirectoryTableProps> = ({
  items,
  onSelectApplicant,
  renderActions,
}) => {
  return (
    <div
      style={{
        backgroundColor: '#ffffff',
        borderRadius: '8px',
        border: '1px solid var(--vyasa-border, #e2e8f0)',
        boxShadow: '0 1px 3px rgba(15, 43, 72, 0.04)',
        overflow: 'hidden',
      }}
    >
      <div style={{ overflowX: 'auto' }}>
        <table
          style={{
            width: '100%',
            borderCollapse: 'collapse',
            textAlign: 'left',
            fontSize: '13px',
          }}
        >
          <thead>
            <tr
              style={{
                backgroundColor: 'var(--vyasa-surface-warm, #fdfbf7)',
                borderBottom: '2px solid var(--vyasa-border, #e3dcd1)',
                color: 'var(--vyasa-primary, #0f2b48)',
                fontSize: '11.5px',
                letterSpacing: '0.05em',
                textTransform: 'uppercase',
              }}
            >
              <th style={{ padding: '14px 16px', fontWeight: 700 }}>Applicant Name</th>
              <th style={{ padding: '14px 16px', fontWeight: 700 }}>Registration ID</th>
              <th style={{ padding: '14px 16px', fontWeight: 700 }}>Email &amp; Mobile</th>
              <th style={{ padding: '14px 16px', fontWeight: 700 }}>Registration Date</th>
              <th style={{ padding: '14px 16px', fontWeight: 700 }}>Account Status</th>
              <th style={{ padding: '14px 16px', fontWeight: 700, textAlign: 'center' }}>
                Grievances
              </th>
              <th style={{ padding: '14px 16px', fontWeight: 700, textAlign: 'right' }}>
                Actions
              </th>
            </tr>
          </thead>
          <tbody>
            {items.map((applicant) => (
              <tr
                key={applicant.user_id}
                onClick={() => onSelectApplicant(applicant)}
                style={{
                  borderBottom: '1px solid #f1f5f9',
                  cursor: 'pointer',
                  transition: 'background-color 0.15s ease',
                }}
                onMouseEnter={(e) => (e.currentTarget.style.backgroundColor = '#f8fafc')}
                onMouseLeave={(e) => (e.currentTarget.style.backgroundColor = '#ffffff')}
              >
                <td style={{ padding: '14px 16px' }}>
                  <div
                    style={{
                      fontWeight: 600,
                      color: 'var(--vyasa-navy, #0f2b48)',
                      fontSize: '14px',
                    }}
                  >
                    {applicant.full_name}
                  </div>
                  {(applicant.subject_name || applicant.department) && (
                    <div style={{ fontSize: '12px', color: '#64748b', marginTop: '2px' }}>
                      {[applicant.subject_name, applicant.department].filter(Boolean).join(' • ')}
                    </div>
                  )}
                </td>

                <td style={{ padding: '14px 16px' }}>
                  {applicant.registration_id ? (
                    <code
                      style={{
                        fontSize: '12px',
                        padding: '3px 8px',
                        borderRadius: '4px',
                        backgroundColor: '#f1f5f9',
                        color: '#0f2b48',
                        fontWeight: 600,
                      }}
                    >
                      {applicant.registration_id}
                    </code>
                  ) : (
                    <span style={{ color: '#94a3b8' }}>—</span>
                  )}
                  {applicant.university_roll_number && (
                    <div style={{ fontSize: '11.5px', color: '#64748b', marginTop: '3px' }}>
                      Roll: {applicant.university_roll_number}
                    </div>
                  )}
                </td>

                <td style={{ padding: '14px 16px' }}>
                  <div style={{ color: '#1e293b', fontWeight: 500 }}>{applicant.email}</div>
                  <div
                    style={{
                      fontSize: '12px',
                      color: '#64748b',
                      marginTop: '2px',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '4px',
                    }}
                  >
                    <AppIcon name="phone" size={12} color="#64748b" />
                    <span>{applicant.mobile_number || 'Not provided'}</span>
                  </div>
                </td>

                <td style={{ padding: '14px 16px', color: '#475569', whiteSpace: 'nowrap' }}>
                  {formatApplicantDate(applicant.registration_date)}
                </td>

                <td style={{ padding: '14px 16px' }}>
                  <ApplicantStatusBadge status={applicant.account_status} size="sm" />
                </td>

                <td style={{ padding: '14px 16px', textAlign: 'center' }}>
                  <span
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      minWidth: '32px',
                      padding: '3px 10px',
                      borderRadius: '999px',
                      backgroundColor: '#eff6ff',
                      color: '#1d4ed8',
                      fontWeight: 700,
                      fontSize: '12px',
                    }}
                  >
                    {applicant.total_grievances}
                  </span>
                </td>

                <td
                  style={{ padding: '14px 16px', textAlign: 'right' }}
                  onClick={(e) => e.stopPropagation()}
                >
                  <div
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: '6px',
                      flexWrap: 'wrap',
                      justifyContent: 'flex-end',
                    }}
                  >
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => onSelectApplicant(applicant)}
                    >
                      View Profile
                    </Button>
                    {renderActions && renderActions(applicant)}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
