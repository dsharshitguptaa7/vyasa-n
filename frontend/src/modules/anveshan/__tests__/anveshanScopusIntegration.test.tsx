import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthorityScopedRoute } from '../../../components/auth/AuthorityScopedRoute';
import { AuthContext, AuthContextValue } from '../../../context/AuthContext';
import { ApplicantAcademicProfile } from '../../../features/applicant/components/ApplicantAcademicProfile';
import { applicantService } from '../../../features/applicant/services/applicantService';
import { SupervisorFormModal, SupervisorProfileModal } from '../components/AnveshanDirectoryModals';
import { EditScholarModal } from '../components/AnveshanScholarModals';
import { ScholarScopusSection } from '../components/ScholarScopusSection';
import { AnveshanPublicResearchersPage } from '../pages/AnveshanPublicResearchersPage';
import { AnveshanResearchAnalyticsPage } from '../pages/AnveshanResearchAnalyticsPage';
import { anveshanService } from '../services/anveshanService';
import {
  AnveshanScopusAnalytics,
  PublicResearcherProfile,
  ScholarScopusDetail,
} from '../types/scopus';

function buildAuth(overrides: Partial<AuthContextValue> = {}): AuthContextValue {
  return {
    user: {
      id: 'mgr-1',
      email: 'mgr@csjmu.ac.in',
      roles: ['authority'],
      first_name: 'Research',
      last_name: 'Manager',
    } as AuthContextValue['user'],
    token: 'tok',
    isAuthenticated: true,
    isLoading: false,
    isAdmin: false,
    isSuperAdmin: false,
    isViceChancellor: false,
    isAuthority: true,
    isApplicant: false,
    isManager: true,
    isAssistantDean: false,
    isAssociateDean: false,
    isDean: false,
    authorityRole: 'MANAGER',
    authorityId: 'auth-mgr-1',
    authorityDesignation: 'Research Manager',
    persona: 'manager',
    displayName: 'Research Manager',
    login: vi.fn(),
    completeTwoFactorAuth: vi.fn(),
    logout: vi.fn(),
    refreshUser: vi.fn(),
    ...overrides,
  };
}

const pendingScopusDetail: ScholarScopusDetail = {
  profile_id: 'sp-1',
  scholar_id: 'sch-1',
  scholar_name: 'Aarav Mishra',
  verification_status: 'PENDING_VERIFICATION',
  candidate_submitted_scopus_id: '57200000001',
  pending_review_scopus_id: '57200000001',
  verified_scopus_id: null,
  scopus_author_name: 'Aarav Mishra',
  scopus_affiliation_name: 'Chhatrapati Shahu Ji Maharaj University, Kanpur',
  scopus_subject_areas: ['Computer Science'],
  total_publications: 2,
  total_citations: 45,
  h_index: 11,
  metrics_entitlement_status: 'AVAILABLE',
  citations_entitlement_status: 'AVAILABLE',
  sync_status: 'NEVER_SYNCED',
  is_public_enabled: true,
  is_public_visible: false,
  data_source: 'SCOPUS',
  attribution: 'Source: Scopus (Elsevier)',
  publications: [],
  yearly_trends: [],
  link_history: [
    {
      id: 'lh-1',
      action_type: 'CANDIDATE_SUBMITTED',
      previous_scopus_id: null,
      new_scopus_id: '57200000001',
      new_status: 'PENDING_VERIFICATION',
      actor_role: 'APPLICANT',
      reason: 'Submitted from candidate dashboard',
      created_at: '2026-12-01T10:00:00Z',
    },
  ],
  sync_logs: [],
};

