import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { SupervisorRoute } from '../../../components/auth/SupervisorRoute';
import { AuthContext, AuthContextValue } from '../../../context/AuthContext';
import { SupervisorSelfServiceAccessPanel } from '../components/SupervisorSelfServiceAccessPanel';
import { SupervisorSelfServicePage } from '../pages/SupervisorSelfServicePage';
import { anveshanService } from '../services/anveshanService';
import type {
  SupervisorAccessStatus,
  SupervisorCredentialIssuance,
  SupervisorSelfAccessStatus,
  SupervisorSelfProfile,
} from '../types/anveshan';

function buildAuth(overrides: Partial<AuthContextValue> = {}): AuthContextValue {
  return {
    user: {
      id: 'sup-user-1',
      email: 'sup1@csjmu.ac.in',
      roles: ['supervisor'],
      first_name: 'Prof.',
      last_name: 'Sharma',
    } as AuthContextValue['user'],
    token: 'tok',
    isAuthenticated: true,
    isLoading: false,
    isAdmin: false,
    isSuperAdmin: false,
    isViceChancellor: false,
    isAuthority: false,
    isApplicant: false,
    isManager: false,
    isAssistantDean: false,
    isAssociateDean: false,
    isDean: false,
    isSupervisor: true,
    authorityRole: null,
    authorityId: null,
    authorityDesignation: null,
    persona: 'supervisor',
    displayName: 'Prof. Sharma',
    login: vi.fn(),
    completeTwoFactorAuth: vi.fn(),
    logout: vi.fn(),
    refreshUser: vi.fn(),
    ...overrides,
  };
}

const notProvisionedStatus: SupervisorAccessStatus = {
  supervisor_id: 'sup-1',
  full_name: 'Prof. Anveshan Sharma',
  faculty_category: 'SUPERVISOR',
  employee_or_faculty_code: 'EMP-1001',
  status: 'NOT_PROVISIONED',
  is_provisioned: false,
  is_active: false,
  must_change_password: false,
  token_version: null,
  linked_user_id: null,
  linked_login_id: null,
  linked_email: null,
  suspended_at: null,
  suspension_reason: null,
  recent_activity: [],
};

const pendingIssuance: SupervisorCredentialIssuance = {
  access_status: {
    ...notProvisionedStatus,
    status: 'PENDING_PASSWORD_CHANGE',
    is_provisioned: true,
    is_active: true,
    must_change_password: true,
    token_version: 1,
    linked_user_id: 'u-1001',
    linked_login_id: 'EMP-1001',
    linked_email: 'sup1@csjmu.ac.in',
    recent_activity: [
      {
        id: 'aud-1',
        action: 'SUPERVISOR_SELF_SERVICE_ENABLED',
        actor_user_id: 'mgr-1',
        details: {},
        created_at: '2026-12-05T10:00:00Z',
      },
    ],
  },
  login_identifier: 'EMP-1001',
  temporary_credential: 'SupTemp#987654',
  one_time_notice: 'Displayed only once. Share securely with the Supervisor.',
};

const selfProfile: SupervisorSelfProfile = {
  supervisor_id: 'sup-1',
  full_name: 'Prof. Anveshan Sharma',
  faculty_category: 'SUPERVISOR',
  employee_or_faculty_code: 'EMP-1001',
  designation: 'Professor',
  email: 'sup1@csjmu.ac.in',
  phone: '+919876543210',
  subject_id: 'sub-1',
  subject_name: 'Computer Science & Engineering',
  research_centre_id: 'rc-1',
  research_centre_name: 'School of Engineering & Technology',
  campus_or_college: 'CSJMU Main Campus',
  affiliation_name: 'CSJMU',
  academic_qualifications: 'Ph.D. (CSE)',
  research_expertise: 'Distributed Systems',
  research_interests: 'AI Security',
  effective_superannuation_date: '2037-05-31',
  is_superannuation_overridden: false,
  scopus_verification_status: 'VERIFIED',
  verified_scopus_id: '57194700845',
  active_scholars_count: 3,
  is_active: true,
  is_public_visible: true,
  upcoming_phases_notice: [
    'Phase 2: Editable contact & biography + Scopus sync request',
    'Phase 3: Publications, grants & patents management with Manager approval',
  ],
};

const selfAccessStatus: SupervisorSelfAccessStatus = {
  supervisor_id: 'sup-1',
  full_name: 'Prof. Anveshan Sharma',
  faculty_category: 'SUPERVISOR',
  employee_or_faculty_code: 'EMP-1001',
  login_id: 'EMP-1001',
  linked_email: 'sup1@csjmu.ac.in',
  status: 'ACTIVE',
  is_active: true,
  must_change_password: false,
  account_created_at: '2026-12-05T10:00:00Z',
};

