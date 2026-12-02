import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import * as AuthContextModule from '../../../../context/AuthContext';
import { applicantDirectoryService } from '../services/applicantDirectoryService';
import { atharvaAdminService } from '../../../../admin/services/atharvaAdminService';
import { ApplicantDirectoryPage } from '../pages/ApplicantDirectoryPage';
import { ApplicantDirectoryDetailPage } from '../pages/ApplicantDirectoryDetailPage';
import { AdminApplicantsPage } from '../../../../admin/pages/atharva/AdminApplicantsPage';
import { AdminApplicantDetailPage } from '../../../../admin/pages/atharva/AdminApplicantDetailPage';
import { AuthorityScopedRoute } from '../../../../components/auth/AuthorityScopedRoute';
import { AdminRoute } from '../../../../components/auth/AdminRoute';
import {
  ApplicantDirectoryDetailResponse,
  ApplicantDirectoryItem,
} from '../types/applicantDirectory';

vi.mock('../services/applicantDirectoryService', () => ({
  applicantDirectoryService: {
    listApplicants: vi.fn(),
    getApplicantDetail: vi.fn(),
  },
}));

vi.mock('../../../../admin/services/atharvaAdminService', () => ({
  atharvaAdminService: {
    getApplicants: vi.fn(),
    getApplicantDetail: vi.fn(),
    suspendApplicant: vi.fn(),
    reactivateApplicant: vi.fn(),
    deleteApplicant: vi.fn(),
    restoreApplicant: vi.fn(),
  },
}));

const mockAuth = (overrides: Partial<AuthContextModule.AuthContextValue> = {}) => {
  const defaultAuth: AuthContextModule.AuthContextValue = {
    user: null,
    token: 'mock-token',
    isAuthenticated: true,
    isLoading: false,
    isAdmin: false,
    isSuperAdmin: false,
    isAuthority: false,
    isApplicant: false,
    isManager: false,
    isAssistantDean: false,
    isAssociateDean: false,
    isDean: false,
    authorityRole: null,
    authorityId: null,
    authorityDesignation: null,
    persona: 'guest',
    displayName: 'Test User',
    login: vi.fn(),
    completeTwoFactorAuth: vi.fn(),
    logout: vi.fn(),
    refreshUser: vi.fn(),
    ...overrides,
  };
  vi.spyOn(AuthContextModule, 'useAuth').mockReturnValue(defaultAuth);
  return defaultAuth;
};

const activeApplicant: ApplicantDirectoryItem = {
  user_id: 'app-1',
  full_name: 'Rohan Sharma',
  first_name: 'Rohan',
  last_name: 'Sharma',
  registration_id: 'PHD-2026-101',
  university_roll_number: '240150101',
  email: 'rohan@csjmu.ac.in',
  mobile_number: '9876543210',
  department: 'Department of Computer Science',
  subject_id: 'sub-1',
  subject_name: 'Computer Science',
  registration_date: '2026-09-10T10:00:00Z',
  account_status: 'ACTIVE',
  is_active: true,
  is_verified: true,
  is_deleted: false,
  total_grievances: 2,
  open_grievances: 1,
  resolved_grievances: 1,
  closed_grievances: 0,
  student_record_id: 'smr-1',
  student_record_number: 'SERF-PHD-2026-101',
};

const suspendedApplicant: ApplicantDirectoryItem = {
  ...activeApplicant,
  user_id: 'app-2',
  full_name: 'Meera Verma',
  first_name: 'Meera',
  last_name: 'Verma',
  registration_id: 'PHD-2026-102',
  email: 'meera@csjmu.ac.in',
  mobile_number: '9123456780',
  account_status: 'SUSPENDED',
  is_active: false,
  total_grievances: 1,
  suspended_at: '2026-11-01T12:00:00Z',
  suspension_reason: 'Duplicate profile check',
};

const deletedApplicant: ApplicantDirectoryItem = {
  ...activeApplicant,
  user_id: 'app-3',
  full_name: 'Archived Scholar',
  first_name: 'Archived',
  last_name: 'Scholar',
  registration_id: 'PHD-2026-103',
  email: 'archived@csjmu.ac.in',
  mobile_number: '9998887776',
  account_status: 'DELETED',
  is_active: false,
  is_deleted: true,
  total_grievances: 1,
  deleted_at: '2026-11-15T10:00:00Z',
  deletion_reason: 'Admin archival',
};

