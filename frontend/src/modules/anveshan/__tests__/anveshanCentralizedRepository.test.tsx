import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthContext, AuthContextValue } from '../../../context/AuthContext';
import { AnveshanResearcherDetailPage } from '../pages/AnveshanResearcherDetailPage';
import { AnveshanResearcherRepositoryPage } from '../pages/AnveshanResearcherRepositoryPage';
import { anveshanService } from '../services/anveshanService';
import { ResearcherProfileFull } from '../types/researchers';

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

const fullFacultyProfile: ResearcherProfileFull = {
  category: 'FACULTY_RESEARCHER',
  entity_id: 'fac-1',
  full_name: 'Dr. Kavita Sen',
  is_active: true,
  overview: {
    category: 'FACULTY_RESEARCHER',
    institutional_id: 'FAC-201',
    department_or_subject: 'Computer Science',
    research_centre_name: 'School of Computing',
    campus_or_college: 'Main Campus',
  },
  institutional_info: {
    employee_or_faculty_code: 'FAC-201',
    designation: 'Associate Professor',
    email: 'kavita@csjmu.ac.in',
    phone: '9876543211',
    date_of_birth: '1976-02-29',
    calculated_superannuation_date: '2038-02-28',
    effective_superannuation_date: '2038-02-28',
    is_superannuation_overridden: false,
    superannuation_review_required: false,
    superannuation_history: [],
  },
  research_interests_expertise: {
    academic_qualifications: 'Ph.D. (IIT Delhi)',
    research_expertise: 'Distributed AI',
    research_interests: 'Federated Learning',
    scopus_subject_areas: ['Computer Science'],
  },
  scopus_profile: {
    scholar_id: 'fac-1',
    scholar_name: 'Dr. Kavita Sen',
    verification_status: 'VERIFIED',
    verified_scopus_id: '57194700845',
    scopus_subject_areas: ['Computer Science'],
    total_publications: 12,
    total_citations: 140,
    h_index: null,
    metrics_entitlement_status: 'ENTITLEMENT_RESTRICTED',
    citations_entitlement_status: 'AVAILABLE',
    sync_status: 'SUCCESS',
    is_public_enabled: true,
    yearly_counts: [],
    link_history: [],
    sync_logs: [],
  },
  publications: [
    {
      id: 'pub-1',
      title: 'Federated Lattice Consensus',
      source_title: 'IEEE TIFS',
      publication_year: 2025,
      cited_by_count: 14,
      doi: '10.1109/tifs.2025.1',
      co_authors: [],
      data_source: 'SCOPUS_SEARCH',
    },
  ],
  research_metrics: {
    total_publications: 12,
    total_citations: 140,
    h_index: null,
    citation_count_by_year: {},
    attribution: 'Source: Elsevier Scopus',
  },
  supervision: {
    applicable: true,
    metrics: {
      currently_guided: 0,
      completed_awarded: 1,
      previously_guided: 1,
      total_scholars: 1,
    },
    currently_guided_scholars: [],
    completed_scholars: [],
    previously_guided_scholars: [],
  },
  verification_visibility: {
    scopus_verification_status: 'VERIFIED',
    is_scopus_public_enabled: true,
    public_settings: {
      target_type: 'FACULTY_RESEARCHER',
      target_id: 'fac-1',
      target_name: 'Dr. Kavita Sen',
      is_public_visible: true,
      is_photo_public: false,
      is_qualifications_public: true,
      is_interests_public: true,
      is_co_supervisor_public: false,
      is_achievements_public: false,
    },
  },
  activity_sync_history: [
    {
      timestamp: '2026-12-05T08:00:00Z',
      kind: 'SCOPUS_SYNC',
      title: 'Scopus MANUAL — SUCCESS',
      details: 'Fetched 12 publications',
    },
  ],
};

