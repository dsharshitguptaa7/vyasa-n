import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { VcAccountManagementPage } from '../pages/vc/VcAccountManagementPage';
import { AdminRoute } from '../../components/auth/AdminRoute';
import { AuthorityLoginPage } from '../../features/auth/AuthorityLoginPage';
import { vcAdminService } from '../services/vcAdminService';

const mockUseAuth = vi.fn();

vi.mock('../../context/AuthContext', () => ({
  useAuth: () => mockUseAuth(),
}));

vi.mock('../services/vcAdminService', () => ({
  vcAdminService: {
    listAccounts: vi.fn(),
    createAccount: vi.fn(),
    disableAccount: vi.fn(),
    reactivateAccount: vi.fn(),
    resetCredentials: vi.fn(),
  },
}));

vi.mock('../../services/wisdomService', () => ({
  getNextWisdomShloka: vi.fn().mockResolvedValue(null),
}));

vi.mock('../../services/twoFactorService', () => ({
  twoFactorService: {
    getStoredChallenge: vi.fn().mockReturnValue(null),
    setStoredChallenge: vi.fn(),
    clearStoredChallenge: vi.fn(),
  },
}));

describe('Phase 2A — VC Identity & Super Admin VC Account Governance UI', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUseAuth.mockReturnValue({
      isAuthenticated: true,
      isLoading: false,
      isSuperAdmin: true,
      isAdmin: true,
      isViceChancellor: false,
      user: {
        id: 'sa-1',
        email: 'sadmin@csjmu.ac.in',
        first_name: 'Super',
        last_name: 'Admin',
        roles: ['super_admin'],
      },
      logout: vi.fn(),
      login: vi.fn(),
      completeTwoFactorAuth: vi.fn(),
    });
  });

  it('renders VC Account Directory and creates a VC account via modal', { timeout: 15000 }, async () => {
    vi.mocked(vcAdminService.listAccounts).mockResolvedValue({
      accounts: [
        {
          id: 'vc-1',
          login_id: 'VC-CSJMU-01',
          email: 'vc@csjmu.ac.in',
          first_name: 'Vinay',
          last_name: 'Pathak',
          full_name: 'Vinay Pathak',
          phone: null,
          roles: ['vice_chancellor'],
          is_active: true,
          is_verified: true,
          must_change_password: false,
          token_version: 1,
          created_at: '2026-12-02T10:00:00Z',
          updated_at: '2026-12-02T10:00:00Z',
        },
      ],
      summary: { total: 1, active: 1, disabled: 0 },
    });

    vi.mocked(vcAdminService.createAccount).mockResolvedValue({
      account: {
        id: 'vc-2',
        login_id: 'VC-CSJMU-02',
        email: 'vc2@csjmu.ac.in',
        first_name: 'Acting',
        last_name: 'VC',
        full_name: 'Acting VC',
        roles: ['vice_chancellor'],
        is_active: true,
        is_verified: true,
        must_change_password: false,
        token_version: 1,
        created_at: '2026-12-02T10:05:00Z',
        updated_at: '2026-12-02T10:05:00Z',
      },
      generated_temporary_password: 'TempSecret#9988',
      sessions_invalidated: false,
    });

    render(
      <MemoryRouter initialEntries={['/admin/vc']}>
        <VcAccountManagementPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('VC-CSJMU-01')).toBeInTheDocument();
      expect(screen.getByText('vc@csjmu.ac.in')).toBeInTheDocument();
    });

    fireEvent.click(screen.getAllByRole('button', { name: /Create VC Account/i })[0]);
    fireEvent.change(screen.getByLabelText(/Full Name/i), { target: { value: 'Acting VC' } });
    fireEvent.change(screen.getByLabelText(/Official Email/i), { target: { value: 'vc2@csjmu.ac.in' } });
    fireEvent.change(screen.getByLabelText(/Unique Login ID/i), { target: { value: 'VC-CSJMU-02' } });

    const submitButtons = screen.getAllByRole('button', { name: /Create VC Account/i });
    fireEvent.click(submitButtons[submitButtons.length - 1]);

    await waitFor(() => {
      expect(vcAdminService.createAccount).toHaveBeenCalledWith(
        expect.objectContaining({
          full_name: 'Acting VC',
          email: 'vc2@csjmu.ac.in',
          login_id: 'VC-CSJMU-02',
        })
      );
      expect(screen.getByText('TempSecret#9988')).toBeInTheDocument();
    });
  });

  it('blocks Vice Chancellor from Super Admin VC Governance route', () => {
    mockUseAuth.mockReturnValue({
      isAuthenticated: true,
      isLoading: false,
      isSuperAdmin: false,
      isAdmin: false,
      isViceChancellor: true,
      user: {
        id: 'vc-1',
        email: 'vc@csjmu.ac.in',
        login_id: 'VC-CSJMU-01',
        roles: ['vice_chancellor'],
      },
      logout: vi.fn(),
    });

    render(
      <MemoryRouter initialEntries={['/admin/vc']}>
        <Routes>
          <Route
            path="/admin/vc"
            element={
              <AdminRoute allowedRoles={['super_admin']}>
                <div>Super Admin Secret</div>
              </AdminRoute>
            }
          />
        </Routes>
      </MemoryRouter>
    );

    expect(screen.queryByText('Super Admin Secret')).not.toBeInTheDocument();
    expect(screen.getByText(/Administrative Control Plane Restricted/i)).toBeInTheDocument();
  });

  it('allows VC Login ID sign-in on AuthorityLoginPage without TOTP challenge', async () => {
    const loginMock = vi.fn().mockResolvedValue({
      access_token: 'vc-jwt-token',
      token_type: 'bearer',
      requires_two_factor: false,
      requires_password_change: false,
    });
    const completeTwoFactorMock = vi.fn().mockResolvedValue(undefined);

    mockUseAuth.mockReturnValue({
      isAuthenticated: false,
      isLoading: false,
      isSuperAdmin: false,
      isAdmin: false,
      isViceChancellor: false,
      user: null,
      login: loginMock,
      completeTwoFactorAuth: completeTwoFactorMock,
      logout: vi.fn(),
    });

    render(
      <MemoryRouter initialEntries={['/authority/login']}>
        <Routes>
          <Route path="/authority/login" element={<AuthorityLoginPage />} />
          <Route path="/dashboard" element={<div>VC Dashboard Landed</div>} />
        </Routes>
      </MemoryRouter>
    );

    fireEvent.click(screen.getByRole('tab', { name: /VC Login ID/i }));
    fireEvent.change(screen.getByLabelText(/VC Login ID/i), {
      target: { value: 'VC-CSJMU-01' },
    });
    fireEvent.change(screen.getByLabelText(/Security Credential/i), {
      target: { value: 'VcStrongPass123!' },
    });

    fireEvent.click(screen.getByRole('button', { name: /Sign In as Authority/i }));

    await waitFor(() => {
      expect(loginMock).toHaveBeenCalledWith('VC-CSJMU-01', 'VcStrongPass123!');
      expect(completeTwoFactorMock).toHaveBeenCalled();
      expect(screen.getByText('VC Dashboard Landed')).toBeInTheDocument();
    });
  });
});
