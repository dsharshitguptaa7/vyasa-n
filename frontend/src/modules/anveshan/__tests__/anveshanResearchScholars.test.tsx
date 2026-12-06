import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthorityScopedRoute } from '../../../components/auth/AuthorityScopedRoute';
import { AuthContext, AuthContextValue } from '../../../context/AuthContext';
import { AnveshanResearchScholarsPage } from '../pages/AnveshanResearchScholarsPage';
import { AnveshanScholarDetailPage } from '../pages/AnveshanScholarDetailPage';
import { SupervisorProfileModal, ResearchCentreProfileModal } from '../components/AnveshanDirectoryModals';
import { anveshanService } from '../services/anveshanService';
import {
  AnveshanSupervisorDetail,
  PaginatedResearchScholarsResponse,
  PhdResearchCentre,
  PhdResearchCentreDetail,
  PhdSupervisor,
  ResearchScholarDetail,
  ResearchScholarItem,
} from '../types/anveshan';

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

const sampleScholar1: ResearchScholarItem = {
  scholar_id: 'sch-1',
  user_id: 'sch-1',
  applicant_profile_id: 'ap-1',
  phd_candidate_id: 'cand-1',
  student_record_id: null,
  record_source: 'LINKED',
  scholar_name: 'Aarav Mishra',
  first_name: 'Aarav',
  last_name: 'Mishra',
  registration_number: 'PHD/2025/001',
  university_roll_number: '2401001',
  email: 'aarav@csjmu.ac.in',
  contact_number: '9876500001',
  subject_id: 'sub-cs',
  subject_name: 'Computer Science',
  department: 'Department of Computer Science',
  research_centre_id: 'rc-1',
  research_centre_name: 'School of Engineering & Technology',
  research_centre_code: 'RC-ENG',
  campus_or_college: 'Main Campus',
  supervisor_id: 'sup-2',
  supervisor_name: 'Dr. Kavita Rao',
  supervisor_designation: 'Professor',
  co_supervisor_name: 'Dr. Nitin Joshi',
  registration_date: '2025-07-15',
  registration_year: 2025,
  research_area: 'Federated Privacy in Healthcare AI',
  research_status: 'IN_PROGRESS',
  award_or_completion_date: null,
  account_status: 'ACTIVE',
  phd_case_code: 'PHD-CASE-2025-01',
  phd_workflow_stage: 'IN_EVALUATION',
  research_mode: 'FULL_TIME',
};

const sampleScholar2: ResearchScholarItem = {
  scholar_id: 'sch-2',
  user_id: 'sch-2',
  applicant_profile_id: 'ap-2',
  phd_candidate_id: null,
  student_record_id: null,
  record_source: 'APPLICANT_PROFILE',
  scholar_name: 'Priya Tiwari',
  first_name: 'Priya',
  last_name: 'Tiwari',
  registration_number: 'PHD/2022/019',
  university_roll_number: '2201019',
  email: 'priya@csjmu.ac.in',
  contact_number: '9876500002',
  subject_id: 'sub-phy',
  subject_name: 'Physics',
  department: 'Department of Physics',
  research_centre_id: 'rc-1',
  research_centre_name: 'School of Engineering & Technology',
  research_centre_code: 'RC-ENG',
  campus_or_college: 'Main Campus',
  supervisor_id: 'sup-2',
  supervisor_name: 'Dr. Kavita Rao',
  supervisor_designation: 'Professor',
  co_supervisor_name: null,
  registration_date: '2022-08-01',
  registration_year: 2022,
  research_area: 'Quantum Dot Solar Cells',
  research_status: 'AWARDED',
  award_or_completion_date: '2026-03-18',
  account_status: 'ACTIVE',
  phd_case_code: null,
  phd_workflow_stage: null,
  research_mode: null,
};

const scholarListPayload: PaginatedResearchScholarsResponse = {
  items: [sampleScholar1, sampleScholar2],
  total: 2,
  page: 1,
  page_size: 15,
  total_pages: 1,
  summary: {
    total_scholars: 2,
    currently_registered: 1,
    completed_awarded: 1,
    with_supervisor: 2,
    without_supervisor: 0,
    discontinued: 0,
  },
  available_years: [2025, 2022],
  available_campuses: ['Main Campus'],
};