const verifiedScopusDetail: ScholarScopusDetail = {
  ...pendingScopusDetail,
  verification_status: 'VERIFIED',
  pending_review_scopus_id: null,
  verified_scopus_id: '57200000001',
  scopus_profile_url: 'https://www.scopus.com/authid/detail.uri?authorId=57200000001',
  sync_status: 'SYNCED',
  last_successful_sync_at: '2026-12-04T12:00:00Z',
  is_public_visible: true,
  yearly_trends: [
    { year: 2024, publications: 1, citations: 15 },
    { year: 2025, publications: 1, citations: 30 },
  ],
  publications: [
    {
      id: 'pub-1',
      scopus_eid: '2-s2.0-85100000001',
      doi: '10.1016/j.future.2025.001',
      title: 'Privacy-Preserving Healthcare AI Pipelines',
      source_title: 'Future Generation Computer Systems',
      publication_year: 2025,
      document_type: 'Article',
      cited_by_count: 30,
      co_authors: [{ authname: 'Mishra A.' }, { authname: 'Tiwari P.' }],
      scopus_link_url: 'https://www.scopus.com/record/display.uri?eid=2-s2.0-85100000001',
      data_source: 'SCOPUS',
    },
  ],
};

describe('ANVESHAN Scopus Integration UI Suite', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('displays pending candidate Scopus ID for Manager verification and syncs publications after approval', async () => {
    vi.spyOn(anveshanService, 'getScholarScopus').mockResolvedValue(pendingScopusDetail);
    const verifySpy = vi
      .spyOn(anveshanService, 'verifyScholarScopus')
      .mockResolvedValue(verifiedScopusDetail);

    render(
      <ScholarScopusSection scholarId="sch-1" scholarName="Aarav Mishra" canManage />
    );

    expect(await screen.findByText(/Pending Review Scopus Author ID: 57200000001/i)).toBeInTheDocument();
    expect(screen.getByText('CANDIDATE_SUBMITTED')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Approve & Verify' }));

    await waitFor(() => {
      expect(verifySpy).toHaveBeenCalledWith(
        'sch-1',
        expect.objectContaining({ approve: true })
      );
    });
    expect(await screen.findByText('Privacy-Preserving Healthcare AI Pipelines')).toBeInTheDocument();
    expect(screen.getByText('Source: Scopus (Elsevier)')).toBeInTheDocument();
  });

  it('renders deduplicated University & Supervisor/Centre Scopus Analytics and blocks super_admin', async () => {
    const analyticsPayload: AnveshanScopusAnalytics = {
      data_source: 'SCOPUS',
      attribution: 'Source: Scopus (Elsevier)',
      verified_researchers: 2,
      pending_verification_researchers: 1,
      synced_researchers: 2,
      unique_publications: 2,
      aggregate_citations: 45,
      last_university_sync_at: '2026-12-04T12:00:00Z',
      year_trends: [{ year: 2025, publications: 2, citations: 45 }],
      h_index_distribution: [
        { bucket: '0-5', count: 0 },
        { bucket: '6-10', count: 1 },
        { bucket: '11-20', count: 1 },
        { bucket: '21+', count: 0 },
        { bucket: 'Unavailable / Restricted', count: 0 },
      ],
      researcher_metrics: [
        {
          scholar_id: 'sch-1',
          scholar_name: 'Aarav Mishra',
          scopus_author_id: '57200000001',
          subject_name: 'Computer Science',
          research_centre_name: 'School of Engineering & Technology',
          supervisor_name: 'Dr. Kavita Rao',
          total_publications: 2,
          total_citations: 45,
          h_index: 11,
        },
      ],
      supervisor_outputs: [
        {
          supervisor_id: 'sup-1',
          supervisor_name: 'Dr. Kavita Rao',
          designation: 'Professor',
          research_centre_name: 'School of Engineering & Technology',
          verified_scholars_count: 2,
          distinct_publications: 2,
          distinct_citations: 45,
        },
      ],
      centre_outputs: [
        {
          research_centre_id: 'rc-1',
          research_centre_name: 'School of Engineering & Technology',
          centre_code: 'RC-ENG',
          campus_or_college: 'Main Campus',
          verified_scholars_count: 2,
          distinct_publications: 2,
          distinct_citations: 45,
        },
      ],
      note: 'University-wide counts deduplicate co-authored Scopus publications by EID/DOI.',
    };
    vi.spyOn(anveshanService, 'getScopusAnalytics').mockResolvedValue(analyticsPayload);
    vi.spyOn(anveshanService, 'checkScopusEntitlements').mockResolvedValue({
      configured: false,
      has_inst_token: false,
      verified_at: '2026-12-04T15:00:00Z',
      endpoints: { author_retrieval_metrics: 'UNCONFIGURED' },
      message: 'ELSEVIER_API_KEY is not configured on backend.',
    });

    render(
      <AuthContext.Provider value={buildAuth()}>
        <MemoryRouter initialEntries={['/modules/anveshan/analytics']}>
          <Routes>
            <Route path="/modules/anveshan/analytics" element={<AnveshanResearchAnalyticsPage />} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );

    expect(await screen.findByText('University & Researcher Scopus Analytics')).toBeInTheDocument();
    expect(screen.getByText('University-Wide H-Index Distribution')).toBeInTheDocument();
    expect(screen.getByText('h-index 11-20')).toBeInTheDocument();
    expect(screen.getByText('Aarav Mishra')).toBeInTheDocument();
    expect(screen.getAllByText('Dr. Kavita Rao').length).toBeGreaterThan(0);
    expect(screen.getAllByText('School of Engineering & Technology').length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole('button', { name: 'Check API Entitlements' }));
    expect(await screen.findByText('ELSEVIER_API_KEY is not configured on backend.')).toBeInTheDocument();

    const saAuth = buildAuth({
      isSuperAdmin: true,
      isAdmin: true,
      user: { id: 'sa', email: 'sa@csjmu.ac.in', roles: ['super_admin'] } as AuthContextValue['user'],
    });
    render(
      <AuthContext.Provider value={saAuth}>
        <MemoryRouter initialEntries={['/modules/anveshan/analytics']}>
          <Routes>
            <Route
              path="/modules/anveshan/analytics"
              element={
                <AuthorityScopedRoute
                  allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'DEAN', 'VICE_CHANCELLOR']}
                  excludeSuperAdmin
                >
                  <div>Hidden Analytics</div>
                </AuthorityScopedRoute>
              }
            />
            <Route path="/admin/dashboard" element={<div>Admin Home</div>} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );
    expect(screen.queryByText('Hidden Analytics')).not.toBeInTheDocument();
  });

  it('renders public verified ANVESHAN researcher profile without personal contact info', async () => {
    const publicProfile: PublicResearcherProfile = {
      scholar_id: 'sch-1',
      full_name: 'Aarav Mishra',
      department: 'Department of Computer Science',
      subject_name: 'Computer Science',
      research_centre_name: 'School of Engineering & Technology',
      campus_or_college: 'Main Campus',
      research_area: 'Privacy AI',
      research_status: 'IN_PROGRESS',
      supervisor_name: 'Dr. Kavita Rao',
      scopus_author_id: '57200000001',
      scopus_profile_url: 'https://www.scopus.com/authid/detail.uri?authorId=57200000001',
      total_publications: 1,
      total_citations: 30,
      h_index: 11,
      last_successful_sync_at: '2026-12-04T12:00:00Z',
      data_source: 'SCOPUS',
      attribution: 'Source: Scopus (Elsevier)',
      scopus_subject_areas: ['Computer Science'],
      metrics_entitlement_status: 'AVAILABLE',
      citations_entitlement_status: 'AVAILABLE',
      publications: verifiedScopusDetail.publications,
      yearly_trends: [{ year: 2025, publications: 1, citations: 30 }],
    };
    vi.spyOn(anveshanService, 'getPublicResearcherProfile').mockResolvedValue(publicProfile);

    render(
      <MemoryRouter initialEntries={['/anveshan/researchers/sch-1']}>
        <Routes>
          <Route path="/anveshan/researchers/:scholarId" element={<AnveshanPublicResearchersPage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByText('Verified Scopus Profile')).toBeInTheDocument();
    expect(screen.getByText('Privacy-Preserving Healthcare AI Pipelines')).toBeInTheDocument();
    expect(screen.getAllByText('Source: Scopus (Elsevier)').length).toBeGreaterThan(0);
    expect(screen.queryByText(/aarav@csjmu\.ac\.in/i)).not.toBeInTheDocument();
  });

  it('allows candidate to submit optional Scopus Author ID from Candidate Dashboard profile', async () => {
    vi.spyOn(applicantService, 'getMyScopusProfile').mockResolvedValue(null);
    const subSpy = vi.spyOn(applicantService, 'submitScopusAuthorId').mockResolvedValue({
      verification_status: 'PENDING_VERIFICATION',
      candidate_submitted_scopus_id: '57200000001',
    });

    render(
      <ApplicantAcademicProfile
        profile={{
          id: 'ap-1',
          user_id: 'sch-1',
          email: 'aarav@csjmu.ac.in',
          first_name: 'Aarav',
          last_name: 'Mishra',
          full_name: 'Aarav Mishra',
          roles: ['applicant'],
          is_active: true,
          is_verified: true,
          created_at: '2026-12-01T00:00:00Z',
        }}
      />
    );

    const input = screen.getByLabelText('Submit Scopus Author ID');
    fireEvent.change(input, { target: { value: '57200000001' } });
    fireEvent.click(screen.getByRole('button', { name: 'Submit Scopus Author ID' }));

    await waitFor(() => {
      expect(subSpy).toHaveBeenCalledWith('57200000001');
    });
    expect(
      await screen.findByText(/Scopus Author ID submitted for ANVESHAN Research Manager verification/i)
    ).toBeInTheDocument();
  });

  it('supports Scopus Research Profile fetch preview and saving inside Supervisor Add/Edit & Profile modals and Scholar Edit modal', async () => {
    const lookupSpy = vi.spyOn(anveshanService, 'lookupScopusAuthor').mockResolvedValue({
      scopus_author_id: '57200000001',
      lookup_performed: true,
      lookup_status: 'MATCHED',
      scopus_author_name: 'Kavita Rao',
      scopus_affiliation_name: 'CSJM University',
      scopus_subject_areas: ['Computer Science'],
      total_publications: 14,
      total_citations: 190,
      h_index: 9,
      metrics_entitlement_status: 'AVAILABLE',
      duplicate_is_same_person: false,
    });
    const createSupSpy = vi.spyOn(anveshanService, 'createSupervisor').mockResolvedValue({
      id: 'sup-new',
      full_name: 'Prof. Kavita Rao',
      phone: '+91 9876543210',
      is_active: true,
      created_at: '2026-12-04T12:00:00Z',
    });
    const linkSupSpy = vi.spyOn(anveshanService, 'linkSupervisorScopus').mockResolvedValue({
      ...verifiedScopusDetail,
      scholar_id: 'sup-new',
      scholar_name: 'Prof. Kavita Rao',
      target_type: 'SUPERVISOR',
      supervisor_id: 'sup-new',
      verified_scopus_id: '57200000001',
    });

    const onSupSaved = vi.fn().mockResolvedValue(undefined);
    const { unmount } = render(
      <SupervisorFormModal
        isOpen
        editingSupervisor={null}
        centres={[]}
        subjects={[]}
        onClose={vi.fn()}
        onSaved={onSupSaved}
      />
    );

    expect(screen.getByText('Scopus Research Profile')).toBeInTheDocument();

    // Verify & Public checkboxes must default to UNCHECKED and disabled until lookup succeeds
    const verifyCb = screen.getByRole('checkbox', {
      name: /Verify Scopus profile upon saving/i,
    });
    const publicCb = screen.getByRole('checkbox', {
      name: /Show verified Scopus profile on public pages/i,
    });
    expect(verifyCb).not.toBeChecked();
    expect(verifyCb).toBeDisabled();
    expect(publicCb).not.toBeChecked();
    expect(publicCb).toBeDisabled();

    fireEvent.change(screen.getByLabelText('Full Name *'), { target: { value: 'Prof. Kavita Rao' } });
    fireEvent.change(screen.getByLabelText('Contact Number *'), { target: { value: '+91 9876543210' } });
    fireEvent.change(screen.getByLabelText('Scopus Author ID'), { target: { value: '57200000001' } });
    fireEvent.click(screen.getByRole('button', { name: 'Fetch Scopus Profile' }));

    expect(await screen.findByText('Preview Fetched Author Information')).toBeInTheDocument();
    expect(screen.getByText('CSJM University')).toBeInTheDocument();
    expect(lookupSpy).toHaveBeenCalledWith('57200000001', undefined);
    // Still unchecked by default even after preview succeeds!
    expect(verifyCb).not.toBeChecked();
    expect(verifyCb).not.toBeDisabled();

    fireEvent.click(screen.getByRole('button', { name: 'Save Supervisor' }));
    await waitFor(() => {
      expect(createSupSpy).toHaveBeenCalled();
      expect(linkSupSpy).toHaveBeenCalledWith('sup-new', {
        scopus_author_id: '57200000001',
        verify_immediately: false,
        is_public_enabled: false,
      });
    });
    unmount();

    // Test Scholar Edit modal Scopus integration (also defaults verify & public to false!)
    vi.spyOn(anveshanService, 'getScholarScopus').mockResolvedValue({
      ...verifiedScopusDetail,
      verification_status: 'UNLINKED',
      verified_scopus_id: null,
      is_public_enabled: false,
    });
    const linkScholarSpy = vi.spyOn(anveshanService, 'linkScholarScopus').mockResolvedValue(verifiedScopusDetail);

    const { unmount: unmountScholar } = render(
      <EditScholarModal
        isOpen
        scholar={{
          scholar_id: 'sch-1',
          scholar_name: 'Aarav Mishra',
          registration_number: 'PHD/2026/001',
          research_status: 'IN_PROGRESS',
          supervisor_history: [],
        }}
        centres={[]}
        subjects={[]}
        onClose={vi.fn()}
        onSaved={vi.fn().mockResolvedValue(undefined)}
      />
    );

    fireEvent.change(screen.getByLabelText('Scopus Author ID'), { target: { value: '57200000001' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save Scopus ID' }));
    await waitFor(() => {
      expect(linkScholarSpy).toHaveBeenCalledWith('sch-1', {
        scopus_author_id: '57200000001',
        verify_immediately: false,
        is_public_enabled: false,
      });
    });
    unmountScholar();

    // Test Supervisor Profile modal Scopus Refresh
    vi.spyOn(anveshanService, 'getSupervisor').mockResolvedValue({
      id: 'sup-1',
      full_name: 'Prof. Kavita Rao',
      phone: '+91 9876543210',
      is_active: true,
      created_at: '2026-12-04T12:00:00Z',
    });
    vi.spyOn(anveshanService, 'getSupervisorScopus').mockResolvedValue({
      ...verifiedScopusDetail,
      target_type: 'SUPERVISOR',
      supervisor_id: 'sup-1',
      shared_with_scholar: true,
    });
    const syncSupSpy = vi.spyOn(anveshanService, 'syncSupervisorScopus').mockResolvedValue(verifiedScopusDetail);

    render(
      <SupervisorProfileModal
        supervisor={{
          id: 'sup-1',
          full_name: 'Prof. Kavita Rao',
          phone: '+91 9876543210',
          is_active: true,
          created_at: '2026-12-04T12:00:00Z',
          scopus_verification_status: 'VERIFIED',
          verified_scopus_id: '57200000001',
        }}
        canManage
        onClose={vi.fn()}
        onEdit={vi.fn()}
        onOpenCentre={vi.fn()}
      />
    );

    expect(await screen.findByText('Shared with Research Scholars Directory')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Refresh Scopus Data' }));
    await waitFor(() => {
      expect(syncSupSpy).toHaveBeenCalledWith('sup-1');
    });
  });
});