describe('ANVESHAN Centralized Researcher Repository & Profile UI', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(anveshanService, 'listRoutingSubjects').mockResolvedValue([
      { subject_id: 'sub-1', subject_name: 'Computer Science' } as any,
    ]);
    vi.spyOn(anveshanService, 'listResearchCentres').mockResolvedValue({
      items: [{ id: 'rc-1', name: 'School of Computing', centre_type: 'UNIVERSITY_DEPARTMENT', is_active: true }] as any,
      total: 1,
      page: 1,
      page_size: 500,
      total_pages: 1,
    });
    vi.spyOn(anveshanService, 'listSupervisors').mockResolvedValue({
      items: [] as any,
      total: 0,
      page: 1,
      page_size: 500,
      total_pages: 0,
    });
  });

  it('renders all 3 categories, analytics, category switching, and Add Scholar with Scopus Fetch preview', async () => {
    vi.spyOn(anveshanService, 'getResearcherAnalytics').mockResolvedValue({
      total_researchers: 3,
      total_research_scholars: 1,
      active_research_scholars: 1,
      inactive_research_scholars: 0,
      pending_incomplete_records: 2,
      excluded_closed_phd_candidates: 1,
      total_supervisors: 1,
      total_faculty_researchers: 1,
      active_researchers: 3,
      inactive_researchers: 0,
      verified_scopus_profiles: 2,
      pending_scopus_verifications: 0,
      public_profiles_enabled: 1,
      deduplicated_publications_count: 15,
      deduplicated_citations_count: 200,
      by_department: [{ name: 'Computer Science', scholars: 1, supervisors: 1, faculty_researchers: 1, total: 3 }],
      by_research_centre: [{ id: 'rc-1', name: 'School of Computing', scholars: 1, supervisors: 1, faculty_researchers: 1, total: 3 }],
      superannuation_review_alerts: 0,
    });
    const listSpy = vi.spyOn(anveshanService, 'listResearchers').mockResolvedValue({
      items: [
        {
          category: 'SCHOLAR',
          entity_id: 'sch-1',
          full_name: 'Ananya Verma',
          institutional_id: 'PHD/2026/01',
          record_source: 'MANUAL',
          designation_or_status: 'IN_PROGRESS',
          department_or_subject: 'Computer Science',
          research_centre_name: 'School of Computing',
          active_scholars_count: 0,
          scopus_verification_status: 'VERIFIED',
          verified_scopus_id: '57194700845',
          total_publications: 5,
          is_active: true,
          is_public_visible: true,
          superannuation_review_required: false,
        },
        {
          category: 'FACULTY_RESEARCHER',
          entity_id: 'fac-1',
          full_name: 'Dr. Kavita Sen',
          institutional_id: 'FAC-201',
          designation_or_status: 'Associate Professor',
          department_or_subject: 'Computer Science',
          research_centre_name: 'School of Computing',
          active_scholars_count: 0,
          scopus_verification_status: 'VERIFIED',
          verified_scopus_id: '57194700845',
          total_publications: 12,
          is_active: true,
          is_public_visible: false,
          superannuation_review_required: false,
        },
      ],
      total: 2,
      page: 1,
      page_size: 20,
      total_pages: 1,
      summary: {
        total_researchers: 3,
        total_research_scholars: 1,
        total_supervisors: 1,
        total_faculty_researchers: 1,
        active_researchers: 3,
        verified_scopus_profiles: 2,
      },
      available_departments: ['Computer Science'],
      available_designations: ['Associate Professor'],
      available_research_areas: [],
    });

    vi.spyOn(anveshanService, 'lookupScopusAuthor').mockResolvedValue({
      scopus_author_id: '57194700845',
      lookup_performed: true,
      lookup_status: 'PARTIAL_SEARCH_FALLBACK',
      scopus_author_name: 'Ananya Verma',
      scopus_affiliation_name: 'CSJMU Kanpur',
      scopus_subject_areas: ['Computer Science'],
      total_publications: 5,
      total_citations: 25,
      h_index: null,
      metrics_entitlement_status: 'ENTITLEMENT_RESTRICTED',
      co_authors: ['Prof. Arvind Mishra'],
      recent_publications: [{ title: 'Graph Neural Verifier', publication_year: 2025, cited_by_count: 4 }],
    });
    const createScholarSpy = vi.spyOn(anveshanService, 'createScholar').mockResolvedValue({
      scholar_id: 'sch-new',
      scholar_name: 'Neha Singh',
      record_source: 'MANUAL',
      research_status: 'REGISTERED',
      account_status: 'MANUAL',
      supervisor_email: null,
      supervisor_code: null,
      supervisor_assigned_from: null,
      supervision_history: [],
      student_record_number: null,
      total_grievances: 0,
      open_grievances: 0,
    } as any);

    render(
      <AuthContext.Provider value={buildAuth()}>
        <MemoryRouter>
          <AnveshanResearcherRepositoryPage />
        </MemoryRouter>
      </AuthContext.Provider>
    );

    expect(await screen.findByText('Ananya Verma')).toBeInTheDocument();
    expect(screen.getByText('Dr. Kavita Sen')).toBeInTheDocument();
    expect(screen.getByText('MANUAL')).toBeInTheDocument();
    expect(screen.getByText(/Active: 1 • Inactive: 0/i)).toBeInTheDocument();
    expect(screen.getByText(/Pending \/ Incomplete: 2/i)).toBeInTheDocument();

    // Switch category tab
    fireEvent.click(screen.getByRole('tab', { name: /Faculty Researchers \(1\)/i }));
    await waitFor(() => {
      expect(listSpy).toHaveBeenCalledWith(expect.objectContaining({ category: 'FACULTY_RESEARCHER' }));
    });

    // Open Add Research Scholar modal and run Fetch Scopus Profile
    fireEvent.click(screen.getByRole('button', { name: /\+ Add Research Scholar/i }));
    fireEvent.change(screen.getByLabelText(/Full Name \*/i), { target: { value: 'Neha Singh' } });
    fireEvent.change(screen.getByLabelText(/Scopus Author ID/i), { target: { value: '57194700845' } });
    fireEvent.click(screen.getByRole('button', { name: /Fetch Scopus Profile/i }));

    expect(await screen.findByText(/Graph Neural Verifier/i)).toBeInTheDocument();
    expect(screen.getByText(/Prof\. Arvind Mishra/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Register Scholar/i }));
    await waitFor(() => {
      expect(createScholarSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          full_name: 'Neha Singh',
          scopus_author_id: '57194700845',
        })
      );
    });
  });

  it('renders 9-tab Researcher Profile and submits Manager superannuation override with mandatory reason', async () => {
    vi.spyOn(anveshanService, 'getResearcherFullProfile').mockResolvedValue(fullFacultyProfile);
    const overrideSpy = vi
      .spyOn(anveshanService, 'overrideFacultySuperannuation')
      .mockResolvedValue({
        ...fullFacultyProfile,
        institutional_info: {
          ...fullFacultyProfile.institutional_info,
          effective_superannuation_date: '2040-03-31',
          is_superannuation_overridden: true,
          superannuation_override_reason: 'Executive Council Extension',
        },
      });

    render(
      <AuthContext.Provider value={buildAuth()}>
        <MemoryRouter initialEntries={['/modules/anveshan/researchers/FACULTY_RESEARCHER/fac-1']}>
          <Routes>
            <Route
              path="/modules/anveshan/researchers/:category/:entityId"
              element={<AnveshanResearcherDetailPage />}
            />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );

    expect(await screen.findByText('Dr. Kavita Sen')).toBeInTheDocument();
    for (const label of [
      'Overview',
      'Institutional Info',
      'Research & Expertise',
      'Scopus Profile',
      'Publications',
      'Research Metrics',
      'Supervision',
      'Verification & Visibility',
      'Activity / Sync History',
    ]) {
      expect(screen.getByRole('tab', { name: label })).toBeInTheDocument();
    }

    fireEvent.click(screen.getByRole('tab', { name: 'Institutional Info' }));
    expect((await screen.findAllByText('2038-02-28')).length).toBeGreaterThanOrEqual(1);

    fireEvent.change(screen.getByLabelText(/Effective Superannuation Date \*/i), {
      target: { value: '2040-03-31' },
    });
    fireEvent.change(screen.getByLabelText(/Mandatory Override Reason \*/i), {
      target: { value: 'Executive Council Extension' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Save Override/i }));

    await waitFor(() => {
      expect(overrideSpy).toHaveBeenCalledWith('fac-1', {
        override_date: '2040-03-31',
        reason: 'Executive Council Extension',
      });
    });

    fireEvent.click(screen.getByRole('tab', { name: 'Publications' }));
    expect(await screen.findByText('Federated Lattice Consensus')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: 'Activity / Sync History' }));
    expect(await screen.findByText('Scopus MANUAL — SUCCESS')).toBeInTheDocument();
  });

  it('displays DEF-06 source badges and allows Faculty Researcher registration without phone while validating non-empty phone (DEF-07)', async () => {
    vi.spyOn(anveshanService, 'getResearcherAnalytics').mockResolvedValue({
      total_researchers: 2,
      total_research_scholars: 2,
      active_research_scholars: 1,
      inactive_research_scholars: 1,
      pending_incomplete_records: 5,
      excluded_closed_phd_candidates: 2,
      total_supervisors: 0,
      total_faculty_researchers: 0,
      active_researchers: 1,
      inactive_researchers: 1,
      verified_scopus_profiles: 0,
      pending_scopus_verifications: 0,
      public_profiles_enabled: 0,
      deduplicated_publications_count: 0,
      deduplicated_citations_count: 0,
      by_department: [],
      by_research_centre: [{ id: null, name: 'Unassigned / Pending Centre', scholars: 2, supervisors: 0, faculty_researchers: 0, total: 2 }],
      superannuation_review_alerts: 0,
    });
    vi.spyOn(anveshanService, 'listResearchers').mockResolvedValue({
      items: [
        {
          category: 'SCHOLAR',
          entity_id: 's-ap',
          full_name: 'Portal Scholar',
          record_source: 'APPLICANT_PROFILE',
          designation_or_status: 'REGISTERED',
          active_scholars_count: 0,
          scopus_verification_status: 'UNLINKED',
          is_active: true,
          is_public_visible: false,
          superannuation_review_required: false,
        },
        {
          category: 'SCHOLAR',
          entity_id: 's-trk',
          full_name: 'Tracked Scholar',
          record_source: 'PHD_TRACKING',
          designation_or_status: 'IN_PROGRESS',
          active_scholars_count: 0,
          scopus_verification_status: 'UNLINKED',
          is_active: false,
          is_public_visible: false,
          superannuation_review_required: false,
        },
      ],
      total: 2,
      page: 1,
      page_size: 20,
      total_pages: 1,
      summary: {
        total_researchers: 2,
        total_research_scholars: 2,
        active_research_scholars: 1,
        inactive_research_scholars: 1,
        pending_incomplete_records: 5,
        excluded_closed_phd_candidates: 2,
        total_supervisors: 0,
        total_faculty_researchers: 0,
        active_researchers: 1,
        verified_scopus_profiles: 0,
      },
      available_departments: [],
      available_designations: [],
      available_research_areas: [],
    });
    const createSupSpy = vi.spyOn(anveshanService, 'createSupervisor').mockResolvedValue({
      id: 'fr-new',
      faculty_category: 'FACULTY_RESEARCHER',
      full_name: 'Dr. NoPhone UI',
      phone: null,
      is_active: true,
    } as any);

    render(
      <AuthContext.Provider value={buildAuth()}>
        <MemoryRouter>
          <AnveshanResearcherRepositoryPage />
        </MemoryRouter>
      </AuthContext.Provider>
    );

    expect(await screen.findByText('APPLICANT_PROFILE')).toBeInTheDocument();
    expect(screen.getByText('PHD_TRACKING')).toBeInTheDocument();
    expect(screen.getByText(/Active: 1 • Inactive: 1/i)).toBeInTheDocument();
    expect(screen.getByText(/Pending \/ Incomplete: 5/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /\+ Add Faculty Researcher/i }));
    const phoneInput = await screen.findByLabelText(/Contact Number \(Optional\)/i);
    expect(phoneInput).not.toBeRequired();

    fireEvent.change(screen.getByLabelText(/Full Name \*/i), { target: { value: 'Dr. NoPhone UI' } });
    fireEvent.change(phoneInput, { target: { value: 'invalid!' } });
    fireEvent.click(screen.getByRole('button', { name: /Save Faculty Researcher/i }));
    expect(
      await screen.findByText(/Contact number may only contain digits/i)
    ).toBeInTheDocument();
    expect(createSupSpy).not.toHaveBeenCalled();

    fireEvent.change(phoneInput, { target: { value: '' } });
    fireEvent.click(screen.getByRole('button', { name: /Save Faculty Researcher/i }));
    await waitFor(() => {
      expect(createSupSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          faculty_category: 'FACULTY_RESEARCHER',
          full_name: 'Dr. NoPhone UI',
          phone: null,
        })
      );
    });
  });

  it('renders Supervisor visibility badges, completeness indicators, visibility filter, and Manager-only Manage Visibility navigating to Tab 8', async () => {
    vi.spyOn(anveshanService, 'listRoutingSubjects').mockResolvedValue([]);
    vi.spyOn(anveshanService, 'listResearchCentres').mockResolvedValue([]);
    vi.spyOn(anveshanService, 'listSupervisors').mockResolvedValue([]);
    vi.spyOn(anveshanService, 'getResearcherAnalytics').mockResolvedValue({
      total_researchers: 3,
      total_research_scholars: 0,
      active_research_scholars: 0,
      inactive_research_scholars: 0,
      pending_incomplete_records: 0,
      excluded_closed_phd_candidates: 0,
      total_supervisors: 3,
      total_faculty_researchers: 0,
      active_researchers: 3,
      inactive_researchers: 0,
      verified_scopus_profiles: 0,
      pending_scopus_verifications: 0,
      public_profiles_enabled: 1,
      deduplicated_publications_count: 0,
      deduplicated_citations_count: 0,
      by_department: [],
      by_research_centre: [],
      superannuation_review_alerts: 0,
    });

    const listSpy = vi.spyOn(anveshanService, 'listResearchers').mockResolvedValue({
      items: [
        {
          category: 'SUPERVISOR',
          entity_id: 'sup-pub',
          full_name: 'Dr. Pub Complete',
          active_scholars_count: 1,
          scopus_verification_status: 'UNLINKED',
          is_active: true,
          is_public_visible: true,
          has_public_profile: true,
          public_visibility_status: 'PUBLIC',
          missing_public_fields: [],
        },
        {
          category: 'SUPERVISOR',
          entity_id: 'sup-priv',
          full_name: 'Dr. Priv Incomplete',
          active_scholars_count: 1,
          scopus_verification_status: 'UNLINKED',
          is_active: true,
          is_public_visible: false,
          has_public_profile: true,
          public_visibility_status: 'PRIVATE',
          missing_public_fields: ['research_interests'],
        },
        {
          category: 'SUPERVISOR',
          entity_id: 'sup-none',
          full_name: 'Dr. Not Created',
          active_scholars_count: 0,
          scopus_verification_status: 'UNLINKED',
          is_active: true,
          is_public_visible: false,
          has_public_profile: false,
          public_visibility_status: 'NOT_CONFIGURED',
          missing_public_fields: ['academic_qualifications', 'research_interests', 'public_profile'],
        },
      ],
      total: 3,
      page: 1,
      page_size: 20,
      total_pages: 1,
      summary: {
        total_researchers: 3,
        total_research_scholars: 0,
        total_supervisors: 3,
        total_faculty_researchers: 0,
        active_researchers: 3,
        verified_scopus_profiles: 0,
      },
      available_departments: [],
      available_designations: [],
      available_research_areas: [],
    });

    vi.spyOn(anveshanService, 'getResearcherFullProfile').mockResolvedValue(fullFacultyProfile);
    vi.spyOn(anveshanService, 'getSupervisorPublicSettings').mockResolvedValue({
      target_type: 'SUPERVISOR',
      target_id: 'sup-priv',
      is_public_visible: false,
      is_photo_public: false,
      is_qualifications_public: false,
      is_interests_public: false,
      is_co_supervisor_public: false,
      is_achievements_public: false,
    });

    const { unmount } = render(
      <AuthContext.Provider value={buildAuth({ isManager: true })}>
        <MemoryRouter initialEntries={['/modules/anveshan/researchers']}>
          <Routes>
            <Route
              path="/modules/anveshan/researchers"
              element={<AnveshanResearcherRepositoryPage />}
            />
            <Route
              path="/modules/anveshan/researchers/:category/:entityId"
              element={<AnveshanResearcherDetailPage />}
            />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );

    await waitFor(() => {
      expect(screen.getByText('Dr. Pub Complete')).toBeInTheDocument();
      expect(screen.getByText('Complete')).toBeInTheDocument();
      expect(screen.getAllByText('Incomplete').length).toBe(2);
      expect(screen.getByText(/Missing: Research Interests$/i)).toBeInTheDocument();
      expect(
        screen.getByText(/Missing: Academic Qualifications, Research Interests, Public Profile Setup/i)
      ).toBeInTheDocument();
    });

    const visSelect = screen.getByLabelText(/Public Visibility/i);
    fireEvent.change(visSelect, { target: { value: 'NOT_CONFIGURED' } });
    await waitFor(() => {
      expect(listSpy).toHaveBeenCalledWith(
        expect.objectContaining({ visibility: 'NOT_CONFIGURED' })
      );
    });

    const manageLinks = screen.getAllByRole('link', { name: /Manage Visibility/i });
    expect(manageLinks[1]).toHaveAttribute(
      'href',
      '/modules/anveshan/researchers/SUPERVISOR/sup-priv?tab=visibility'
    );

    fireEvent.click(manageLinks[1]);
    await waitFor(() => {
      expect(screen.getByText(/8\. Verification & Public Directory Visibility/i)).toBeInTheDocument();
    });

    unmount();

    // Non-Manager (Assistant Dean) does not see Manage Visibility or Public Visibility filter
    render(
      <AuthContext.Provider
        value={buildAuth({
          isManager: false,
          isAssistantDean: true,
          authorityRole: 'ASSISTANT_DEAN',
          persona: 'assistant_dean',
        })}
      >
        <MemoryRouter initialEntries={['/modules/anveshan/researchers']}>
          <Routes>
            <Route
              path="/modules/anveshan/researchers"
              element={<AnveshanResearcherRepositoryPage />}
            />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );

    await waitFor(() => {
      expect(screen.getByText('Dr. Pub Complete')).toBeInTheDocument();
    });
    expect(screen.queryByLabelText(/Public Visibility/i)).not.toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /Manage Visibility/i })).not.toBeInTheDocument();
  });
});
