import { describe, it, expect, vi, beforeEach } from 'vitest';
import '@testing-library/jest-dom';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { StudentApplicantInfoCard } from '../components/StudentApplicantInfoCard';
import { GrievanceDetailResponse } from '../types/grievance';

const mockCompleteDossier: GrievanceDetailResponse = {
  id: '11111111-2222-3333-4444-555555555555',
  grievance_id: 'CSJMU-2026-00042',
  title: 'Delayed Examination Results',
  description: 'Results for semester 2 have not been published despite passing institutional timelines.',
  status: 'PENDING_REVIEW',
  priority: 'HIGH',
  subject_id: 'sub-1',
  subject_name: 'Physics',
  subject_cluster_name: 'Physical Sciences Cluster',
  category_id: 'cat-1',
  category_name: 'Examination & Evaluation',
  category_reviewed: false,
  category_overridden: false,
  applicant_id: 'user-1',
  applicant_name: 'Dr. Ankit Kumar Trivedi',
  applicant_email: 'ankit.trivedi@csjmu.ac.in',
  student_registration_number: 'CSJMU/PHD/2024/042',
  applicant_mobile: '9876543210',
  applicant_phone: '9876543210',
  applicant_phd_registration_number: 'CSJMU/PHD/2024/042',
  applicant_university_roll_number: '240150042',
  applicant_department: 'Department of Physics',
  applicant_programme: 'Doctor of Philosophy (Physics)',
  student_info: {
    full_name: 'Dr. Ankit Kumar Trivedi',
    email: 'ankit.trivedi@csjmu.ac.in',
    mobile_number: '9876543210',
    phd_registration_number: 'CSJMU/PHD/2024/042',
    university_roll_number: '240150042',
    department: 'Department of Physics',
    programme: 'Doctor of Philosophy (Physics)',
    subject_name: 'Physics',
    subject_cluster_name: 'Physical Sciences Cluster',
    is_verified: true,
  },
  created_at: '2026-11-28T10:00:00Z',
  updated_at: '2026-11-28T10:00:00Z',
  history: [],
  documents: [],
};

const mockHistoricalDossierMissingData: GrievanceDetailResponse = {
  id: '22222222-3333-4444-5555-666666666666',
  grievance_id: 'CSJMU-2025-00001',
  title: 'Historical Grievance Case',
  description: 'Historical case filed before mandatory fields were recorded in the system.',
  status: 'RESOLVED',
  priority: 'MEDIUM',
  subject_id: 'sub-2',
  subject_name: 'Chemistry',
  category_id: 'cat-2',
  category_name: 'General Administration',
  category_reviewed: true,
  category_overridden: false,
  applicant_id: 'user-2',
  applicant_name: 'Suresh Verma',
  applicant_email: 'suresh@csjmu.ac.in',
  created_at: '2025-05-10T10:00:00Z',
  updated_at: '2025-05-15T10:00:00Z',
  history: [],
  documents: [],
};

describe('Student / Applicant Information Authority Section', () => {
  it('1. Renders complete student and applicant details when available', () => {
    render(
      <MemoryRouter>
        <StudentApplicantInfoCard dossier={mockCompleteDossier} />
      </MemoryRouter>
    );

    // Header & Section Title
    expect(screen.getByText('Student / Applicant Information')).toBeInTheDocument();
    expect(screen.getByText('Verified institutional scholar identity and academic records')).toBeInTheDocument();
    expect(screen.getByText('Institutional Scholar')).toBeInTheDocument();

    // Required details
    expect(screen.getByText('Dr. Ankit Kumar Trivedi')).toBeInTheDocument();
    expect(screen.getByText('9876543210')).toBeInTheDocument();
    expect(screen.getByText('CSJMU/PHD/2024/042')).toBeInTheDocument();
    expect(screen.getByText('240150042')).toBeInTheDocument();

    // Department & Programme
    expect(screen.getByText('Department of Physics')).toBeInTheDocument();
    expect(screen.getByText('Doctor of Philosophy (Physics)')).toBeInTheDocument();

    // Email & Subject Cluster
    expect(screen.getByText('ankit.trivedi@csjmu.ac.in')).toBeInTheDocument();
    expect(screen.getByText(/Physical Sciences Cluster/i)).toBeInTheDocument();
  });

  it('2. Handles missing historical data gracefully without crashing', () => {
    render(
      <MemoryRouter>
        <StudentApplicantInfoCard dossier={mockHistoricalDossierMissingData} />
      </MemoryRouter>
    );

    // Section title renders
    expect(screen.getByText('Student / Applicant Information')).toBeInTheDocument();
    expect(screen.getByText('Suresh Verma')).toBeInTheDocument();
    expect(screen.getByText('suresh@csjmu.ac.in')).toBeInTheDocument();

    // Missing fields gracefully show "Not Recorded"
    const notRecordedBadges = screen.getAllByText('Not Recorded');
    expect(notRecordedBadges.length).toBeGreaterThanOrEqual(4);
  });
});
