import React, { useEffect, useState } from 'react';
import { Button, LoadingState } from '@vyasa/ui';
import { useNavigate, useParams } from 'react-router-dom';
import { useAuth } from '../../../../context/AuthContext';
import { applicantDirectoryService } from '../services/applicantDirectoryService';
import { ApplicantDirectoryDetailResponse } from '../types/applicantDirectory';
import { ApplicantProfileDossierView } from '../components/ApplicantProfileDossierView';

export const ApplicantDirectoryDetailPage: React.FC = () => {
  const { userId } = useParams<{ userId: string }>();
  const navigate = useNavigate();
  const { isManager, isAssistantDean, isAssociateDean } = useAuth();

  const [applicant, setApplicant] = useState<ApplicantDirectoryDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!userId) return;
    let mounted = true;
    setLoading(true);
    setErrorMsg(null);

    applicantDirectoryService
      .getApplicantDetail(userId)
      .then((data) => {
        if (mounted) setApplicant(data);
      })
      .catch((err: unknown) => {
        if (mounted) {
          setErrorMsg(err instanceof Error ? err.message : 'Failed to load applicant profile.');
        }
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });

    return () => {
      mounted = false;
    };
  }, [userId]);

  const handleViewGrievance = (grievanceId: string) => {
    if (isManager) {
      navigate(`/atharva-veda/manager/review/${grievanceId}`);
    } else if (isAssistantDean) {
      navigate(`/atharva-veda/assistant-dean/grievances/${grievanceId}`);
    } else if (isAssociateDean) {
      navigate(`/atharva-veda/associate-dean/grievances/${grievanceId}`);
    } else {
      navigate(`/atharva-veda/grievance/${grievanceId}`);
    }
  };

  if (loading) {
    return (
      <div style={{ maxWidth: '1200px', margin: '0 auto', padding: '40px 20px' }}>
        <LoadingState message="Loading applicant profile..." />
      </div>
    );
  }

  if (errorMsg || !applicant) {
    return (
      <div style={{ maxWidth: '1200px', margin: '0 auto', padding: '40px 20px' }}>
        <div
          className="nivaran-card"
          style={{ padding: '36px 24px', textAlign: 'center' }}
        >
          <h3 style={{ color: '#b91c1c', margin: '0 0 10px' }}>Applicant Profile Unavailable</h3>
          <p style={{ color: '#64748b', fontSize: '13.5px', marginBottom: '20px' }}>
            {errorMsg || 'The requested applicant profile could not be found.'}
          </p>
          <Button variant="outline" onClick={() => navigate('/atharva-veda/applicants')}>
            &larr; Back to Applicant Directory
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div style={{ maxWidth: '1200px', margin: '0 auto', padding: '24px 20px 48px', boxSizing: 'border-box' }}>
      <ApplicantProfileDossierView
        applicant={applicant}
        mode="authority"
        backLabel="Back to Applicant Directory"
        onBack={() => navigate('/atharva-veda/applicants')}
        onViewGrievance={handleViewGrievance}
      />
    </div>
  );
};