describe('ANVESHAN Phase 1 — Supervisor Self-Service Auth & Portal', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(anveshanService, 'getSupervisorPhotoStatus').mockResolvedValue(null);
    vi.spyOn(anveshanService, 'getSupervisorCv').mockResolvedValue(null);
    vi.spyOn(anveshanService, 'listSupervisorVaultDocuments').mockResolvedValue([]);
  });

  it('allows Manager to enable self-service access, displays one-time credential, and supports reissue/suspend/revoke', async () => {
    vi.spyOn(anveshanService, 'getSupervisorSelfServiceStatus').mockResolvedValue(
      notProvisionedStatus,
    );
    const enableSpy = vi
      .spyOn(anveshanService, 'enableSupervisorSelfService')
      .mockResolvedValue(pendingIssuance);
    const reissueSpy = vi
      .spyOn(anveshanService, 'reissueSupervisorCredential')
      .mockResolvedValue({
        ...pendingIssuance,
        temporary_credential: 'SupReissue#112233',
      });
    const suspendSpy = vi
      .spyOn(anveshanService, 'suspendSupervisorSelfService')
      .mockResolvedValue({
        ...pendingIssuance.access_status,
        status: 'SUSPENDED',
        is_active: false,
        suspension_reason: 'Leave of absence',
      });

    render(<SupervisorSelfServiceAccessPanel supervisorId="sup-1" canManage={true} />);

    await waitFor(() => {
      expect(screen.getByText('Not Provisioned')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /enable self-service access/i }));

    await waitFor(() => {
      expect(enableSpy).toHaveBeenCalledWith('sup-1', {
        alternate_email: null,
        notes: null,
      });
      expect(screen.getByText('SupTemp#987654')).toBeInTheDocument();
      expect(screen.getByText('Pending First-Login Password Setup')).toBeInTheDocument();
    });

    const reasonInput = screen.getByLabelText(/reason for lifecycle action/i);
    fireEvent.change(reasonInput, { target: { value: 'Forgot password' } });
    fireEvent.click(screen.getByRole('button', { name: /reissue credential/i }));

    await waitFor(() => {
      expect(reissueSpy).toHaveBeenCalledWith('sup-1', 'Forgot password');
      expect(screen.getByText('SupReissue#112233')).toBeInTheDocument();
    });

    fireEvent.change(reasonInput, { target: { value: 'Leave of absence' } });
    fireEvent.click(screen.getByRole('button', { name: /suspend access/i }));

    await waitFor(() => {
      expect(suspendSpy).toHaveBeenCalledWith('sup-1', 'Leave of absence');
      expect(screen.getByText('Suspended')).toBeInTheDocument();
    });
  });

  it('renders SupervisorSelfServicePage with institutional overview, access status, and P2-P4 upcoming notice', async () => {
    vi.spyOn(anveshanService, 'getAuthenticatedSupervisorProfile').mockResolvedValue(
      selfProfile,
    );
    vi.spyOn(anveshanService, 'getAuthenticatedSupervisorAccessStatus').mockResolvedValue(
      selfAccessStatus,
    );

    render(<SupervisorSelfServicePage />);

    await waitFor(() => {
      expect(screen.getByText('Prof. Anveshan Sharma')).toBeInTheDocument();
      expect(screen.getAllByText('EMP-1001').length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText('School of Engineering & Technology')).toBeInTheDocument();
      expect(screen.getByText(/Upcoming Self-Service Capabilities/i)).toBeInTheDocument();
      expect(
        screen.getByText(/Phase 2: Editable contact & biography/i),
      ).toBeInTheDocument();
    });
  });

  it('blocks super_admin from SupervisorRoute even if supervisor role is present', () => {
    render(
      <AuthContext.Provider
        value={buildAuth({
          isSuperAdmin: true,
          isSupervisor: false,
          user: {
            id: 'sa-1',
            email: 'sa@csjmu.ac.in',
            roles: ['super_admin', 'supervisor'],
          } as AuthContextValue['user'],
        })}
      >
        <MemoryRouter initialEntries={['/modules/anveshan/supervisor']}>
          <Routes>
            <Route
              path="/modules/anveshan/supervisor"
              element={
                <SupervisorRoute>
                  <div>Supervisor Portal</div>
                </SupervisorRoute>
              }
            />
            <Route path="/login" element={<div>Login Page</div>} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>,
    );

    expect(screen.queryByText('Supervisor Portal')).not.toBeInTheDocument();
    expect(screen.getByText(/Access Restricted/i)).toBeInTheDocument();
  });

  it('shows clear session-expired or access-revoked guidance on 401/403', async () => {
    vi.spyOn(anveshanService, 'getAuthenticatedSupervisorProfile').mockRejectedValue({
      response: { status: 401 },
    });
    vi.spyOn(anveshanService, 'getAuthenticatedSupervisorAccessStatus').mockRejectedValue({
      response: { status: 401 },
    });

    render(<SupervisorSelfServicePage />);

    await waitFor(() => {
      expect(
        screen.getByText(/session has expired or your Supervisor self-service access/i),
      ).toBeInTheDocument();
      expect(screen.getByRole('link', { name: /return to sign in/i })).toHaveAttribute(
        'href',
        '/authority/login',
      );
    });
  });
});
