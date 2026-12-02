import React, { useEffect, useState } from 'react';
import { Button, Modal } from '@vyasa/ui';
import { ConfirmDialog } from '../../../components/common/ConfirmDialog';
import { ApplicantDirectoryItem } from '../../../modules/atharva-veda/nivaran/types/applicantDirectory';

export type ApplicantActionType = 'suspend' | 'reactivate' | 'delete' | 'restore';

export interface PendingApplicantAction {
  type: ApplicantActionType;
  applicant: ApplicantDirectoryItem;
}

export interface ApplicantAccountActionModalsProps {
  pendingAction: PendingApplicantAction | null;
  isSubmitting: boolean;
  errorMsg: string | null;
  onClose: () => void;
  onSubmit: (type: ApplicantActionType, applicant: ApplicantDirectoryItem, reason: string) => Promise<void>;
}

export const ApplicantAccountActionModals: React.FC<ApplicantAccountActionModalsProps> = ({
  pendingAction,
  isSubmitting,
  errorMsg,
  onClose,
  onSubmit,
}) => {
  const [reason, setReason] = useState('');

  useEffect(() => {
    if (pendingAction) {
      setReason('');
    }
  }, [pendingAction]);

  if (!pendingAction) return null;

  const { type, applicant } = pendingAction;
  const trimmedReason = reason.trim();

  if (type === 'delete') {
    const canDelete = trimmedReason.length >= 3;
    return (
      <ConfirmDialog
        isOpen={true}
        onClose={onClose}
        onConfirm={() => onSubmit('delete', applicant, trimmedReason)}
        title="Delete (Archive) Applicant Account"
        variant="danger"
        confirmLabel="Delete Applicant Account"
        cancelLabel="Cancel"
        affectedRecord={{
          title: applicant.full_name,
          subtitle: `${applicant.email}${applicant.registration_id ? ` • ${applicant.registration_id}` : ''} • ${applicant.total_grievances} grievance(s)`,
        }}
        requiredConfirmationText="DELETE"
        isIrreversible={true}
        irreversibleWarning="Soft deletion archives this account, excludes it from public registered applicant counts, and prevents login or duplicate re-registration using the same identifiers unless explicitly restored. All grievance records and historical references are preserved."
        loading={isSubmitting}
        error={
          errorMsg ||
          (!canDelete && reason.length > 0
            ? 'Please enter a deletion reason of at least 3 characters.'
            : null)
        }
        message={
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            <p style={{ margin: 0, fontSize: '13.5px', color: '#334155', lineHeight: 1.5 }}>
              Are you sure you want to delete this applicant account? Please provide a clear
              administrative reason for the audit log before confirming.
            </p>
            <div>
              <label
                htmlFor="applicant-delete-reason"
                style={{
                  display: 'block',
                  fontSize: '12.5px',
                  fontWeight: 600,
                  color: '#0f2b48',
                  marginBottom: '6px',
                }}
              >
                Reason for Deletion <span style={{ color: '#dc2626' }}>*</span>
              </label>
              <textarea
                id="applicant-delete-reason"
                rows={3}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="e.g., Duplicate registration verified or administrative archival request..."
                disabled={isSubmitting}
                style={{
                  width: '100%',
                  padding: '8px 10px',
                  borderRadius: '6px',
                  border: '1px solid #cbd5e1',
                  fontSize: '13px',
                  fontFamily: 'inherit',
                  boxSizing: 'border-box',
                }}
              />
              {!canDelete && (
                <div style={{ fontSize: '11.5px', color: '#64748b', marginTop: '4px' }}>
                  Minimum 3 characters required before confirming deletion.
                </div>
              )}
            </div>
          </div>
        }
      />
    );
  }

  const isSuspend = type === 'suspend';
  const isReactivate = type === 'reactivate';
  const requiresReason = isSuspend;
  const isFormValid = !requiresReason || trimmedReason.length >= 3;

  const modalTitle = isSuspend
    ? 'Suspend Applicant Account'
    : isReactivate
      ? 'Reactivate Applicant Account'
      : 'Restore Deleted Applicant Account';

  const confirmLabel = isSuspend
    ? 'Confirm Suspension'
    : isReactivate
      ? 'Confirm Reactivation'
      : 'Confirm Restore';

  return (
    <Modal
      isOpen={true}
      onClose={onClose}
      title={modalTitle}
      footer={
        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px', width: '100%' }}>
          <Button variant="ghost" onClick={onClose} disabled={isSubmitting}>
            Cancel
          </Button>
          <Button
            variant="primary"
            disabled={isSubmitting || !isFormValid}
            onClick={() => onSubmit(type, applicant, trimmedReason)}
          >
            {isSubmitting ? 'Processing...' : confirmLabel}
          </Button>
        </div>
      }
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
        {errorMsg && (
          <div
            role="alert"
            style={{
              padding: '10px 12px',
              backgroundColor: '#fef2f2',
              border: '1px solid #fecaca',
              borderRadius: '6px',
              color: '#b91c1c',
              fontSize: '13px',
            }}
          >
            {errorMsg}
          </div>
        )}

        <div
          style={{
            padding: '12px 14px',
            backgroundColor: '#f8fafc',
            border: '1px solid #e2e8f0',
            borderRadius: '6px',
            fontSize: '13px',
          }}
        >
          <div style={{ fontWeight: 700, color: '#0f2b48' }}>{applicant.full_name}</div>
          <div style={{ color: '#475569', marginTop: '2px' }}>
            {applicant.email}
            {applicant.registration_id ? ` • ${applicant.registration_id}` : ''}
          </div>
        </div>

        <p style={{ margin: 0, fontSize: '13.5px', color: '#334155', lineHeight: 1.5 }}>
          {isSuspend &&
            'Suspending this applicant prevents them from logging in or submitting new grievances. Existing grievance records remain intact, and the account will be excluded from the public registered applicant count until reactivated.'}
          {isReactivate &&
            'Reactivating this account restores full login and grievance submission privileges and includes the applicant in active registered applicant counts.'}
          {!isSuspend &&
            !isReactivate &&
            'Restoring this archived account returns it to Active status, allowing login and re-including it in active registered applicant counts.'}
        </p>

        <div>
          <label
            htmlFor="applicant-action-reason"
            style={{
              display: 'block',
              fontSize: '12.5px',
              fontWeight: 600,
              color: '#0f2b48',
              marginBottom: '6px',
            }}
          >
            {requiresReason ? (
              <>
                Reason for Suspension <span style={{ color: '#dc2626' }}>*</span>
              </>
            ) : (
              'Audit Note / Reason (Optional)'
            )}
          </label>
          <textarea
            id="applicant-action-reason"
            rows={3}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder={
              requiresReason
                ? 'Enter reason for suspension (minimum 3 characters)...'
                : 'Optional note recorded in audit log...'
            }
            disabled={isSubmitting}
            style={{
              width: '100%',
              padding: '8px 10px',
              borderRadius: '6px',
              border: '1px solid #cbd5e1',
              fontSize: '13px',
              fontFamily: 'inherit',
              boxSizing: 'border-box',
            }}
          />
        </div>
      </div>
    </Modal>
  );
};