const scholarDetailPayload: ResearchScholarDetail = {
  ...sampleScholar1,
  supervisor_email: 'kavita.rao@csjmu.ac.in',
  supervisor_code: 'FAC-102',
  supervisor_assigned_from: '2026-01-10',
  student_record_number: null,
  total_grievances: 0,
  open_grievances: 0,
  supervision_history: [
    {
      id: 'sv-cur',
      supervisor_id: 'sup-2',
      supervisor_name: 'Dr. Kavita Rao',
      supervisor_designation: 'Professor',
      supervisor_code: 'FAC-102',
      research_centre_id: 'rc-1',
      research_centre_name: 'School of Engineering & Technology',
      is_current: true,
      assigned_from: '2026-01-10',
      ended_at: null,
      change_reason: 'Research area specialization transfer',
    },
    {
      id: 'sv-prev',
      supervisor_id: 'sup-1',
      supervisor_name: 'Dr. Rajesh Khanna',
      supervisor_designation: 'Associate Professor',
      supervisor_code: 'FAC-101',
      research_centre_id: 'rc-1',
      research_centre_name: 'School of Engineering & Technology',
      is_current: false,
      assigned_from: '2025-07-15',
      ended_at: '2026-01-10',
      change_reason: 'Research area specialization transfer',
    },
  ],
};

