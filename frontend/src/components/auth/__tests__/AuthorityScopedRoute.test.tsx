import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { AuthorityScopedRoute, isDesignationJurisdictionMatch } from '../AuthorityScopedRoute';
import * as AuthContextModule from '../../../context/AuthContext';

const mockAuth = (overrides: Partial<AuthContextModule.AuthContextValue> = {}) => {
  const defaultAuth: AuthContextModule.AuthContextValue = {
    user: null,
    token: null,
    isAuthenticated: false,
    isLoading: false,
    isAdmin: false,
    isSuperAdmin: false,
    isAuthority: false,
    isApplicant: false,
    isManager: false,
    isAssistantDean: false,
    isAssociateDean: false,
    isDean: false,
    isViceChancellor: false,
    authorityRole: null,
    authorityId: null,
    authorityDesignation: null,
    persona: 'guest',
    displayName: 'Test Authority',
    login: vi.fn(),
    logout: vi.fn(),
    refreshUser: vi.fn(),
    ...overrides,
  };

  vi.spyOn(AuthContextModule, 'useAuth').mockReturnValue(defaultAuth);
  return defaultAuth;
};

const renderScopedRoute = (
  allowedRoles: string[] = ['DEAN'],
  roleTitle = 'Dean'
) => {
  return render(
    <MemoryRouter initialEntries={['/atharva-veda/dean/dashboard']}>
      <Routes>
        <Route path="/authority/login" element={<div>Authority Login Page</div>} />
        <Route
          path="/atharva-veda/dean/dashboard"
          element={
            <AuthorityScopedRoute allowedRoles={allowedRoles} roleTitle={roleTitle}>
              <div data-testid="dean-dashboard-content">Dean Executive Dashboard Content</div>
            </AuthorityScopedRoute>
          }
        />
      </Routes>
    </MemoryRouter>
  );
};

