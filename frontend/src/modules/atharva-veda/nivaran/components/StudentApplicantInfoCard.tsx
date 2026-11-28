import React from 'react';
import { Card, Badge, AppIcon } from '@vyasa/ui';
import { GrievanceDetailResponse } from '../types/grievance';

interface StudentApplicantInfoCardProps {
  dossier: GrievanceDetailResponse;
  className?: string;
  cardVariant?: 'default' | 'gold-accent';
}

export const StudentApplicantInfoCard: React.FC<StudentApplicantInfoCardProps> = ({
  dossier,
  className = '',
  cardVariant = 'default',
}) => {
  const info = dossier.student_info;

  // Resolve fields from student_info, fallback to flat grievance fields
  const fullName = info?.full_name || dossier.applicant_name || null;
  const mobileNumber = info?.mobile_number || dossier.applicant_mobile || dossier.applicant_phone || null;
  const phdRegNumber = info?.phd_registration_number || dossier.applicant_phd_registration_number || dossier.student_registration_number || null;
  const rollNumber = info?.university_roll_number || dossier.applicant_university_roll_number || null;
  const department = info?.department || dossier.applicant_department || null;
  const programme = info?.programme || dossier.applicant_programme || dossier.subject_name || null;
  const email = info?.email || dossier.applicant_email || null;
  const academicSubject = info?.subject_name || dossier.subject_name || null;
  const clusterName = info?.subject_cluster_name || dossier.subject_cluster_name || null;

  return (
    <Card
      className={`nivaran-student-info-card ${className}`}
      variant={cardVariant}
      data-testid="student-applicant-info-section"
      title="Student / Applicant Information"
      subtitle="Verified institutional scholar identity and academic records"
      headerAction={
        <Badge variant="gold" size="sm">
          Institutional Scholar
        </Badge>
      }
      style={{ marginBottom: '20px' }}
    >
      <div
        className="nivaran-student-info-grid"
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
          gap: '16px',
          fontSize: '13px',
        }}
      >
        {/* 1. Full Legal Name */}
        <div className="nivaran-info-field">
          <div
            style={{
              fontSize: '11px',
              fontWeight: 600,
              textTransform: 'uppercase',
              color: 'var(--vyasa-text-secondary, #64748b)',
              letterSpacing: '0.5px',
              marginBottom: '4px',
            }}
          >
            Applicant Full Name
          </div>
          <div style={{ fontWeight: 600, color: 'var(--vyasa-text-primary, #0f2b48)', fontSize: '14px' }}>
            {fullName || (
              <span style={{ color: 'var(--vyasa-text-muted, #94a3b8)', fontStyle: 'italic', fontWeight: 400 }}>
                Not Available
              </span>
            )}
          </div>
        </div>

        {/* 2. Mobile Number */}
        <div className="nivaran-info-field">
          <div
            style={{
              fontSize: '11px',
              fontWeight: 600,
              textTransform: 'uppercase',
              color: 'var(--vyasa-text-secondary, #64748b)',
              letterSpacing: '0.5px',
              marginBottom: '4px',
            }}
          >
            Mobile Number
          </div>
          <div style={{ fontWeight: 500, color: 'var(--vyasa-text-primary, #0f2b48)', display: 'flex', alignItems: 'center', gap: '6px' }}>
            {mobileNumber ? (
              <>
                <AppIcon name="phone" size={13} color="var(--vyasa-primary, #0f2b48)" />
                <span style={{ fontFamily: 'monospace', letterSpacing: '0.5px' }}>{mobileNumber}</span>
              </>
            ) : (
              <span style={{ color: 'var(--vyasa-text-muted, #94a3b8)', fontStyle: 'italic' }}>Not Recorded</span>
            )}
          </div>
        </div>

        {/* 3. PhD Registration Number */}
        <div className="nivaran-info-field">
          <div
            style={{
              fontSize: '11px',
              fontWeight: 600,
              textTransform: 'uppercase',
              color: 'var(--vyasa-text-secondary, #64748b)',
              letterSpacing: '0.5px',
              marginBottom: '4px',
            }}
          >
            PhD Registration Number
          </div>
          <div>
            {phdRegNumber ? (
              <span
                style={{
                  fontFamily: 'monospace',
                  fontWeight: 600,
                  fontSize: '12px',
                  backgroundColor: '#fef3c7',
                  color: '#92400e',
                  padding: '2px 8px',
                  borderRadius: '4px',
                  border: '1px solid #fde68a',
                  display: 'inline-block',
                }}
              >
                {phdRegNumber}
              </span>
            ) : (
              <span style={{ color: 'var(--vyasa-text-muted, #94a3b8)', fontStyle: 'italic' }}>Not Recorded</span>
            )}
          </div>
        </div>

        {/* 4. University Roll Number */}
        <div className="nivaran-info-field">
          <div
            style={{
              fontSize: '11px',
              fontWeight: 600,
              textTransform: 'uppercase',
              color: 'var(--vyasa-text-secondary, #64748b)',
              letterSpacing: '0.5px',
              marginBottom: '4px',
            }}
          >
            University Roll Number
          </div>
          <div>
            {rollNumber ? (
              <span
                style={{
                  fontFamily: 'monospace',
                  fontWeight: 600,
                  fontSize: '12px',
                  backgroundColor: '#e0f2fe',
                  color: '#0369a1',
                  padding: '2px 8px',
                  borderRadius: '4px',
                  border: '1px solid #bae6fd',
                  display: 'inline-block',
                }}
              >
                {rollNumber}
              </span>
            ) : (
              <span style={{ color: 'var(--vyasa-text-muted, #94a3b8)', fontStyle: 'italic' }}>Not Recorded</span>
            )}
          </div>
        </div>

        {/* 5. Department */}
        <div className="nivaran-info-field">
          <div
            style={{
              fontSize: '11px',
              fontWeight: 600,
              textTransform: 'uppercase',
              color: 'var(--vyasa-text-secondary, #64748b)',
              letterSpacing: '0.5px',
              marginBottom: '4px',
            }}
          >
            Department
          </div>
          <div style={{ color: 'var(--vyasa-text-primary, #0f2b48)' }}>
            {department || (
              <span style={{ color: 'var(--vyasa-text-muted, #94a3b8)', fontStyle: 'italic' }}>Not Recorded</span>
            )}
          </div>
        </div>

        {/* 6. Programme / Course */}
        <div className="nivaran-info-field">
          <div
            style={{
              fontSize: '11px',
              fontWeight: 600,
              textTransform: 'uppercase',
              color: 'var(--vyasa-text-secondary, #64748b)',
              letterSpacing: '0.5px',
              marginBottom: '4px',
            }}
          >
            Programme / Course
          </div>
          <div style={{ color: 'var(--vyasa-text-primary, #0f2b48)' }}>
            {programme || (
              <span style={{ color: 'var(--vyasa-text-muted, #94a3b8)', fontStyle: 'italic' }}>Not Recorded</span>
            )}
          </div>
        </div>

        {/* 7. Official Email */}
        <div className="nivaran-info-field">
          <div
            style={{
              fontSize: '11px',
              fontWeight: 600,
              textTransform: 'uppercase',
              color: 'var(--vyasa-text-secondary, #64748b)',
              letterSpacing: '0.5px',
              marginBottom: '4px',
            }}
          >
            Official Email
          </div>
          <div style={{ color: 'var(--vyasa-text-primary, #0f2b48)', wordBreak: 'break-all' }}>
            {email || (
              <span style={{ color: 'var(--vyasa-text-muted, #94a3b8)', fontStyle: 'italic' }}>Not Recorded</span>
            )}
          </div>
        </div>

        {/* 8. Academic Subject & Cluster (if available) */}
        {(academicSubject || clusterName) && (
          <div className="nivaran-info-field">
            <div
              style={{
                fontSize: '11px',
                fontWeight: 600,
                textTransform: 'uppercase',
                color: 'var(--vyasa-text-secondary, #64748b)',
                letterSpacing: '0.5px',
                marginBottom: '4px',
              }}
            >
              Subject Discipline / Cluster
            </div>
            <div style={{ color: 'var(--vyasa-text-primary, #0f2b48)' }}>
              {academicSubject}
              {clusterName && <span style={{ color: 'var(--vyasa-text-secondary, #64748b)', fontSize: '12px' }}> ({clusterName})</span>}
            </div>
          </div>
        )}
      </div>
    </Card>
  );
};