const detailApplicant: ApplicantDirectoryDetailResponse = {
  ...activeApplicant,
  updated_at: '2026-10-05T10:00:00Z',
  grievances: [
    {
      id: 'grv-1',
      grievance_id: 'CSJMU-2026-00012',
      title: 'Fellowship Disbursement Delay',
      status: 'IN_PROGRESS',
      priority: 'HIGH',
      category_name: 'Fellowships & Grants',
      subject_name: 'Computer Science',
      created_at: '2026-10-01T09:00:00Z',
    },
  ],
  efiles: [],
  audit_history: [
    {
      id: 'aud-1',
      action: 'applicant.suspended',
      actor_email: 'superadmin@csjmu.ac.in',
      reason: 'Policy review',
      created_at: '2026-11-01T12:00:00Z',
    },
  ],
};

describe('Applicant Directory & Account Management Suite', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  // -------------------------------------------------------------------------
  // 1. Authority Read-Only Applicant Directory
  // -------------------------------------------------------------------------
  it('Authority: displays searchable directory with read-only access (no suspend/delete controls)', async () => {
    mockAuth({
      isAuthority: true,
      isDean: true,
      authorityRole: 'DEAN',
      authorityDesignation: 'Dean R&D',
      persona: 'dean',
      user: { id: 'dean-1', email: 'dean@csjmu.ac.in', first_name: 'Dr.', last_name: 'Dean', roles: ['authority'] },
    });

    vi.mocked(applicantDirectoryService.listApplicants).mockResolvedValue({
      items: [activeApplicant, suspendedApplicant],
      total: 2,
      page: 1,
      page_size: 15,
      total_pages: 1,
      summary: {
        registered_applicants: 1,
        active_applicants: 1,
        suspended_applicants: 1,
        deleted_applicants: 0,
        total_applicants: 2,
      },
    });

    render(
      <MemoryRouter>
        <ApplicantDirectoryPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Rohan Sharma')).toBeInTheDocument();
    });

    expect(screen.getByText('Meera Verma')).toBeInTheDocument();
    expect(screen.getByText('PHD-2026-101')).toBeInTheDocument();
    expect(screen.getByText('9876543210')).toBeInTheDocument();
    expect(screen.getByText('Active')).toBeInTheDocument();
    expect(screen.getByText('Suspended')).toBeInTheDocument();
    expect(screen.getByText('Authority Read-Only')).toBeInTheDocument();

    // Authorities must NOT see Suspend, Reactivate, or Delete controls
    expect(screen.queryByRole('button', { name: /^Suspend$/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /^Delete$/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /^Reactivate$/i })).not.toBeInTheDocument();

    // Search & status filter trigger API queries
    const searchInput = screen.getByLabelText('Search applicants');
    fireEvent.change(searchInput, { target: { value: '9876543210' } });
    fireEvent.submit(searchInput.closest('form')!);

    await waitFor(() => {
      expect(applicantDirectoryService.listApplicants).toHaveBeenCalledWith(
        expect.objectContaining({ search: '9876543210', status: 'ALL' })
      );
    });

    fireEvent.change(screen.getByLabelText('Filter by account status'), {
      target: { value: 'SUSPENDED' },
    });

    await waitFor(() => {
      expect(applicantDirectoryService.listApplicants).toHaveBeenCalledWith(
        expect.objectContaining({ status: 'SUSPENDED' })
      );
    });
  });

  it('Authority: profile detail view shows registration particulars and grievance history', async () => {
    mockAuth({
      isAuthority: true,
      isManager: true,
      authorityRole: 'MANAGER',
      persona: 'manager',
      user: { id: 'mgr-1', email: 'mgr@csjmu.ac.in', first_name: 'Mgr', last_name: 'User', roles: ['authority'] },
    });

    vi.mocked(applicantDirectoryService.getApplicantDetail).mockResolvedValue(detailApplicant);

    render(
      <MemoryRouter initialEntries={['/atharva-veda/applicants/app-1']}>
        <Routes>
          <Route path="/atharva-veda/applicants/:userId" element={<ApplicantDirectoryDetailPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Rohan Sharma' })).toBeInTheDocument();
    });
    expect(screen.getByText('Fellowship Disbursement Delay')).toBeInTheDocument();
    expect(screen.getByText('CSJMU-2026-00012')).toBeInTheDocument();
    expect(screen.getByText('Read-Only View')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Suspend Account/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Delete Account/i })).not.toBeInTheDocument();
  });

  // -------------------------------------------------------------------------
  // 2. RBAC Route Guards
  // -------------------------------------------------------------------------
  it('RBAC: blocks applicants from authority directory and blocks authorities from admin applicant management', () => {
    // Applicant blocked from AuthorityScopedRoute
    mockAuth({
      isApplicant: true,
      persona: 'applicant',
      user: { id: 'app-1', email: 'rohan@csjmu.ac.in', roles: ['applicant'] },
    });

    const { unmount } = render(
      <MemoryRouter initialEntries={['/atharva-veda/applicants']}>
        <Routes>
          <Route
            path="/atharva-veda/applicants"
            element={
              <AuthorityScopedRoute allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'ASSOCIATE_DEAN', 'DEAN']}>
                <div>Directory Content</div>
              </AuthorityScopedRoute>
            }
          />
          <Route path="/dashboard" element={<div>Applicant Dashboard</div>} />
        </Routes>
      </MemoryRouter>
    );
    expect(screen.queryByText('Directory Content')).not.toBeInTheDocument();
    unmount();

    // Non-admin authority blocked from AdminRoute
    mockAuth({
      isAuthority: true,
      isDean: true,
      authorityRole: 'DEAN',
      persona: 'dean',
      user: { id: 'dean-1', email: 'dean@csjmu.ac.in', roles: ['authority'] },
    });

    render(
      <MemoryRouter initialEntries={['/admin/atharva/applicants']}>
        <Routes>
          <Route
            path="/admin/atharva/applicants"
            element={
              <AdminRoute>
                <div>Admin Applicant Page</div>
              </AdminRoute>
            }
          />
          <Route path="/dashboard" element={<div>Authority Dashboard</div>} />
        </Routes>
      </MemoryRouter>
    );
    expect(screen.queryByText('Admin Applicant Page')).not.toBeInTheDocument();
  });

  // -------------------------------------------------------------------------
  // 3. Admin Account Management (Suspend, Reactivate, Delete, Restore)
  // -------------------------------------------------------------------------
  it('Admin: displays Active, Suspended, and Deleted status badges and supports suspend/reactivate/delete workflows', async () => {
    mockAuth({
      isAdmin: true,
      isSuperAdmin: true,
      persona: 'admin',
      user: { id: 'admin-1', email: 'superadmin@csjmu.ac.in', roles: ['super_admin'] },
    });

    vi.mocked(atharvaAdminService.getApplicants).mockResolvedValue({
      items: [activeApplicant, suspendedApplicant, deletedApplicant],
      total: 3,
      page: 1,
      page_size: 15,
      total_pages: 1,
      summary: {
        registered_applicants: 1,
        active_applicants: 1,
        suspended_applicants: 1,
        deleted_applicants: 1,
        total_applicants: 3,
      },
    });
    vi.mocked(atharvaAdminService.suspendApplicant).mockResolvedValue({
      ...detailApplicant,
      account_status: 'SUSPENDED',
      is_active: false,
    });
    vi.mocked(atharvaAdminService.reactivateApplicant).mockResolvedValue({
      ...detailApplicant,
      account_status: 'ACTIVE',
      is_active: true,
    });
    vi.mocked(atharvaAdminService.deleteApplicant).mockResolvedValue({
      ...detailApplicant,
      account_status: 'DELETED',
      is_active: false,
      is_deleted: true,
    });

    render(
      <MemoryRouter>
        <AdminApplicantsPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Rohan Sharma')).toBeInTheDocument();
    });
    expect(screen.getByText('Meera Verma')).toBeInTheDocument();
    expect(screen.getByText('Archived Scholar')).toBeInTheDocument();

    // 1. Suspend Rohan Sharma
    const suspendBtns = screen.getAllByRole('button', { name: /^Suspend$/i });
    fireEvent.click(suspendBtns[0]);
    expect(screen.getByText('Suspend Applicant Account')).toBeInTheDocument();

    const reasonInput = screen.getByLabelText(/Reason for Suspension/i);
    fireEvent.change(reasonInput, { target: { value: 'Misconduct investigation' } });
    fireEvent.click(screen.getByRole('button', { name: /Confirm Suspension/i }));

    await waitFor(() => {
      expect(atharvaAdminService.suspendApplicant).toHaveBeenCalledWith(
        'app-1',
        'Misconduct investigation'
      );
    });

    // 2. Reactivate Meera Verma
    fireEvent.click(screen.getByRole('button', { name: /^Reactivate$/i }));
    expect(screen.getByText('Reactivate Applicant Account')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Confirm Reactivation/i }));

    await waitFor(() => {
      expect(atharvaAdminService.reactivateApplicant).toHaveBeenCalledWith('app-2', undefined);
    });

    // 3. Delete with confirmation dialog (requires reason + typing DELETE)
    const deleteBtns = screen.getAllByRole('button', { name: /^Delete$/i });
    fireEvent.click(deleteBtns[0]);
    expect(screen.getByText('Delete (Archive) Applicant Account')).toBeInTheDocument();

    const confirmBtn = screen.getByRole('button', { name: /Delete Applicant Account/i });
    expect(confirmBtn).toBeDisabled();

    fireEvent.change(screen.getByLabelText(/Reason for Deletion/i), {
      target: { value: 'Verified duplicate account' },
    });
    const typeInput = screen.getByPlaceholderText('Type "DELETE"');
    fireEvent.change(typeInput, { target: { value: 'DELETE' } });
    expect(confirmBtn).not.toBeDisabled();

    fireEvent.click(confirmBtn);
    await waitFor(() => {
      expect(atharvaAdminService.deleteApplicant).toHaveBeenCalledWith(
        'app-1',
        'Verified duplicate account'
      );
    });
  });

  it('Admin: detail page renders grievance history and account audit trail', async () => {
    mockAuth({
      isAdmin: true,
      isSuperAdmin: true,
      persona: 'admin',
      user: { id: 'admin-1', email: 'superadmin@csjmu.ac.in', roles: ['super_admin'] },
    });

    vi.mocked(atharvaAdminService.getApplicantDetail).mockResolvedValue(detailApplicant);

    render(
      <MemoryRouter initialEntries={['/admin/atharva/applicants/app-1']}>
        <Routes>
          <Route path="/admin/atharva/applicants/:userId" element={<AdminApplicantDetailPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Rohan Sharma' })).toBeInTheDocument();
    });
    expect(screen.getByText('Fellowship Disbursement Delay')).toBeInTheDocument();
    expect(screen.getByText('applicant.suspended')).toBeInTheDocument();
    expect(screen.getByText('Policy review')).toBeInTheDocument();
  });

  it('RBAC Matrix: Applicant Directory & Profile routes with real roleTitle allow MANAGER, ASSISTANT_DEAN, ASSOCIATE_DEAN, DEAN, and VICE_CHANCELLOR (read-only), and deny unauthorized users', async () => {
    const allowedRoles = ['MANAGER', 'ASSISTANT_DEAN', 'ASSOCIATE_DEAN', 'DEAN', 'VICE_CHANCELLOR'];

    vi.mocked(applicantDirectoryService.listApplicants).mockResolvedValue({
      items: [activeApplicant],
      total: 1,
      page: 1,
      page_size: 15,
      total_pages: 1,
      summary: {
        registered_applicants: 1,
        active_applicants: 1,
        suspended_applicants: 0,
        deleted_applicants: 0,
        total_applicants: 1,
      },
    });
    vi.mocked(applicantDirectoryService.getApplicantDetail).mockResolvedValue(detailApplicant);

    const roleCases: Array<Partial<AuthContextModule.AuthContextValue>> = [
      {
        isAuthority: true,
        isManager: true,
        authorityRole: 'MANAGER',
        authorityDesignation: 'Triage Manager',
        persona: 'manager',
        user: { id: 'mgr-1', email: 'mgr@csjmu.ac.in', roles: ['authority'], authority_role: 'MANAGER' },
      },
      {
        isAuthority: true,
        isAssistantDean: true,
        authorityRole: 'ASSISTANT_DEAN',
        authorityDesignation: 'Assistant Dean (Subject Specialist)',
        persona: 'assistant_dean',
        user: { id: 'asst-1', email: 'asst@csjmu.ac.in', roles: ['authority'], authority_role: 'ASSISTANT_DEAN' },
      },
      {
        isAuthority: true,
        isAssociateDean: true,
        authorityRole: 'ASSOCIATE_DEAN',
        authorityDesignation: 'Associate Dean (Domain Cluster)',
        persona: 'associate_dean',
        user: { id: 'assoc-1', email: 'assoc@csjmu.ac.in', roles: ['authority'], authority_role: 'ASSOCIATE_DEAN' },
      },
      {
        isAuthority: true,
        isDean: true,
        authorityRole: 'DEAN',
        authorityDesignation: 'Dean',
        persona: 'dean',
        user: { id: 'dean-1', email: 'dean@csjmu.ac.in', roles: ['authority'], authority_role: 'DEAN' },
      },
      {
        isAuthority: false,
        isViceChancellor: true,
        authorityRole: null,
        authorityDesignation: null,
        persona: 'vice_chancellor',
        user: { id: 'vc-1', email: 'vc@csjmu.ac.in', roles: ['vice_chancellor'] },
      },
    ];

    for (const roleCase of roleCases) {
      mockAuth(roleCase);
      const { unmount } = render(
        <MemoryRouter initialEntries={['/atharva-veda/applicants']}>
          <Routes>
            <Route
              path="/atharva-veda/applicants"
              element={
                <AuthorityScopedRoute allowedRoles={allowedRoles} roleTitle="Applicant Directory">
                  <ApplicantDirectoryPage />
                </AuthorityScopedRoute>
              }
            />
          </Routes>
        </MemoryRouter>
      );

      await waitFor(() => {
        expect(screen.getByText('Rohan Sharma')).toBeInTheDocument();
      });
      expect(screen.queryByRole('button', { name: /^Suspend$/i })).not.toBeInTheDocument();
      expect(screen.queryByRole('button', { name: /^Delete$/i })).not.toBeInTheDocument();
      unmount();

      // Also verify Applicant Profile route with real roleTitle="Applicant Profile"
      mockAuth(roleCase);
      const { unmount: unmountDetail } = render(
        <MemoryRouter initialEntries={['/atharva-veda/applicants/app-1']}>
          <Routes>
            <Route
              path="/atharva-veda/applicants/:userId"
              element={
                <AuthorityScopedRoute allowedRoles={allowedRoles} roleTitle="Applicant Profile">
                  <ApplicantDirectoryDetailPage />
                </AuthorityScopedRoute>
              }
            />
          </Routes>
        </MemoryRouter>
      );

      await waitFor(() => {
        expect(screen.getByRole('heading', { name: 'Rohan Sharma' })).toBeInTheDocument();
      });
      expect(screen.getByText('Read-Only View')).toBeInTheDocument();
      expect(screen.queryByRole('button', { name: /Suspend Account/i })).not.toBeInTheDocument();
      unmountDetail();
    }

    // Unauthorized user (GUEST_MEMBER / non-permitted) is denied
    mockAuth({
      isAuthority: true,
      authorityRole: 'GUEST_MEMBER',
      authorityDesignation: 'Committee Guest Member',
      user: { id: 'guest-1', email: 'guest@csjmu.ac.in', roles: ['authority'] },
    });
    render(
      <MemoryRouter initialEntries={['/atharva-veda/applicants']}>
        <Routes>
          <Route
            path="/atharva-veda/applicants"
            element={
              <AuthorityScopedRoute allowedRoles={allowedRoles} roleTitle="Applicant Directory">
                <ApplicantDirectoryPage />
              </AuthorityScopedRoute>
            }
          />
        </Routes>
      </MemoryRouter>
    );
    expect(screen.getByText(/Institutional Jurisdiction Restricted/i)).toBeInTheDocument();
    expect(screen.queryByText('Rohan Sharma')).not.toBeInTheDocument();
  });
});