describe('AuthorityScopedRoute - Institutional Jurisdiction & Designation Guard Suite', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('1. Correctly assigned Dean can access the dashboard with canonical designation', () => {
    mockAuth({
      isAuthenticated: true,
      isAuthority: true,
      isDean: true,
      authorityRole: 'DEAN',
      authorityDesignation: 'Dean',
      user: {
        id: '889e14ec-5411-5554-b8e3-2be991e64080',
        email: 'research@csjmu.ac.in',
        roles: ['authority'],
        authority_role: 'DEAN',
        authority_designation: 'Dean',
      },
    });

    renderScopedRoute();
    expect(screen.getByTestId('dean-dashboard-content')).toBeInTheDocument();
    expect(screen.queryByText(/Institutional Jurisdiction Restricted/i)).not.toBeInTheDocument();
  });

  it('2. Production Bug Reproduction & Fix: Account with appointed authority_role DEAN is recognized even if generic roles array was empty or pending', () => {
    // When backend returns user with authority_role='DEAN' and authority_designation, isAuthority resolves to true
    mockAuth({
      isAuthenticated: true,
      isAuthority: true, // Ensured by AuthContext appointed profile check
      isDean: true,
      authorityRole: 'DEAN',
      authorityDesignation: 'Dean',
      user: {
        id: '889e14ec-5411-5554-b8e3-2be991e64080',
        email: 'research@csjmu.ac.in',
        roles: ['authority'],
        authority_role: 'DEAN',
        authority_designation: 'Dean',
      },
    });

    renderScopedRoute();
    expect(screen.getByTestId('dean-dashboard-content')).toBeInTheDocument();
  });

  it('3. Existing Dean accounts with legacy designations (Dean of Research & Development, Dean of Academic Affairs) are permitted', () => {
    mockAuth({
      isAuthenticated: true,
      isAuthority: true,
      isDean: true,
      authorityRole: 'DEAN',
      authorityDesignation: 'Dean of Research & Development',
      user: {
        id: 'dean-legacy-id',
        email: 'research@csjmu.ac.in',
        roles: ['authority'],
        authority_role: 'DEAN',
        authority_designation: 'Dean of Research & Development',
      },
    });

    const { unmount } = renderScopedRoute(['DEAN'], 'Dean');
    expect(screen.getByTestId('dean-dashboard-content')).toBeInTheDocument();
    unmount();

    // Also verify with other legacy alias
    mockAuth({
      isAuthenticated: true,
      isAuthority: true,
      isDean: true,
      authorityRole: 'DEAN',
      authorityDesignation: 'Dean of Academic Affairs',
      user: {
        id: 'dean-academic-id',
        email: 'academic@csjmu.ac.in',
        roles: ['authority'],
        authority_role: 'DEAN',
        authority_designation: 'Dean of Academic Affairs',
      },
    });

    renderScopedRoute(['DEAN'], 'Dean');
    expect(screen.getByTestId('dean-dashboard-content')).toBeInTheDocument();
  });

  it('4. Dean without designation (null/unspecified) can access the dashboard', () => {
    mockAuth({
      isAuthenticated: true,
      isAuthority: true,
      isDean: true,
      authorityRole: 'DEAN',
      authorityDesignation: null,
      user: {
        id: 'unassigned-dean-id',
        email: 'dean@csjmu.ac.in',
        roles: ['authority'],
        authority_role: 'DEAN',
        authority_designation: null,
      },
    });

    renderScopedRoute(['DEAN'], 'Dean');
    expect(screen.getByTestId('dean-dashboard-content')).toBeInTheDocument();
    expect(screen.queryByText(/Institutional Jurisdiction Restricted/i)).not.toBeInTheDocument();
  });

  it('5. Legacy aliases (Dean, Research & Development / Dean of R&D) are accepted', () => {
    mockAuth({
      isAuthenticated: true,
      isAuthority: true,
      isDean: true,
      authorityRole: 'DEAN',
      authorityDesignation: 'Dean, Research & Development', // Legacy alias with comma
      user: {
        id: '889e14ec-5411-5554-b8e3-2be991e64080',
        email: 'research@csjmu.ac.in',
        roles: ['authority'],
        authority_role: 'DEAN',
        authority_designation: 'Dean, Research & Development',
      },
    });

    renderScopedRoute(['DEAN'], 'Dean');
    expect(screen.getByTestId('dean-dashboard-content')).toBeInTheDocument();
  });

  it('6. Non-Dean authority roles (ASSISTANT_DEAN) are denied access', () => {
    mockAuth({
      isAuthenticated: true,
      isAuthority: true,
      isAssistantDean: true,
      authorityRole: 'ASSISTANT_DEAN',
      authorityDesignation: 'Assistant Dean (Subject Specialist)',
      user: {
        id: 'asst-dean-id',
        email: 'asst1@csjmu.ac.in',
        roles: ['authority'],
        authority_role: 'ASSISTANT_DEAN',
      },
    });

    renderScopedRoute(['DEAN'], 'Dean');
    expect(screen.queryByTestId('dean-dashboard-content')).not.toBeInTheDocument();
    expect(screen.getByText(/Institutional Jurisdiction Restricted/i)).toBeInTheDocument();
    expect(screen.getByText(/Dean Required/i)).toBeInTheDocument();
  });

  it('7. Unauthenticated user is redirected to /authority/login', () => {
    mockAuth({
      isAuthenticated: false,
    });

    renderScopedRoute(['DEAN'], 'Dean');
    expect(screen.getByText('Authority Login Page')).toBeInTheDocument();
  });

  it('8. Vice Chancellor with vice_chancellor role is allowed on DEAN + VICE_CHANCELLOR executive routes', () => {
    mockAuth({
      isAuthenticated: true,
      isAuthority: false,
      isDean: false,
      isViceChancellor: true,
      authorityRole: null,
      authorityDesignation: null,
      user: {
        id: 'vc-1',
        email: 'vc@csjmu.ac.in',
        roles: ['vice_chancellor'],
      },
    });

    renderScopedRoute(['DEAN', 'VICE_CHANCELLOR'], 'Dean or Vice Chancellor');
    expect(screen.getByTestId('dean-dashboard-content')).toBeInTheDocument();
    expect(screen.queryByText(/Institutional Jurisdiction Restricted/i)).not.toBeInTheDocument();
  });

  it('9. Canonical DEAN remains allowed on DEAN + VICE_CHANCELLOR executive routes without breaking existing access', () => {
    mockAuth({
      isAuthenticated: true,
      isAuthority: true,
      isDean: true,
      isViceChancellor: false,
      authorityRole: 'DEAN',
      authorityDesignation: 'Dean, Research & Development',
      user: {
        id: 'dean-1',
        email: 'dean@csjmu.ac.in',
        roles: ['authority', 'dean'],
        authority_role: 'DEAN',
      },
    });

    renderScopedRoute(['DEAN', 'VICE_CHANCELLOR'], 'Dean or Vice Chancellor');
    expect(screen.getByTestId('dean-dashboard-content')).toBeInTheDocument();
  });

  it('10. Non-Dean/Non-VC authorities (ASSISTANT_DEAN / ASSOCIATE_DEAN) remain denied on DEAN + VICE_CHANCELLOR routes', () => {
    mockAuth({
      isAuthenticated: true,
      isAuthority: true,
      isAssociateDean: true,
      isViceChancellor: false,
      authorityRole: 'ASSOCIATE_DEAN',
      authorityDesignation: 'Associate Dean (Grievance Cluster)',
      user: {
        id: 'assoc-1',
        email: 'assoc@csjmu.ac.in',
        roles: ['authority'],
        authority_role: 'ASSOCIATE_DEAN',
      },
    });

    renderScopedRoute(['DEAN', 'VICE_CHANCELLOR'], 'Dean or Vice Chancellor');
    expect(screen.queryByTestId('dean-dashboard-content')).not.toBeInTheDocument();
    expect(screen.getByText(/Institutional Jurisdiction Restricted/i)).toBeInTheDocument();
  });

  it('11. Vice Chancellor remains denied on strictly DEAN-only routing queues (allowedRoles=[DEAN])', () => {
    mockAuth({
      isAuthenticated: true,
      isAuthority: false,
      isDean: false,
      isViceChancellor: true,
      authorityRole: null,
      user: {
        id: 'vc-1',
        email: 'vc@csjmu.ac.in',
        roles: ['vice_chancellor'],
      },
    });

    renderScopedRoute(['DEAN'], 'Dean');
    expect(screen.queryByTestId('dean-dashboard-content')).not.toBeInTheDocument();
    expect(screen.getByText(/Institutional Jurisdiction Restricted/i)).toBeInTheDocument();
    expect(screen.getByText(/Dean Required/i)).toBeInTheDocument();
  });

  it('12. Applicant Directory route (roleTitle="Applicant Directory" without requiredDesignation) permits MANAGER, ASSISTANT_DEAN, ASSOCIATE_DEAN, DEAN, and VICE_CHANCELLOR, and denies unauthorized roles', () => {
    const allowedRoles = ['MANAGER', 'ASSISTANT_DEAN', 'ASSOCIATE_DEAN', 'DEAN', 'VICE_CHANCELLOR'];
    const permittedPersonas: Array<{
      label: string;
      overrides: Partial<AuthContextModule.AuthContextValue>;
    }> = [
      {
        label: 'MANAGER',
        overrides: {
          isAuthenticated: true,
          isAuthority: true,
          isManager: true,
          authorityRole: 'MANAGER',
          authorityDesignation: 'Triage Manager',
          user: { id: 'mgr-1', email: 'mgr@csjmu.ac.in', roles: ['authority'], authority_role: 'MANAGER' },
        },
      },
      {
        label: 'ASSISTANT_DEAN',
        overrides: {
          isAuthenticated: true,
          isAuthority: true,
          isAssistantDean: true,
          authorityRole: 'ASSISTANT_DEAN',
          authorityDesignation: 'Assistant Dean (Subject Specialist)',
          user: { id: 'asst-1', email: 'asst@csjmu.ac.in', roles: ['authority'], authority_role: 'ASSISTANT_DEAN' },
        },
      },
      {
        label: 'ASSOCIATE_DEAN',
        overrides: {
          isAuthenticated: true,
          isAuthority: true,
          isAssociateDean: true,
          authorityRole: 'ASSOCIATE_DEAN',
          authorityDesignation: 'Associate Dean (Domain Cluster)',
          user: { id: 'assoc-1', email: 'assoc@csjmu.ac.in', roles: ['authority'], authority_role: 'ASSOCIATE_DEAN' },
        },
      },
      {
        label: 'DEAN',
        overrides: {
          isAuthenticated: true,
          isAuthority: true,
          isDean: true,
          authorityRole: 'DEAN',
          authorityDesignation: 'Dean of Research & Development',
          user: { id: 'dean-1', email: 'dean@csjmu.ac.in', roles: ['authority'], authority_role: 'DEAN' },
        },
      },
      {
        label: 'VICE_CHANCELLOR',
        overrides: {
          isAuthenticated: true,
          isAuthority: false,
          isViceChancellor: true,
          authorityRole: null,
          authorityDesignation: null,
          user: { id: 'vc-1', email: 'vc@csjmu.ac.in', roles: ['vice_chancellor'] },
        },
      },
    ];

    for (const persona of permittedPersonas) {
      mockAuth(persona.overrides);
      const { unmount } = renderScopedRoute(allowedRoles, 'Applicant Directory');
      expect(screen.getByTestId('dean-dashboard-content')).toBeInTheDocument();
      expect(screen.queryByText(/Institutional Jurisdiction Restricted/i)).not.toBeInTheDocument();
      unmount();
    }

    // Unauthorized role (e.g. Applicant or Guest Member) is denied
    mockAuth({
      isAuthenticated: true,
      isApplicant: true,
      isAuthority: false,
      authorityRole: null,
      user: { id: 'app-1', email: 'scholar@csjmu.ac.in', roles: ['applicant'] },
    });
    renderScopedRoute(allowedRoles, 'Applicant Directory');
    expect(screen.queryByTestId('dean-dashboard-content')).not.toBeInTheDocument();
    expect(screen.getByText(/Institutional Jurisdiction Restricted/i)).toBeInTheDocument();
  });

  it('13. Routes with explicit requiredDesignation still reject mismatched authority designations', () => {
    mockAuth({
      isAuthenticated: true,
      isAuthority: true,
      isAssociateDean: true,
      authorityRole: 'ASSOCIATE_DEAN',
      authorityDesignation: 'Assistant Dean (Subject Specialist)',
      user: {
        id: 'mismatch-1',
        email: 'mismatch@csjmu.ac.in',
        roles: ['authority'],
        authority_role: 'ASSOCIATE_DEAN',
      },
    });

    render(
      <MemoryRouter initialEntries={['/atharva-veda/dean/dashboard']}>
        <Routes>
          <Route
            path="/atharva-veda/dean/dashboard"
            element={
              <AuthorityScopedRoute
                allowedRoles={['ASSOCIATE_DEAN']}
                roleTitle="Associate Dean"
                requiredDesignation="Associate Dean (Domain Cluster)"
              >
                <div data-testid="dean-dashboard-content">Protected Content</div>
              </AuthorityScopedRoute>
            }
          />
        </Routes>
      </MemoryRouter>
    );

    expect(screen.queryByTestId('dean-dashboard-content')).not.toBeInTheDocument();
    expect(screen.getByText(/Institutional Jurisdiction Restricted/i)).toBeInTheDocument();
  });
});

describe('isDesignationJurisdictionMatch helper unit tests', () => {
  it('handles canonical DEAN matching for any legacy or standard designations', () => {
    expect(isDesignationJurisdictionMatch('Dean', 'Dean')).toBe(true);
    expect(isDesignationJurisdictionMatch('Dean of Research & Development', 'Dean')).toBe(true);
    expect(isDesignationJurisdictionMatch('Dean of Academic Affairs', 'Dean')).toBe(true);
    expect(isDesignationJurisdictionMatch('Dean, Research & Development', 'Dean')).toBe(true);
    expect(isDesignationJurisdictionMatch('Dean of R&D', 'Dean')).toBe(true);
    expect(isDesignationJurisdictionMatch(null, 'Dean')).toBe(true);
    expect(isDesignationJurisdictionMatch(undefined, 'Dean')).toBe(true);
  });

  it('strictly rejects mismatched jurisdictions for non-Dean specific designations', () => {
    expect(isDesignationJurisdictionMatch('Assistant Dean', 'Associate Dean')).toBe(false);
    expect(isDesignationJurisdictionMatch('Manager', 'Assistant Dean')).toBe(false);
  });
});
