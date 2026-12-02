import React, { useCallback, useEffect, useState } from 'react';
import { Button, LoadingState } from '@vyasa/ui';
import { useNavigate, useParams } from 'react-router-dom';
import { AdminLayout } from '../../components/AdminLayout';
import { atharvaAdminService } from '../../services/atharvaAdminService';
import {
  ApplicantDirectoryDetailResponse,
  ApplicantDirectoryItem,
} from '../../../modules/atharva-veda/nivaran/types/applicantDirectory';
import { ApplicantProfileDossierView } from '../../../modules/atharva-veda/nivaran/components/ApplicantProfileDossierView';
import {
  ApplicantAccountActionModals,
  ApplicantActionType,
  PendingApplicantAction,
} from '../../components/atharva/ApplicantAccountActionModals';

export const AdminApplicantDetailPage: React.FC = () => {
  const { userId } = useParams<{ userId: string }>();
  const navigate = useNavigate();

  const [applicant, setApplicant] = useState<ApplicantDirectoryDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [feedbackMsg, setFeedbackMsg] = useState<string | null>(null);

  const [pendingAction, setPendingAction] = useState<PendingApplicantAction | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const loadApplicant = useCallback(async () => {
    if (!userId) return;
    try {
      setLoading(true);
      setErrorMsg(null);
      const data = await atharvaAdminService.getApplicantDetail(userId);
      setApplicant(data);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to load applicant details.');
    } finally {
      setLoading(false);
    }
  }, [userId]);

  useEffect(() => {
    loadApplicant();
  }, [loadApplicant]);

  const handleOpenAction = (type: ApplicantActionType) => {
    if (!applicant) return;
    setActionError(null);
    setPendingAction({ type, applicant });
  };

  const handleExecuteAction = async (
    type: ApplicantActionType,
    target: ApplicantDirectoryItem,
    reason: string
  ) => {
    try {
      setIsSubmitting(true);
      setActionError(null);
      setFeedbackMsg(null);

      let updated: ApplicantDirectoryDetailResponse;
      if (type === 'suspend') {
        updated = await atharvaAdminService.suspendApplicant(target.user_id, reason);
        setFeedbackMsg(`Applicant "${updated.full_name}" has been suspended.`);
      } else if (type === 'reactivate') {
        updated = await atharvaAdminService.reactivateApplicant(target.user_id, reason || undefined);
        setFeedbackMsg(`Applicant "${updated.full_name}" has been reactivated.`);
      } else if (type === 'delete') {
        updated = await atharvaAdminService.deleteApplicant(target.user_id, reason);
        setFeedbackMsg(`Applicant "${updated.full_name}" has been deleted (archived).`);
      } else {
        updated = await atharvaAdminService.restoreApplicant(target.user_id, reason || undefined);
        setFeedbackMsg(`Applicant "${updated.full_name}" has been restored.`);
      }

      setApplicant(updated);
      setPendingAction(null);
    } catch (err: unknown) {
      setActionError(err instanceof Error ? err.message : 'Administrative action failed.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AdminLayout activeTab="applicants">
      {loading ? (
        <LoadingState message="Loading applicant profile..." />
      ) : errorMsg || !applicant ? (
        <div
          style={{
            padding: '36px 24px',
            backgroundColor: '#ffffff',
            borderRadius: '8px',
            border: '1px solid #e2e8f0',
            textAlign: 'center',
          }}
        >
          <h3 style={{ color: '#b91c1c', margin: '0 0 10px' }}>Applicant Profile Unavailable</h3>
          <p style={{ color: '#64748b', fontSize: '13.5px', marginBottom: '20px' }}>
            {errorMsg || 'The requested applicant could not be found.'}
          </p>
          <Button variant="outline" onClick={() => navigate('/admin/atharva/applicants')}>
            &larr; Back to Applicant Directory
          </Button>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          {feedbackMsg && (
            <div
              role="status"
              style={{
                padding: '12px 16px',
                backgroundColor: '#f0fdf4',
                border: '1px solid #bbf7d0',
                borderRadius: '6px',
                color: '#166534',
                fontSize: '13px',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
              }}
            >
              <span>{feedbackMsg}</span>
              <Button variant="ghost" size="sm" onClick={() => setFeedbackMsg(null)}>
                Dismiss
              </Button>
            </div>
          )}

          <ApplicantProfileDossierView
            applicant={applicant}
            mode="admin"
            backLabel="Back to Applicant Directory"
            onBack={() => navigate('/admin/atharva/applicants')}
            adminActions={
              <>
                {applicant.account_status === 'ACTIVE' && (
                  <Button variant="outline" size="sm" onClick={() => handleOpenAction('suspend')}>
                    Suspend Account
                  </Button>
                )}
                {applicant.account_status === 'SUSPENDED' && (
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => handleOpenAction('reactivate')}
                  >
                    Reactivate Account
                  </Button>
                )}
                {applicant.account_status !== 'DELETED' ? (
                  <Button
                    variant="outline"
                    size="sm"
                    style={{ color: '#dc2626', borderColor: '#fca5a5' }}
                    onClick={() => handleOpenAction('delete')}
                  >
                    Delete Account
                  </Button>
                ) : (
                  <Button variant="primary" size="sm" onClick={() => handleOpenAction('restore')}>
                    Restore Account
                  </Button>
                )}
              </>
            }
          />
        </div>
      )}

      <ApplicantAccountActionModals
        pendingAction={pendingAction}
        isSubmitting={isSubmitting}
        errorMsg={actionError}
        onClose={() => {
          if (!isSubmitting) setPendingAction(null);
        }}
        onSubmit={handleExecuteAction}
      />
    </AdminLayout>
  );
};
