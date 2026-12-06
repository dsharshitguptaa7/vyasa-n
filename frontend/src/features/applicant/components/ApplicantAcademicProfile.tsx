import React, { useEffect, useState } from 'react';
import { Card, Badge, Button, formatDateIST } from '@vyasa/ui';
import { applicantService } from '../services/applicantService';
import { ApplicantProfileData } from '../types';

interface ApplicantAcademicProfileProps {
  profile: ApplicantProfileData;
}

export const ApplicantAcademicProfile: React.FC<ApplicantAcademicProfileProps> = ({ profile }) => {
  const [scopusInput, setScopusInput] = useState(
    profile.scopus_summary?.candidate_submitted_scopus_id || profile.scopus_author_id || ''
  );
  const [scopusData, setScopusData] = useState<any | null>(profile.scopus_summary || null);
  const [submittingScopus, setSubmittingScopus] = useState(false);
  const [scopusErr, setScopusErr] = useState<string | null>(null);
  const [scopusMsg, setScopusMsg] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    applicantService.getMyScopusProfile().then((res) => {
      if (!mounted || !res) return;
      setScopusData(res);
      if (res.candidate_submitted_scopus_id || res.verified_scopus_id) {
        setScopusInput(res.candidate_submitted_scopus_id || res.verified_scopus_id || '');
      }
    });
    return () => {
      mounted = false;
    };
  }, []);

  const formattedDate = profile.created_at
    ? formatDateIST(profile.created_at, {
        year: 'numeric',
        month: 'long',
        day: 'numeric',
      })
    : 'Active';

  const verificationStatus =
    scopusData?.verification_status || profile.scopus_verification_status || 'UNLINKED';

  const handleSubmitScopus = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = scopusInput.trim();
    if (!/^\d{8,12}$/.test(cleaned)) {
      setScopusErr('Please enter a valid 8 to 12-digit numeric Scopus Author ID.');
      return;
    }
    setSubmittingScopus(true);
    setScopusErr(null);
    setScopusMsg(null);
    try {
      const updated = await applicantService.submitScopusAuthorId(cleaned);
      setScopusData(updated);
      setScopusMsg(
        updated?.verification_status === 'VERIFIED'
          ? 'Your submission has been recorded for SHODHSETU Manager review. Your currently verified institutional Scopus Author ID remains intact.'
          : 'Scopus Author ID submitted for SHODHSETU Research Manager verification.'
      );
    } catch (err: unknown) {
      setScopusErr(err instanceof Error ? err.message : 'Unable to submit Scopus Author ID.');
    } finally {
      setSubmittingScopus(false);
    }
  };

  return (
    <Card
      variant="scholarly"
      title="Academic Record & Credentials"
      subtitle="Institutional research profile registered in CSJMU VYASA Core"
      headerAction={<Badge variant="gold">Verified Record</Badge>}
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: '20px', padding: '8px 0' }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '16px' }}>
          {/* Full Name */}
          <div style={{ padding: '12px 16px', backgroundColor: 'var(--vyasa-bg-muted, #f8f9fa)', borderRadius: '6px' }}>
            <span style={{ fontSize: '11px', color: 'var(--vyasa-text-muted)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
              Full Name
            </span>
            <p style={{ margin: '4px 0 0', fontSize: '15px', fontWeight: 600, color: 'var(--vyasa-navy)' }}>
              {profile.full_name}
            </p>
          </div>

          {/* Email */}
          <div style={{ padding: '12px 16px', backgroundColor: 'var(--vyasa-bg-muted, #f8f9fa)', borderRadius: '6px' }}>
            <span style={{ fontSize: '11px', color: 'var(--vyasa-text-muted)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
              Institutional Email
            </span>
            <p style={{ margin: '4px 0 0', fontSize: '15px', fontWeight: 500, color: 'var(--vyasa-text-primary)' }}>
              {profile.email}
            </p>
          </div>

          {/* PhD Registration */}
          <div style={{ padding: '12px 16px', backgroundColor: 'var(--vyasa-bg-muted, #f8f9fa)', borderRadius: '6px' }}>
            <span style={{ fontSize: '11px', color: 'var(--vyasa-text-muted)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
              PhD Registration Number
            </span>
            <p style={{ margin: '4px 0 0', fontSize: '15px', fontWeight: 600, color: 'var(--vyasa-navy)' }}>
              {profile.phd_registration_number || 'Not Provided (Pre-registration / Enrolled)'}
            </p>
          </div>

          {/* Academic Department */}
          <div style={{ padding: '12px 16px', backgroundColor: 'var(--vyasa-bg-muted, #f8f9fa)', borderRadius: '6px' }}>
            <span style={{ fontSize: '11px', color: 'var(--vyasa-text-muted)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
              Academic Department
            </span>
            <p style={{ margin: '4px 0 0', fontSize: '15px', fontWeight: 500, color: 'var(--vyasa-text-primary)' }}>
              {profile.department || 'Not Assigned / General'}
            </p>
          </div>

          {/* Subject Discipline */}
          <div style={{ padding: '12px 16px', backgroundColor: 'var(--vyasa-bg-muted, #f8f9fa)', borderRadius: '6px' }}>
            <span style={{ fontSize: '11px', color: 'var(--vyasa-text-muted)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
              Subject Discipline (Taxonomy)
            </span>
            <p style={{ margin: '4px 0 0', fontSize: '15px', fontWeight: 600, color: 'var(--vyasa-navy)' }}>
              {profile.subject_name || 'Unassigned'}
            </p>
            {profile.subject_id && (
              <span style={{ fontSize: '11px', fontFamily: 'monospace', color: 'var(--vyasa-text-muted)' }}>
                UUID: {profile.subject_id}
              </span>
            )}
          </div>

          {/* Account Status */}
          <div style={{ padding: '12px 16px', backgroundColor: 'var(--vyasa-bg-muted, #f8f9fa)', borderRadius: '6px' }}>
            <span style={{ fontSize: '11px', color: 'var(--vyasa-text-muted)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
              Account Operational Status
            </span>
            <div style={{ margin: '4px 0 0', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Badge variant={profile.is_active ? 'teal' : 'saffron'}>
                {profile.is_active ? 'Active Institutional Identity' : 'Deactivated'}
              </Badge>
            </div>
          </div>

          {/* Verification Status */}
          <div style={{ padding: '12px 16px', backgroundColor: 'var(--vyasa-bg-muted, #f8f9fa)', borderRadius: '6px' }}>
            <span style={{ fontSize: '11px', color: 'var(--vyasa-text-muted)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
              Scholar Verification Status
            </span>
            <div style={{ margin: '4px 0 0', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Badge variant={profile.is_verified ? 'teal' : 'gold'}>
                {profile.is_verified ? 'Verified Doctoral Scholar' : 'Self-Registered (Pending Confirmation)'}
              </Badge>
            </div>
          </div>

          {/* Registration Date */}
          <div style={{ padding: '12px 16px', backgroundColor: 'var(--vyasa-bg-muted, #f8f9fa)', borderRadius: '6px' }}>
            <span style={{ fontSize: '11px', color: 'var(--vyasa-text-muted)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
              Registration Timestamp (IST)
            </span>
            <p style={{ margin: '4px 0 0', fontSize: '14px', color: 'var(--vyasa-text-secondary)' }}>
              {formattedDate}
            </p>
          </div>
        </div>

        {/* ANVESHAN Scopus Author Linking */}
        <div
          style={{
            padding: '16px',
            border: '1px solid var(--vyasa-border, #e2e8f0)',
            borderRadius: '8px',
            backgroundColor: '#ffffff',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px', marginBottom: '10px' }}>
            <div>
              <strong style={{ color: 'var(--vyasa-navy)', fontSize: '15px' }}>
                Scopus Author Profile (SHODHSETU)
              </strong>
              <div style={{ fontSize: '12px', color: 'var(--vyasa-text-secondary)' }}>
                Optional Scopus Author ID linking. Manager verification is required before public display.
              </div>
            </div>
            <Badge
              variant={
                verificationStatus === 'VERIFIED'
                  ? 'teal'
                  : verificationStatus === 'PENDING_VERIFICATION'
                  ? 'gold'
                  : 'neutral'
              }
            >
              {verificationStatus.replace('_', ' ')}
            </Badge>
          </div>

          {scopusData?.verified_scopus_id && (
            <div style={{ fontSize: '13px', marginBottom: '10px', color: 'var(--vyasa-navy)' }}>
              Verified Scopus Author ID: <strong>{scopusData.verified_scopus_id}</strong>
              {scopusData.total_publications !== null && scopusData.total_publications !== undefined && (
                <span>
                  {' '}
                  &bull; Publications: <strong>{scopusData.total_publications}</strong>
                  {scopusData.total_citations !== null && scopusData.total_citations !== undefined
                    ? ` • Citations: ${scopusData.total_citations}`
                    : ''}
                  {scopusData.h_index !== null && scopusData.h_index !== undefined
                    ? ` • H-index: ${scopusData.h_index}`
                    : ''}
                </span>
              )}
              <div style={{ fontSize: '11px', color: 'var(--vyasa-text-muted)', marginTop: '2px' }}>
                Source: Scopus (Elsevier)
              </div>
            </div>
          )}

          {scopusErr && (
            <div style={{ color: '#b91c1c', fontSize: '12px', marginBottom: '8px' }}>{scopusErr}</div>
          )}
          {scopusMsg && (
            <div style={{ color: '#15803d', fontSize: '12px', marginBottom: '8px' }}>{scopusMsg}</div>
          )}

          <form onSubmit={handleSubmitScopus} style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' }}>
            <input
              type="text"
              aria-label="Submit Scopus Author ID"
              placeholder="Enter 8-12 digit Scopus Author ID"
              value={scopusInput}
              onChange={(e) => setScopusInput(e.target.value)}
              disabled={submittingScopus}
              style={{
                padding: '8px 12px',
                borderRadius: '6px',
                border: '1px solid #cbd5e1',
                minWidth: '240px',
                fontSize: '13px',
              }}
            />
            <Button type="submit" variant="primary" size="sm" disabled={submittingScopus}>
              {submittingScopus ? 'Submitting...' : 'Submit Scopus Author ID'}
            </Button>
          </form>
        </div>

        <div
          style={{
            marginTop: '8px',
            padding: '12px 16px',
            borderLeft: '3px solid var(--vyasa-gold, #c49a45)',
            backgroundColor: 'rgba(196, 154, 69, 0.08)',
            fontSize: '12px',
            color: 'var(--vyasa-text-secondary)',
            lineHeight: 1.5,
          }}
        >
          <strong>Academic Record Governance:</strong> This academic record is managed by the Chhatrapati Shahu Ji
          Maharaj University Research Administration. If your PhD registration number, subject discipline, or
          department details require administrative correction, please submit a correction request through the official
          university registrar.
        </div>
      </div>
    </Card>
  );
};
