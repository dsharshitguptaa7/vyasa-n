import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthorityScopedRoute } from '../../../components/auth/AuthorityScopedRoute';
import { UnifiedSidebar } from '../../../components/layout/UnifiedSidebar';
import { getAnveshanNavItems, getSamikshaNavItems } from '../../../config/navigation';
import { AuthContext, AuthContextValue } from '../../../context/AuthContext';
import { isDestinationAllowedForAuth } from '../../../utils/personaRouting';
import { PhdCandidateRegisterPage } from '../../sama-veda/phd/pages/PhdCandidateRegisterPage';
import { phdTrackingService } from '../../sama-veda/phd/services/phdTrackingService';
import { AnveshanDirectoriesPage } from '../pages/AnveshanDirectoriesPage';
import { anveshanService } from '../services/anveshanService';

function buildAuth(overrides: Partial<AuthContextValue>): AuthContextValue {
  return {
    user: {
      id: 'u1',
      email: 'actor@csjmu.ac.in',
      roles: ['authority'],
      first_name: 'Test',
      last_name: 'Actor',
    } as AuthContextValue['user'],
    token: 'tok',
    isAuthenticated: true,
    isLoading: false,
    isAdmin: false,
    isSuperAdmin: false,
    isViceChancellor: false,
    isAuthority: true,
    isApplicant: false,
    isManager: false,
    isAssistantDean: false,
    isAssociateDean: false,
    isDean: false,
    authorityRole: null,
    authorityId: 'a1',
    authorityDesignation: null,
    persona: 'authority',
    displayName: 'Test Actor',
    login: vi.fn(),
    completeTwoFactorAuth: vi.fn(),
    logout: vi.fn(),
    refreshUser: vi.fn(),
    ...overrides,
  };
}

