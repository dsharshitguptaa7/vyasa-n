import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import * as AuthContextModule from '../../../context/AuthContext';
import { VyasaDashboardPage } from '../../dashboard/VyasaDashboardPage';
import { getNivaranDestination } from '../../../utils/personaRouting';

vi.mock('../../../modules/atharva-veda/nivaran/services/grievanceService', () => ({
  grievanceService: {
    getMyGrievances: vi.fn().mockResolvedValue([]),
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
  };
  vi.spyOn(AuthContextModule, 'useAuth').mockReturnValue(defaultAuth);
  return defaultAuth;
};

const renderLauncherWithRoutes = () => {
  return render(
    <MemoryRouter initialEntries={['/dashboard']}>
      <Routes>
        <Route path="/dashboard" element={<VyasaDashboardPage />} />
        <Route path="/atharva-veda/my-grievances" element={<div data-testid="dest-applicant">Applicant My Grievances</div>} />
        <Route path="/modules/atharva-veda/nivaran/my-grievances" element={<div data-testid="dest-applicant">Applicant My Grievances</div>} />
        <Route path="/atharva-veda/dean/dashboard" element={<div data-testid="dest-executive">Executive Command Center</div>} />
        <Route path="/atharva-veda/manager/queue" element={<div data-testid="dest-manager">Manager Queue</div>} />
        <Route path="/atharva-veda/assistant-dean/dashboard" element={<div data-testid="dest-asst">Assistant Dean Dashboard</div>} />
        <Route path="/atharva-veda/associate-dean/dashboard" element={<div data-testid="dest-assoc">Associate Dean Dashboard</div>} />
      </Routes>
    </MemoryRouter>
  );
};

describe('Ecosystem Service Launcher — Role-Based NIVARAN Navigation', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('1. Applicant clicks NIVARAN launcher CTA -> navigates to applicant my-grievances route', () => {
    mockAuth({
      isApplicant: true,
      persona: 'applicant',
      user: { id: 'app-1', email: 'scholar@csjmu.ac.in', roles: ['applicant'] },
    });

    renderLauncherWithRoutes();
    fireEvent.click(screen.getByTestId('open-service-btn-nivaran'));

    expect(screen.getByTestId('dest-applicant')).toBeInTheDocument();
  });

  it('2. Vice Chancellor clicks NIVARAN launcher CTA -> navigates to Executive Command Center, NOT my-grievances', () => {
    mockAuth({
      isViceChancellor: true,
      isApplicant: false,
      isAuthority: false,
      isDean: false,
      persona: 'vice_chancellor',
      user: { id: 'vc-1', email: 'vc@csjmu.ac.in', roles: ['vice_chancellor'] },
    });

    renderLauncherWithRoutes();
    fireEvent.click(screen.getByTestId('open-service-btn-nivaran'));

    expect(screen.getByTestId('dest-executive')).toBeInTheDocument();
    expect(screen.queryByTestId('dest-applicant')).not.toBeInTheDocument();
  });

  it('3. Dean clicks NIVARAN launcher CTA -> navigates to Executive Command Center, NOT my-grievances', () => {
    mockAuth({
      isAuthority: true,
      isDean: true,
      authorityRole: 'DEAN',
      authorityDesignation: 'Dean',
      persona: 'dean',
      user: { id: 'dean-1', email: 'research@csjmu.ac.in', roles: ['authority'], authority_role: 'DEAN' },
    });

    renderLauncherWithRoutes();
    fireEvent.click(screen.getByTestId('open-service-btn-nivaran'));

    expect(screen.getByTestId('dest-executive')).toBeInTheDocument();
    expect(screen.queryByTestId('dest-applicant')).not.toBeInTheDocument();
  });

  it('4. Manager, Assistant Dean, and Associate Dean click NIVARAN launcher CTA -> route to their respective authority desks', () => {
    mockAuth({
      isAuthority: true,
      isManager: true,
      authorityRole: 'MANAGER',
      persona: 'manager',
      user: { id: 'mgr-1', email: 'mgr@csjmu.ac.in', roles: ['authority'], authority_role: 'MANAGER' },
    });
    const { unmount: u1 } = renderLauncherWithRoutes();
    fireEvent.click(screen.getByTestId('open-service-btn-nivaran'));
    expect(screen.getByTestId('dest-manager')).toBeInTheDocument();
    u1();

    mockAuth({
      isAuthority: true,
      isAssistantDean: true,
      authorityRole: 'ASSISTANT_DEAN',
      persona: 'assistant_dean',
      user: { id: 'asst-1', email: 'asst@csjmu.ac.in', roles: ['authority'], authority_role: 'ASSISTANT_DEAN' },
    });
    const { unmount: u2 } = renderLauncherWithRoutes();
    fireEvent.click(screen.getByTestId('open-service-btn-nivaran'));
    expect(screen.getByTestId('dest-asst')).toBeInTheDocument();
    u2();

    mockAuth({
      isAuthority: true,
      isAssociateDean: true,
      authorityRole: 'ASSOCIATE_DEAN',
      persona: 'associate_dean',
      user: { id: 'assoc-1', email: 'assoc@csjmu.ac.in', roles: ['authority'], authority_role: 'ASSOCIATE_DEAN' },
    });
    renderLauncherWithRoutes();
    fireEvent.click(screen.getByTestId('open-service-btn-nivaran'));
    expect(screen.getByTestId('dest-assoc')).toBeInTheDocument();
  });

  it('5. getNivaranDestination resolves VC via isViceChancellor, persona, or user.roles without falling back to my-grievances', () => {
    expect(getNivaranDestination({ isAuthenticated: true, isViceChancellor: true })).toBe('/atharva-veda/dean/dashboard');
    expect(getNivaranDestination({ isAuthenticated: true, persona: 'vice_chancellor' })).toBe('/atharva-veda/dean/dashboard');
    expect(getNivaranDestination({ isAuthenticated: true, user: { roles: ['vice_chancellor'] } })).toBe('/atharva-veda/dean/dashboard');
    expect(getNivaranDestination({ isAuthenticated: true, isDean: true })).toBe('/atharva-veda/dean/dashboard');
    expect(getNivaranDestination({ isAuthenticated: true, isApplicant: true })).toBe('/atharva-veda/my-grievances');
    expect(getNivaranDestination({ isAuthenticated: false })).toBe('/applicant/login');
  });
});
