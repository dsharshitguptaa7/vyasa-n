import React from 'react';
import { Badge, Button, AppIcon } from '@vyasa/ui';
import { ApplicantDirectoryDetailResponse } from '../types/applicantDirectory';
import { ApplicantStatusBadge } from './ApplicantStatusBadge';
import { formatApplicantDate } from './ApplicantDirectoryTable';
import '../pages/CaseReview.css';

export interface ApplicantProfileDossierViewProps {
  applicant: ApplicantDirectoryDetailResponse;
  mode: 'authority' | 'admin';
  onBack: () => void;
  backLabel: string;
  onViewGrievance?: (grievanceId: string) => void;
  adminActions?: React.ReactNode;
}

export const ApplicantProfileDossierView: React.FC<ApplicantProfileDossierViewProps> = ({
  applicant,
  mode,
  onBack,
  backLabel,
  onViewGrievance,
  adminActions,
}) => {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      {/* Institutional Profile Header */}
      <div className="nivaran-case-header">
        <div className="nivaran-case-header__top-bar">
          <div className="nivaran-case-header__title-row">
            <div className="nivaran-case-icon-chip" aria-hidden="true">
              <AppIcon name="user" size={20} color="var(--vyasa-navy, #1b2a4a)" />
            </div>
            <div>
              <div
                style={{
                  fontSize: '11px',
                  fontWeight: 700,
                  letterSpacing: '0.08em',
                  textTransform: 'uppercase',
                  color: 'var(--vyasa-gold, #b2811a)',
                  marginBottom: '2px',
                }}
              >
                Chhatrapati Shahu Ji Maharaj University &bull; Applicant Dossier
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
                <h1 className="nivaran-case-heading">{applicant.full_name}</h1>
                <ApplicantStatusBadge status={applicant.account_status} size="md" />
                {applicant.registration_id && (
                  <Badge variant="teal">{applicant.registration_id}</Badge>
                )}
                {mode === 'authority' && <Badge variant="neutral">Read-Only View</Badge>}
              </div>
              <p className="nivaran-case-meta">
                <span className="nivaran-case-meta__item">{applicant.email}</span>
                {applicant.mobile_number && (
                  <>
                    <span className="nivaran-case-meta__separator">&bull;</span>
                    <span className="nivaran-case-meta__item">{applicant.mobile_number}</span>
                  </>
                )}
                <span className="nivaran-case-meta__separator">&bull;</span>
                <span className="nivaran-case-meta__item">
                  Registered {formatApplicantDate(applicant.registration_date)}
                </span>
              </p>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap', zIndex: 1 }}>
            {adminActions}
            <Button variant="outline" size="sm" onClick={onBack}>
              &larr; {backLabel}
            </Button>
          </div>
        </div>
      </div>

      {/* Status Notice Banner for Suspended / Deleted accounts */}
      {applicant.account_status === 'SUSPENDED' && (
        <div
          role="status"
          style={{
            padding: '14px 18px',
            borderRadius: '8px',
            backgroundColor: '#fffbeb',
            border: '1px solid #fde68a',
            borderLeft: '4px solid #d97706',
            color: '#92400e',
            fontSize: '13px',
          }}
        >
          <div style={{ fontWeight: 700, marginBottom: '4px' }}>
            Account Suspended
            {applicant.suspended_at ? ` (${formatApplicantDate(applicant.suspended_at)})` : ''}
          </div>
          <div>
            This applicant cannot log in or submit new grievances. Existing grievance records remain
            preserved.
            {applicant.suspension_reason && (
              <div style={{ marginTop: '4px' }}>
                <strong>Reason:</strong> {applicant.suspension_reason}
              </div>
            )}
          </div>
        </div>
      )}

      {applicant.account_status === 'DELETED' && (
        <div
          role="status"
          style={{
            padding: '14px 18px',
            borderRadius: '8px',
            backgroundColor: '#fef2f2',
            border: '1px solid #fecaca',
            borderLeft: '4px solid #dc2626',
            color: '#991b1b',
            fontSize: '13px',
          }}
        >
          <div style={{ fontWeight: 700, marginBottom: '4px' }}>
            Account Soft-Deleted / Archived
            {applicant.deleted_at ? ` (${formatApplicantDate(applicant.deleted_at)})` : ''}
          </div>
          <div>
            This account is excluded from public registered applicant counts and cannot log in or
            re-register with the same identifiers unless explicitly restored. Historical grievance
            records are preserved.
            {applicant.deletion_reason && (
              <div style={{ marginTop: '4px' }}>
                <strong>Reason:</strong> {applicant.deletion_reason}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Complete Registration Details Card */}
      <div className="nivaran-card nivaran-card--gold">
        <div className="nivaran-card__header">
          <div className="nivaran-card__header-left">
            <div className="nivaran-card__header-chip nivaran-card__header-chip--gold">
              <AppIcon name="user" size={16} color="var(--vyasa-gold, #b2811a)" />
            </div>
            <div>
              <h3 className="nivaran-card__title">Registration &amp; Academic Particulars</h3>
              <p className="nivaran-card__subtitle">
                Verified applicant registration profile and academic affiliation
              </p>
            </div>
          </div>
        </div>
        <div className="nivaran-card__body">
          <div className="nivaran-particulars-grid">
            <div className="nivaran-field-item">
              <span className="nivaran-field-label">Applicant Full Name</span>
              <span className="nivaran-field-value">{applicant.full_name}</span>
            </div>
            <div className="nivaran-field-item">
              <span className="nivaran-field-label">Registration ID</span>
              <span className="nivaran-field-value">
                <code>{applicant.registration_id || 'N/A'}</code>
              </span>
            </div>
            <div className="nivaran-field-item">
              <span className="nivaran-field-label">University Roll Number</span>
              <span className="nivaran-field-value">
                <code>{applicant.university_roll_number || 'N/A'}</code>
              </span>
            </div>
            <div className="nivaran-field-item">
              <span className="nivaran-field-label">Email Address</span>
              <span className="nivaran-field-value">{applicant.email}</span>
            </div>
            <div className="nivaran-field-item">
              <span className="nivaran-field-label">Mobile Number</span>
              <span className="nivaran-field-value">{applicant.mobile_number || 'Not provided'}</span>
            </div>
            <div className="nivaran-field-item">
              <span className="nivaran-field-label">Registration Date</span>
              <span className="nivaran-field-value">
                {formatApplicantDate(applicant.registration_date)}
              </span>
            </div>
            <div className="nivaran-field-item">
              <span className="nivaran-field-label">Academic Subject</span>
              <span className="nivaran-field-value">{applicant.subject_name || 'N/A'}</span>
            </div>
            <div className="nivaran-field-item">
              <span className="nivaran-field-label">Department</span>
              <span className="nivaran-field-value">{applicant.department || 'Not specified'}</span>
            </div>
            <div className="nivaran-field-item">
              <span className="nivaran-field-label">Student Master Record</span>
              <span className="nivaran-field-value">
                <code>{applicant.student_record_number || 'Not initialized'}</code>
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Grievance KPI Summary */}
      <div className="nivaran-docket-kpi-grid">
        <div className="nivaran-docket-kpi nivaran-docket-kpi--navy">
          <div className="nivaran-docket-kpi__header">
            <span className="nivaran-docket-kpi__label">Total Grievances</span>
            <div className="nivaran-docket-kpi__icon-bubble">
              <AppIcon name="clipboard" size={16} />
            </div>
          </div>
          <div className="nivaran-docket-kpi__value">{applicant.total_grievances}</div>
          <div className="nivaran-docket-kpi__subtext">Submitted across all terms</div>
        </div>

        <div className="nivaran-docket-kpi nivaran-docket-kpi--amber">
          <div className="nivaran-docket-kpi__header">
            <span className="nivaran-docket-kpi__label">Open / Active</span>
            <div className="nivaran-docket-kpi__icon-bubble">
              <AppIcon name="clock" size={16} />
            </div>
          </div>
          <div className="nivaran-docket-kpi__value" style={{ color: '#b45309' }}>
            {applicant.open_grievances}
          </div>
          <div className="nivaran-docket-kpi__subtext">Under review or processing</div>
        </div>

        <div className="nivaran-docket-kpi nivaran-docket-kpi--sky">
          <div className="nivaran-docket-kpi__header">
            <span className="nivaran-docket-kpi__label">Resolved</span>
            <div className="nivaran-docket-kpi__icon-bubble">
              <AppIcon name="check-circle" size={16} />
            </div>
          </div>
          <div className="nivaran-docket-kpi__value" style={{ color: '#0284c7' }}>
            {applicant.resolved_grievances}
          </div>
          <div className="nivaran-docket-kpi__subtext">Determinations issued</div>
        </div>

        <div className="nivaran-docket-kpi nivaran-docket-kpi--emerald">
          <div className="nivaran-docket-kpi__header">
            <span className="nivaran-docket-kpi__label">Closed &amp; Sealed</span>
            <div className="nivaran-docket-kpi__icon-bubble">
              <AppIcon name="shield" size={16} />
            </div>
          </div>
          <div className="nivaran-docket-kpi__value" style={{ color: '#047857' }}>
            {applicant.closed_grievances}
          </div>
          <div className="nivaran-docket-kpi__subtext">{applicant.efiles.length} E-Files archived</div>
        </div>
      </div>

      {/* Grievance Submission History */}
      <div className="nivaran-card">
        <div className="nivaran-card__header">
          <div className="nivaran-card__header-left">
            <div className="nivaran-card__header-chip">
              <AppIcon name="file-text" size={16} color="var(--vyasa-navy, #0f2b48)" />
            </div>
            <div>
              <h3 className="nivaran-card__title">
                Grievance Submission History ({applicant.grievances.length})
              </h3>
              <p className="nivaran-card__subtitle">
                Complete chronological record of grievances submitted by this applicant
              </p>
            </div>
          </div>
        </div>
        <div className="nivaran-card__body">
          {applicant.grievances.length === 0 ? (
            <div className="nivaran-empty-state">
              <p style={{ color: '#64748b', fontSize: '13px', margin: 0 }}>
                No grievances have been submitted by this applicant.
              </p>
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              {applicant.grievances.map((grv) => (
                <div
                  key={grv.id}
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    padding: '12px 16px',
                    backgroundColor: '#ffffff',
                    border: '1px solid #e2e8f0',
                    borderRadius: '6px',
                    flexWrap: 'wrap',
                    gap: '12px',
                  }}
                >
                  <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                      <span className="nivaran-tracking-pill">{grv.grievance_id}</span>
                      <Badge variant="teal" size="sm">
                        {grv.status}
                      </Badge>
                      <Badge variant="saffron" size="sm">
                        {grv.priority}
                      </Badge>
                      {grv.e_file_number && (
                        <Badge variant="neutral" size="sm">
                          {grv.e_file_number}
                        </Badge>
                      )}
                    </div>
                    <div style={{ fontSize: '14px', fontWeight: 600, color: '#1e293b', marginTop: '6px' }}>
                      {grv.title}
                    </div>
                    <div style={{ fontSize: '12px', color: '#64748b', marginTop: '3px' }}>
                      Category: {grv.category_name}
                      {grv.subject_name ? ` • Subject: ${grv.subject_name}` : ''}
                      {' • '}Submitted: {formatApplicantDate(grv.created_at)}
                      {grv.resolved_at && ` • Resolved: ${formatApplicantDate(grv.resolved_at)}`}
                      {grv.closed_at && ` • Closed: ${formatApplicantDate(grv.closed_at)}`}
                    </div>
                  </div>

                  {onViewGrievance && (
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => onViewGrievance(grv.id)}
                    >
                      View Case &rarr;
                    </Button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Admin Audit Trail (Admin view only) */}
      {mode === 'admin' && (
        <div className="nivaran-card">
          <div className="nivaran-card__header">
            <div className="nivaran-card__header-left">
              <div className="nivaran-card__header-chip">
                <AppIcon name="shield" size={16} color="var(--vyasa-navy, #0f2b48)" />
              </div>
              <div>
                <h3 className="nivaran-card__title">
                  Account Management Audit Trail ({applicant.audit_history.length})
                </h3>
                <p className="nivaran-card__subtitle">
                  Immutable log of administrative actions performed on this account
                </p>
              </div>
            </div>
          </div>
          <div className="nivaran-card__body">
            {applicant.audit_history.length === 0 ? (
              <p style={{ color: '#64748b', fontSize: '13px', margin: 0 }}>
                No administrative account actions recorded yet.
              </p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                {applicant.audit_history.map((log) => (
                  <div
                    key={log.id}
                    style={{
                      padding: '12px 16px',
                      border: '1px solid #e2e8f0',
                      borderRadius: '6px',
                      backgroundColor: '#fafafa',
                    }}
                  >
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        flexWrap: 'wrap',
                        gap: '8px',
                      }}
                    >
                      <code style={{ fontWeight: 700, fontSize: '12px', color: '#0f2b48' }}>
                        {log.action}
                      </code>
                      <span style={{ fontSize: '12px', color: '#64748b' }}>
                        {new Date(log.created_at).toLocaleString('en-IN')}
                      </span>
                    </div>
                    <div style={{ fontSize: '12.5px', color: '#334155', marginTop: '6px' }}>
                      <strong>Performed by:</strong> {log.actor_email || 'Administrator'}
                    </div>
                    {log.reason && (
                      <div style={{ fontSize: '12.5px', color: '#334155', marginTop: '3px' }}>
                        <strong>Reason:</strong> {log.reason}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