describe('ANVESHAN Relocated Supervisor & Research Centre Directories', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('places Supervisor Directory and Research Centre Directory under ANVESHAN and removes them from SAMIKSHA nav', () => {
    const mgrAuth = buildAuth({ isManager: true, authorityRole: 'MANAGER' });
    const anveshanNav = getAnveshanNavItems(mgrAuth);
    expect(anveshanNav.map((i) => ({ id: i.id, label: i.label, path: i.path }))).toEqual([
      {
        id: 'anveshan-researcher-repository',
        label: 'Researcher Repository',
        path: '/modules/anveshan/researchers',
      },
      {
        id: 'anveshan-supervisors',
        label: 'Supervisor Directory',
        path: '/modules/anveshan/supervisors',
      },
      {
        id: 'anveshan-research-centres',
        label: 'Research Centre Directory',
        path: '/modules/anveshan/research-centres',
      },
      {
        id: 'anveshan-research-scholars',
        label: 'Research Scholars Directory',
        path: '/modules/anveshan/scholars',
      },
      {
        id: 'anveshan-research-analytics',
        label: 'Research Analytics',
        path: '/modules/anveshan/analytics',
      },
      {
        id: 'anveshan-document-review-queue',
        label: 'Document Review Queue',
        path: '/modules/anveshan/documents/reviews',
      },
    ]);

    const samikshaNav = getSamikshaNavItems(mgrAuth);
    expect(samikshaNav.some((i) => i.id === 'phd-registries')).toBe(false);
    expect(samikshaNav.some((i) => i.id === 'phd-dashboard')).toBe(true);
    expect(samikshaNav.some((i) => i.id === 'phd-register')).toBe(true);
    expect(samikshaNav.some((i) => i.id === 'publications')).toBe(true);
  });

  it('enforces RBAC and Super Admin operational exclusion across ANVESHAN nav, destination guard, and route guard', () => {
    const superAdminAuth = buildAuth({
      isSuperAdmin: true,
      isAdmin: true,
      isManager: true,
      user: {
        id: 'sa',
        email: 'sa@csjmu.ac.in',
        roles: ['super_admin'],
      } as AuthContextValue['user'],
    });
    expect(getAnveshanNavItems(superAdminAuth)).toEqual([]);
    expect(isDestinationAllowedForAuth('/modules/anveshan/supervisors', superAdminAuth)).toBe(false);
    expect(isDestinationAllowedForAuth('/modules/anveshan/scholars', superAdminAuth)).toBe(false);

    const applicantAuth = buildAuth({
      isApplicant: true,
      isAuthority: false,
      user: {
        id: 'app',
        email: 'scholar@csjmu.ac.in',
        roles: ['applicant'],
      } as AuthContextValue['user'],
    });
    expect(getAnveshanNavItems(applicantAuth)).toEqual([]);
    expect(isDestinationAllowedForAuth('/modules/anveshan/research-centres', applicantAuth)).toBe(false);

    const assocAuth = buildAuth({ isAssociateDean: true, authorityRole: 'ASSOCIATE_DEAN' });
    expect(getAnveshanNavItems(assocAuth)).toEqual([]);
    expect(isDestinationAllowedForAuth('/modules/anveshan/supervisors', assocAuth)).toBe(false);

    render(
      <AuthContext.Provider value={superAdminAuth}>
        <MemoryRouter initialEntries={['/modules/anveshan/supervisors']}>
          <Routes>
            <Route
              path="/modules/anveshan/supervisors"
              element={
                <AuthorityScopedRoute
                  allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'DEAN', 'VICE_CHANCELLOR']}
                  excludeSuperAdmin
                  roleTitle="ANVESHAN Supervisor Directory"
                >
                  <div>Secret Directory Content</div>
                </AuthorityScopedRoute>
              }
            />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );

    expect(screen.getByText('Access Denied')).toBeInTheDocument();
    expect(screen.queryByText('Secret Directory Content')).not.toBeInTheDocument();
  });

  it('renders ANVESHAN pillar in UnifiedSidebar for authorized officials and hides it for Super Admin', () => {
    const { rerender } = render(
      <AuthContext.Provider value={buildAuth({ isDean: true, authorityRole: 'DEAN' })}>
        <MemoryRouter initialEntries={['/modules/anveshan/supervisors']}>
          <UnifiedSidebar />
        </MemoryRouter>
      </AuthContext.Provider>
    );

    expect(screen.getByText('अन्वेषण (ANVESHAN)')).toBeInTheDocument();
    expect(screen.getByText('Supervisor Directory')).toBeInTheDocument();
    expect(screen.getByText('Research Centre Directory')).toBeInTheDocument();

    rerender(
      <AuthContext.Provider
        value={buildAuth({
          isSuperAdmin: true,
          isAdmin: true,
          isAuthority: false,
          user: { id: 'sa', email: 'sa@csjmu.ac.in', roles: ['super_admin'] } as AuthContextValue['user'],
        })}
      >
        <MemoryRouter initialEntries={['/dashboard']}>
          <UnifiedSidebar />
        </MemoryRouter>
      </AuthContext.Provider>
    );

    expect(screen.queryByText('अन्वेषण (ANVESHAN)')).not.toBeInTheDocument();
    expect(screen.queryByText('Supervisor Directory')).not.toBeInTheDocument();
  });

  it('renders Supervisor and Research Centre directories, analytics, and profile modals under ANVESHAN', async () => {
    const centreWithSup = {
      id: 'rc-1',
      centre_code: 'RC-CS',
      name: 'Department of Computer Science',
      centre_type: 'UNIVERSITY_DEPARTMENT' as const,
      city_or_campus: 'Main Campus',
      is_active: true,
      supervisor_count: 1,
      active_supervisor_count: 1,
      candidate_count: 2,
      created_by_user_id: 'u1',
      created_at: '2026-09-01T10:00:00Z',
      updated_at: '2026-09-01T10:00:00Z',
    };
    const centreZero = {
      id: 'rc-2',
      centre_code: 'RC-AFF',
      name: 'DAV College Centre',
      centre_type: 'AFFILIATED_COLLEGE_CENTRE' as const,
      city_or_campus: 'City Campus',
      is_active: true,
      supervisor_count: 0,
      active_supervisor_count: 0,
      candidate_count: 0,
      created_by_user_id: 'u1',
      created_at: '2026-09-01T10:00:00Z',
      updated_at: '2026-09-01T10:00:00Z',
    };
    const supOne = {
      id: 'sup-1',
      full_name: 'Prof. Anita Roy',
      designation: 'Professor',
      employee_or_faculty_code: 'FAC-101',
      date_of_birth: '1975-04-10',
      date_of_superannuation: '2037-04-30',
      email: 'anita@csjmu.ac.in',
      phone: '+91 9876543210',
      subject_id: 'subj-1',
      subject_name: 'Computer Science',
      campus_or_college: 'Main Campus',
      research_centre_id: 'rc-1',
      research_centre_name: 'Department of Computer Science',
      research_centre_campus: 'Main Campus',
      candidate_count: 2,
      is_active: true,
      created_by_user_id: 'u1',
      created_at: '2026-09-01T10:00:00Z',
      updated_at: '2026-09-01T10:00:00Z',
    };

    vi.spyOn(anveshanService, 'listResearchCentres').mockResolvedValue({
      items: [centreWithSup, centreZero],
      total: 2,
      page: 1,
      page_size: 500,
      total_pages: 1,
    });
    vi.spyOn(anveshanService, 'listSupervisors').mockResolvedValue({
      items: [supOne],
      total: 1,
      page: 1,
      page_size: 500,
      total_pages: 1,
    });
    vi.spyOn(anveshanService, 'listRoutingSubjects').mockResolvedValue([
      {
        subject_id: 'subj-1',
        subject_name: 'Computer Science',
        subject_is_active: true,
        cluster_is_active: true,
        assistant_dean_is_active: true,
        is_routable: true,
      },
    ]);
    vi.spyOn(anveshanService, 'getSupervisor').mockResolvedValue(supOne);
    vi.spyOn(anveshanService, 'getResearchCentre').mockResolvedValue({
      ...centreWithSup,
      supervisors: [supOne],
    });

    render(
      <AuthContext.Provider value={buildAuth({ isManager: true, authorityRole: 'MANAGER' })}>
        <MemoryRouter initialEntries={['/modules/anveshan/supervisors']}>
          <Routes>
            <Route
              path="/modules/anveshan/supervisors"
              element={<AnveshanDirectoriesPage initialSection="supervisors" />}
            />
            <Route
              path="/modules/anveshan/research-centres"
              element={<AnveshanDirectoriesPage initialSection="centres" />}
            />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );

    await waitFor(() => {
      expect(screen.getByText('ANVESHAN | RESEARCH & KNOWLEDGE CREATION')).toBeInTheDocument();
      expect(screen.getByText('Research Centres & Ph.D. Supervisors')).toBeInTheDocument();
      expect(screen.getByText('Supervisor Distribution by Research Centre')).toBeInTheDocument();
      expect(screen.getByText('Prof. Anita Roy')).toBeInTheDocument();
      expect(screen.getByText('+ Add Supervisor')).toBeInTheDocument();
      expect(screen.getByText('+ Add Research Centre')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Prof. Anita Roy' }));
    await waitFor(() => {
      expect(screen.getByText('Supervisor Profile')).toBeInTheDocument();
      expect(screen.getAllByText('+91 9876543210').length).toBeGreaterThanOrEqual(2);
      expect(screen.getByText(/Apr 2037/)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Close' }));

    fireEvent.click(screen.getByRole('button', { name: 'Filter Directory' }));
    await waitFor(() => {
      expect(screen.getByText('Research Centre Directory (1)')).toBeInTheDocument();
      expect(screen.getByText('0 (Unassigned)')).toBeInTheDocument();
    });
  });

  it('hides Manager directory write actions from Assistant Dean', async () => {
    vi.spyOn(anveshanService, 'listResearchCentres').mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 500,
      total_pages: 0,
    });
    vi.spyOn(anveshanService, 'listSupervisors').mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 500,
      total_pages: 0,
    });
    vi.spyOn(anveshanService, 'listRoutingSubjects').mockResolvedValue([]);

    render(
      <AuthContext.Provider value={buildAuth({ isAssistantDean: true, authorityRole: 'ASSISTANT_DEAN' })}>
        <MemoryRouter initialEntries={['/modules/anveshan/research-centres']}>
          <AnveshanDirectoriesPage initialSection="centres" />
        </MemoryRouter>
      </AuthContext.Provider>
    );

    await waitFor(() => {
      expect(screen.getByText('No research centres registered')).toBeInTheDocument();
      expect(screen.getByText('No matching research centres')).toBeInTheDocument();
    });
    expect(screen.queryByText('+ Add Supervisor')).toBeNull();
    expect(screen.queryByText('+ Add Research Centre')).toBeNull();
  });

  it('keeps Ph.D. candidate registration forms compatible with shared Research Centre & Supervisor registries', async () => {
    vi.spyOn(phdTrackingService, 'listCandidates').mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 20,
      total_pages: 0,
    });
    vi.spyOn(phdTrackingService, 'listRoutingSubjects').mockResolvedValue([
      {
        subject_id: 'subj-1',
        subject_name: 'Computer Science',
        cluster_name: 'Engineering Cluster',
        assistant_dean_name: 'Dr. AD One',
        subject_is_active: true,
        cluster_is_active: true,
        assistant_dean_is_active: true,
        is_routable: true,
      },
    ]);
    vi.spyOn(phdTrackingService, 'listResearchCentres').mockResolvedValue({
      items: [
        {
          id: 'rc-1',
          name: 'School of Engineering & Technology',
          centre_type: 'UNIVERSITY_DEPARTMENT',
          is_active: true,
          created_by_user_id: 'u1',
          created_at: '2026-09-01T10:00:00Z',
          updated_at: '2026-09-01T10:00:00Z',
        },
      ],
      total: 1,
      page: 1,
      page_size: 100,
      total_pages: 1,
    });
    vi.spyOn(phdTrackingService, 'listSupervisors').mockResolvedValue({
      items: [
        {
          id: 'sup-1',
          full_name: 'Prof. Anita Roy',
          designation: 'Professor',
          is_active: true,
          created_by_user_id: 'u1',
          created_at: '2026-09-01T10:00:00Z',
          updated_at: '2026-09-01T10:00:00Z',
        },
      ],
      total: 1,
      page: 1,
      page_size: 100,
      total_pages: 1,
    });

    render(
      <AuthContext.Provider value={buildAuth({ isManager: true, authorityRole: 'MANAGER' })}>
        <MemoryRouter initialEntries={['/modules/sama-veda/phd/candidates?create=1']}>
          <Routes>
            <Route path="/modules/sama-veda/phd/candidates" element={<PhdCandidateRegisterPage />} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );

    await waitFor(() => {
      expect(screen.getByText('Register Internal Ph.D. Record')).toBeInTheDocument();
      expect(screen.getByRole('option', { name: 'School of Engineering & Technology' })).toBeInTheDocument();
      expect(screen.getByRole('option', { name: /Prof\. Anita Roy/ })).toBeInTheDocument();
    });
    expect(screen.getByRole('button', { name: 'ANVESHAN Directories' })).toBeInTheDocument();
  });
});