describe('ANVESHAN Research Scholars Directory & Integrations', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(anveshanService, 'listRoutingSubjects').mockResolvedValue([
      {
        subject_id: 'sub-cs',
        subject_name: 'Computer Science',
        cluster_id: 'cl-1',
        cluster_name: 'Engineering & Technology',
        assistant_dean_id: 'ad-1',
        assistant_dean_user_id: 'u-ad-1',
        assistant_dean_name: 'Dr. AD',
        assistant_dean_email: 'ad@csjmu.ac.in',
        is_active: true,
      },
    ]);
    vi.spyOn(anveshanService, 'listResearchCentres').mockResolvedValue({
      items: [
        {
          id: 'rc-1',
          centre_code: 'RC-ENG',
          name: 'School of Engineering & Technology',
          centre_type: 'UNIVERSITY_DEPARTMENT',
          city_or_campus: 'Main Campus',
          is_active: true,
          supervisor_count: 2,
          candidate_count: 1,
          scholar_metrics: {
            total_scholars: 2,
            currently_registered: 1,
            completed_scholars: 1,
            associated_supervisors: 2,
          },
        },
      ],
      total: 1,
      page: 1,
      page_size: 500,
      total_pages: 1,
    });
    vi.spyOn(anveshanService, 'listSupervisors').mockResolvedValue({
      items: [
        {
          id: 'sup-2',
          full_name: 'Dr. Kavita Rao',
          designation: 'Professor',
          employee_or_faculty_code: 'FAC-102',
          research_centre_id: 'rc-1',
          research_centre_name: 'School of Engineering & Technology',
          subject_id: 'sub-cs',
          subject_name: 'Computer Science',
          is_active: true,
          candidate_count: 2,
        },
      ],
      total: 1,
      page: 1,
      page_size: 500,
      total_pages: 1,
    });
    vi.spyOn(anveshanService, 'getScholarScopus').mockResolvedValue({
      scholar_id: 'sch-1',
      scholar_name: 'Aarav Mishra',
      verification_status: 'UNLINKED',
      scopus_subject_areas: [],
      metrics_entitlement_status: 'UNKNOWN',
      citations_entitlement_status: 'UNKNOWN',
      sync_status: 'NEVER_SYNCED',
      is_public_enabled: true,
      is_public_visible: false,
      data_source: 'SCOPUS',
      attribution: 'Source: Scopus (Elsevier)',
      publications: [],
      yearly_trends: [],
      link_history: [],
      sync_logs: [],
    });
  });

  it('renders Research Scholars Directory with summary counts, filters, and empty state', async () => {
    const listSpy = vi
      .spyOn(anveshanService, 'listScholars')
      .mockResolvedValueOnce(scholarListPayload)
      .mockResolvedValueOnce({
        ...scholarListPayload,
        items: [],
        total: 0,
        total_pages: 0,
      });

    render(
      <AuthContext.Provider value={buildAuth()}>
        <MemoryRouter initialEntries={['/modules/anveshan/scholars']}>
          <Routes>
            <Route path="/modules/anveshan/scholars" element={<AnveshanResearchScholarsPage />} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );

    expect(await screen.findByText('Research Scholars Directory')).toBeInTheDocument();
    expect(screen.getByText('Aarav Mishra')).toBeInTheDocument();
    expect(screen.getByText('Priya Tiwari')).toBeInTheDocument();
    expect(screen.getByText('Federated Privacy in Healthcare AI')).toBeInTheDocument();
    expect(screen.getByText('Co-Supervisor: Dr. Nitin Joshi')).toBeInTheDocument();

    // Filter by status triggers filtered API query and shows clean empty state
    fireEvent.change(screen.getByLabelText('Filter by Research Status'), {
      target: { value: 'DISCONTINUED' },
    });

    await waitFor(() => {
      expect(listSpy).toHaveBeenLastCalledWith(
        expect.objectContaining({
          research_status: 'DISCONTINUED',
          page: 1,
        })
      );
    });
    expect(await screen.findByText('No research scholars found')).toBeInTheDocument();
  });

  it('displays Scholar Profile with historical supervision chain intact and allows Manager reassignment', async () => {
    vi.spyOn(anveshanService, 'getScholarDetail').mockResolvedValue(scholarDetailPayload);
    const assignSpy = vi.spyOn(anveshanService, 'assignScholarSupervisor').mockResolvedValue(
      scholarDetailPayload
    );

    render(
      <AuthContext.Provider value={buildAuth()}>
        <MemoryRouter initialEntries={['/modules/anveshan/scholars/sch-1']}>
          <Routes>
            <Route
              path="/modules/anveshan/scholars/:scholarId"
              element={<AnveshanScholarDetailPage />}
            />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );

    const headings = await screen.findAllByRole('heading', { name: 'Aarav Mishra' });
    expect(headings.length).toBeGreaterThan(0);
    expect(screen.getByText('Supervision History')).toBeInTheDocument();
    expect(screen.getByText('Current Supervisor')).toBeInTheDocument();
    expect(screen.getByText('Previously Assigned')).toBeInTheDocument();
    expect(screen.getByText('Dr. Rajesh Khanna')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Change Supervisor' }));
    expect(
      await screen.findByText(/keeps the existing supervisor in the scholar's historical supervision record/i)
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Save New Supervisor' }));

    await waitFor(() => {
      expect(assignSpy).toHaveBeenCalledWith(
        'sch-1',
        expect.objectContaining({ supervisor_id: 'sup-2' })
      );
    });
  });

  it('shows Currently Guided, Previously Guided, Completed / Awarded, and Total Scholars in Supervisor profile modal', async () => {
    const sup: PhdSupervisor = {
      id: 'sup-1',
      full_name: 'Dr. Rajesh Khanna',
      designation: 'Associate Professor',
      is_active: true,
      candidate_count: 0,
    };
    const supDetail: AnveshanSupervisorDetail = {
      ...sup,
      scholar_metrics: {
        currently_guided: 1,
        previously_guided: 1,
        completed_awarded: 1,
        total_scholars: 3,
      },
      currently_guided_scholars: [
        {
          scholar_id: 'sch-3',
          scholar_name: 'Neha Kulkarni',
          registration_number: 'PHD/2025/003',
          subject_name: 'Computer Science',
          research_centre_name: 'School of Engineering & Technology',
          research_status: 'IN_PROGRESS',
          assigned_from: '2025-09-01',
        },
      ],
      previously_guided_scholars: [
        {
          scholar_id: 'sch-1',
          scholar_name: 'Aarav Mishra',
          registration_number: 'PHD/2025/001',
          subject_name: 'Computer Science',
          research_centre_name: 'School of Engineering & Technology',
          research_status: 'IN_PROGRESS',
          assigned_from: '2025-07-15',
          ended_at: '2026-01-10',
          change_reason: 'Specialization transfer',
        },
      ],
      completed_scholars: [
        {
          scholar_id: 'sch-4',
          scholar_name: 'Vikram Singh',
          registration_number: 'PHD/2021/004',
          subject_name: 'Computer Science',
          research_centre_name: 'School of Engineering & Technology',
          research_status: 'AWARDED',
          assigned_from: '2021-07-01',
          award_or_completion_date: '2025-11-20',
        },
      ],
    };
    vi.spyOn(anveshanService, 'getSupervisor').mockResolvedValue(supDetail);

    render(
      <SupervisorProfileModal
        supervisor={sup}
        canManage={false}
        onClose={vi.fn()}
        onEdit={vi.fn()}
        onOpenCentre={vi.fn()}
        onOpenScholar={vi.fn()}
      />
    );

    expect(await screen.findByText('Currently Guided Scholars')).toBeInTheDocument();
    expect(screen.getByText('Previously Guided Scholars')).toBeInTheDocument();
    expect(screen.getByText('Completed / Awarded Scholars')).toBeInTheDocument();
    expect(screen.getByText('Total Scholars')).toBeInTheDocument();
    expect(screen.getByText('Neha Kulkarni')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Previously Guided (1)' }));
    expect(screen.getByText('Aarav Mishra')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Completed / Awarded (1)' }));
    expect(screen.getByText('Vikram Singh')).toBeInTheDocument();
  });

  it('shows actual associated scholars and completion counts in Research Centre profile modal', async () => {
    const centre: PhdResearchCentre = {
      id: 'rc-1',
      centre_code: 'RC-ENG',
      name: 'School of Engineering & Technology',
      centre_type: 'UNIVERSITY_DEPARTMENT',
      city_or_campus: 'Main Campus',
      is_active: true,
      supervisor_count: 1,
      candidate_count: 2,
    };
    const centreDetail: PhdResearchCentreDetail = {
      ...centre,
      supervisors: [],
      scholar_metrics: {
        total_scholars: 2,
        currently_registered: 1,
        completed_scholars: 1,
        associated_supervisors: 1,
      },
      scholars: [
        {
          scholar_id: 'sch-1',
          scholar_name: 'Aarav Mishra',
          registration_number: 'PHD/2025/001',
          subject_name: 'Computer Science',
          supervisor_name: 'Dr. Kavita Rao',
          research_status: 'IN_PROGRESS',
          registration_year: 2025,
        },
        {
          scholar_id: 'sch-2',
          scholar_name: 'Priya Tiwari',
          registration_number: 'PHD/2022/019',
          subject_name: 'Physics',
          supervisor_name: 'Dr. Kavita Rao',
          research_status: 'AWARDED',
          registration_year: 2022,
        },
      ],
    };
    vi.spyOn(anveshanService, 'getResearchCentre').mockResolvedValue(centreDetail);

    render(
      <ResearchCentreProfileModal
        centre={centre}
        canManage={false}
        onClose={vi.fn()}
        onEdit={vi.fn()}
        onOpenSupervisor={vi.fn()}
        onAddSupervisorToCentre={vi.fn()}
        onOpenScholar={vi.fn()}
      />
    );

    expect(await screen.findByText('Total Associated Scholars')).toBeInTheDocument();
    expect(screen.getByText('Currently Registered Scholars')).toBeInTheDocument();
    expect(screen.getByText('Completed Scholars')).toBeInTheDocument();
    expect(screen.getByText('Associated Research Scholars (2)')).toBeInTheDocument();
    expect(screen.getByText('Priya Tiwari')).toBeInTheDocument();
  });

  it('blocks Super Admin and read-only enforcement hides Manager mutation buttons for Assistant Dean', async () => {
    vi.spyOn(anveshanService, 'listScholars').mockResolvedValue(scholarListPayload);

    const saAuth = buildAuth({
      isSuperAdmin: true,
      isAdmin: true,
      user: { id: 'sa', email: 'sa@csjmu.ac.in', roles: ['super_admin'] } as AuthContextValue['user'],
    });
    const { unmount } = render(
      <AuthContext.Provider value={saAuth}>
        <MemoryRouter initialEntries={['/modules/anveshan/scholars']}>
          <Routes>
            <Route
              path="/modules/anveshan/scholars"
              element={
                <AuthorityScopedRoute
                  allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'DEAN', 'VICE_CHANCELLOR']}
                  excludeSuperAdmin
                >
                  <div>Blocked Scholars Directory</div>
                </AuthorityScopedRoute>
              }
            />
            <Route path="/admin/dashboard" element={<div>Admin Home</div>} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );
    expect(screen.queryByText('Blocked Scholars Directory')).not.toBeInTheDocument();
    unmount();

    const adAuth = buildAuth({
      isManager: false,
      isAssistantDean: true,
      authorityRole: 'ASSISTANT_DEAN',
      persona: 'assistant_dean',
    });
    render(
      <AuthContext.Provider value={adAuth}>
        <MemoryRouter initialEntries={['/modules/anveshan/scholars']}>
          <Routes>
            <Route path="/modules/anveshan/scholars" element={<AnveshanResearchScholarsPage />} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );
    expect(await screen.findByText('Aarav Mishra')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Edit' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Change Supervisor/i })).not.toBeInTheDocument();
  });
});
