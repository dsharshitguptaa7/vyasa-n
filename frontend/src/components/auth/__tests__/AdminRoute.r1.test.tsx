import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import { AdminRoute } from '../AdminRoute';
import * as AuthContextModule from '../../../context/AuthContext';

function mockAuth(overrides: Partial<AuthContextModule.AuthContextValue>) {
  vi.spyOn(AuthContextModule, 'useAuth').mockReturnValue({
    user: null,
    token: 'mock-jwt',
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
  });
}

describe('R1 — AdminRoute Explicit allowedRoles & Permission Authorization', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('1. Allows super_admin access to /admin/vc', () => {
    mockAuth({
      isSuperAdmin: true,
      isAdmin: true,
      persona: 'admin',
      user: { id: 'sa-1', email: 'sa@csjmu.ac.in', roles: ['super_admin'], permissions: [] },
    });

    render(
      <MemoryRouter initialEntries={['/admin/vc']}>
        <Routes>
          <Route
            path="/admin/vc"
            element={
              <AdminRoute allowedRoles={['super_admin']}>
                <div>VC Management Console</div>
              </AdminRoute>
            }
          />
        </Routes>
      </MemoryRouter>
    );

    expect(screen.getByText('VC Management Console')).toBeInTheDocument();
  });

  it('2. Denies administrator access on /admin/vc when allowedRoles excludes administrator', () => {
    mockAuth({
      isSuperAdmin: false,
      isAdmin: false,
      persona: 'guest',
      user: { id: 'adm-1', email: 'admin@csjmu.ac.in', roles: ['administrator'], permissions: [] },
    });

    render(
      <MemoryRouter initialEntries={['/admin/vc']}>
        <Routes>
          <Route
            path="/admin/vc"
            element={
              <AdminRoute allowedRoles={['super_admin']}>
                <div>VC Management Console</div>
              </AdminRoute>
            }
          />
        </Routes>
      </MemoryRouter>
    );

    expect(screen.queryByText('VC Management Console')).not.toBeInTheDocument();
    expect(screen.getByText(/Administrative Control Plane Restricted/i)).toBeInTheDocument();
  });

  it('3. Allows super_admin access to restricted Knowledge Centre routes', () => {
    mockAuth({
      isSuperAdmin: true,
      isAdmin: true,
      persona: 'admin',
      user: { id: 'sa-1', email: 'sa@csjmu.ac.in', roles: ['super_admin'], permissions: [] },
    });

    render(
      <MemoryRouter initialEntries={['/admin/knowledge-centre']}>
        <Routes>
          <Route
            path="/admin/knowledge-centre"
            element={
              <AdminRoute allowedRoles={['super_admin']}>
                <div>Knowledge Centre Console</div>
              </AdminRoute>
            }
          />
        </Routes>
      </MemoryRouter>
    );

    expect(screen.getByText('Knowledge Centre Console')).toBeInTheDocument();
  });

  it('4. Denies administrator access on super_admin-only Knowledge Centre routes', () => {
    mockAuth({
      isSuperAdmin: false,
      isAdmin: false,
      user: { id: 'adm-1', email: 'admin@csjmu.ac.in', roles: ['administrator'], permissions: [] },
    });

    render(
      <MemoryRouter initialEntries={['/admin/knowledge-centre/approvals']}>
        <Routes>
          <Route
            path="/admin/knowledge-centre/approvals"
            element={
              <AdminRoute allowedRoles={['super_admin']}>
                <div>Knowledge Approval Queue</div>
              </AdminRoute>
            }
          />
        </Routes>
      </MemoryRouter>
    );

    expect(screen.queryByText('Knowledge Approval Queue')).not.toBeInTheDocument();
    expect(screen.getByText(/Administrative Control Plane Restricted/i)).toBeInTheDocument();
  });

  it('5. Preserves permission-only authority access to /admin/anudaan/config with anudaan:config:manage', () => {
    mockAuth({
      isAuthority: true,
      user: {
        id: 'cfg-1',
        email: 'cfg@csjmu.ac.in',
        roles: ['authority'],
        permissions: ['anudaan:config:manage'],
      },
    });

    render(
      <MemoryRouter initialEntries={['/admin/anudaan/config']}>
        <Routes>
          <Route
            path="/admin/anudaan/config"
            element={
              <AdminRoute
                allowedRoles={['super_admin', 'administrator', 'anudaan_admin']}
                requiredPermission="anudaan:config:manage"
              >
                <div>Anudaan Config Panel</div>
              </AdminRoute>
            }
          />
        </Routes>
      </MemoryRouter>
    );

    expect(screen.getByText('Anudaan Config Panel')).toBeInTheDocument();
  });

  it('6. Denies unauthorized user on restricted AdminRoute', () => {
    mockAuth({
      isApplicant: true,
      user: { id: 'app-1', email: 'student@csjmu.ac.in', roles: ['applicant'], permissions: [] },
    });

    render(
      <MemoryRouter initialEntries={['/admin/anudaan/config']}>
        <Routes>
          <Route
            path="/admin/anudaan/config"
            element={
              <AdminRoute
                allowedRoles={['super_admin', 'administrator', 'anudaan_admin']}
                requiredPermission="anudaan:config:manage"
              >
                <div>Anudaan Config Panel</div>
              </AdminRoute>
            }
          />
        </Routes>
      </MemoryRouter>
    );

    expect(screen.queryByText('Anudaan Config Panel')).not.toBeInTheDocument();
    expect(screen.getByText(/Access Denied/i)).toBeInTheDocument();
  });

  it('7. Preserves administrator access on default AdminRoute and Anudaan finance access for finance officer', () => {
    mockAuth({
      user: { id: 'adm-1', email: 'admin@csjmu.ac.in', roles: ['administrator'], permissions: [] },
    });

    const { rerender } = render(
      <MemoryRouter initialEntries={['/admin']}>
        <Routes>
          <Route
            path="/admin"
            element={
              <AdminRoute>
                <div>Default Admin Console</div>
              </AdminRoute>
            }
          />
        </Routes>
      </MemoryRouter>
    );
    expect(screen.getByText('Default Admin Console')).toBeInTheDocument();

    mockAuth({
      user: {
        id: 'fin-1',
        email: 'fin@csjmu.ac.in',
        roles: ['anudaan_finance_officer'],
        permissions: ['anudaan:finance:manage'],
      },
    });
    rerender(
      <MemoryRouter initialEntries={['/admin/anudaan']}>
        <Routes>
          <Route
            path="/admin/anudaan"
            element={
              <AdminRoute
                allowedRoles={['super_admin', 'administrator', 'anudaan_admin', 'anudaan_finance_officer']}
                requiredPermission="anudaan:finance:manage"
              >
                <div>Anudaan Finance Register</div>
              </AdminRoute>
            }
          />
        </Routes>
      </MemoryRouter>
    );
    expect(screen.getByText('Anudaan Finance Register')).toBeInTheDocument();
  });
});
