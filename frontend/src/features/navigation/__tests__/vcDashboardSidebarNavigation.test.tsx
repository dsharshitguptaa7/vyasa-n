import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import {
  MemoryRouter,
  createMemoryRouter,
  RouterProvider,
} from 'react-router-dom';
import { AppRoutes } from '../../../App';
import { AuthProvider } from '../../../context/AuthContext';
import { authService } from '../../../services/authService';
import { vcDirectiveService } from '../../../services/vcDirectiveService';
import { notificationService } from '../../../services/notificationService';
import { grievanceService } from '../../../modules/atharva-veda/nivaran/services/grievanceService';
import { executiveReportService } from '../../../modules/atharva-veda/nivaran/services/executiveReportService';
import { getNextWisdomShloka } from '../../../services/wisdomService';
import { twoFactorService } from '../../../services/twoFactorService';
import { getRoleDashboardDestination } from '../../../config/navigation';
import type { AuthenticatedUser } from '../../../types/auth';

vi.mock('../../../services/authService', () => ({
  authService: {
    getToken: vi.fn(),
    setToken: vi.fn(),
    removeToken: vi.fn(),
    getCurrentUser: vi.fn(),
    login: vi.fn(),
    logout: vi.fn(),
  },
}));

vi.mock('../../../services/vcDirectiveService', () => ({
  vcDirectiveService: {
    listEligibleAuthorities: vi.fn().mockResolvedValue({ count: 0, authorities: [] }),
    listVcConversations: vi.fn().mockResolvedValue({ count: 0, conversations: [] }),
    getVcConversationDetail: vi.fn(),
    listParticipantConversations: vi.fn().mockResolvedValue({ count: 0, conversations: [] }),
    getParticipantConversationDetail: vi.fn(),
    getUnreadCount: vi.fn().mockResolvedValue({ unread_count: 0, role: 'VICE_CHANCELLOR' }),
    getUnreadWsTicket: vi.fn().mockRejectedValue(new Error('No WS in test')),
    getUnreadWsUrl: vi.fn().mockReturnValue('ws://localhost/unread'),
    getWsTicket: vi.fn().mockRejectedValue(new Error('No WS in test')),
    getConversationWsUrl: vi.fn().mockReturnValue('ws://localhost/conv'),
    emitUnreadChanged: vi.fn(),
  },
  DIRECTIVES_UNREAD_CHANGED_EVENT: 'vyasa:directives-unread-changed',
}));

vi.mock('../../../services/notificationService', () => ({
  notificationService: {
    getSummary: vi.fn().mockResolvedValue({ unread_count: 0, total_count: 0 }),
  },
}));

vi.mock('../../../services/wisdomService', () => ({
  getNextWisdomShloka: vi.fn().mockResolvedValue(null),
}));

vi.mock('../../../services/twoFactorService', () => ({
  twoFactorService: {
    getStoredChallenge: vi.fn().mockReturnValue(null),
    setStoredChallenge: vi.fn(),
    clearStoredChallenge: vi.fn(),
  },
}));

vi.mock('../../../modules/atharva-veda/nivaran/services/grievanceService', () => ({
  grievanceService: {
    getMyGrievances: vi.fn().mockResolvedValue([]),
    getDeanExecutiveDashboard: vi.fn().mockResolvedValue({
      generated_at: '2026-12-02T10:00:00Z',
      kpis: {
        total_cases: 5,
        active_cases: 3,
        pending_cases: 1,
        in_progress_cases: 2,
        resolved_cases: 2,
        closed_cases: 0,
        escalated_cases: 0,
        awaiting_info_cases: 0,
        critical_urgent_cases: 0,
        reopened_cases: 0,
        resolution_rate: 40,
        avg_resolution_time_hours: 12,
        avg_resolution_time_display: '12h',
        ai_prediction_accuracy: 90,
      },
      workflow_pipeline: [],
      bottlenecks: [],
      aging_distribution: [],
      authority_workloads: [],
      assistant_dean_panel: [],
      associate_dean_panel: [],
      manager_triage: {
        awaiting_ai_review: 0,
        awaiting_category_ratification: 0,
        category_overridden: 0,
        category_ratified: 5,
        assigned_to_assistant_dean: 3,
        unresolved_manager_queue: 1,
        oldest_pending_manager_case: null,
        avg_manager_age_display: '1h',
        ai_accuracy_percentage: 90,
        ai_predictions_total: 5,
        recent_overrides: [],
      },
      category_analytics: [],
      grievance_cluster_analytics: [],
      subject_cluster_analytics: [],
      priority_analysis: { counts: { CRITICAL: 0, HIGH: 1, MEDIUM: 2, LOW: 2 }, by_authority_level: {} },
      time_trends: [],
      routing_analytics: { by_routing_type: [], transitions: [] },
      fixed_authorities: [],
      resolution_analytics: {
        total_resolved: 2,
        resolution_rate: 40,
        avg_lifecycle_hours: 12,
        avg_lifecycle_display: '12h',
        resolutions_by_authority_level: {},
        resolutions_by_category: {},
        resolutions_by_cluster: {},
      },
      oldest_cases: [],
      attention_items: [],
      recent_activities: [],
      routing_health: {
        grievances_with_active_assignment: 3,
        grievances_without_active_assignment: 0,
        categories_missing_routing: 0,
        subjects_missing_cluster: 0,
        clusters_missing_authority: 0,
        is_healthy: true,
      },
      filters_metadata: {
        categories: [],
        subjects: [],
        subject_clusters: [],
        grievance_clusters: [],
        authorities: [],
        priorities: ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'],
        statuses: ['SUBMITTED', 'ASSIGNED', 'IN_PROGRESS', 'RESOLVED'],
        levels: ['MANAGER', 'ASSISTANT_DEAN', 'ASSOCIATE_DEAN', 'DEAN', 'RESOLVED'],
        aging_buckets: ['<24h', '1-3d'],
      },
    }),
    getDeanDashboardCases: vi.fn().mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 15,
      total_pages: 0,
    }),
    getCommitteeRequests: vi.fn().mockResolvedValue([]),
    getCommittees: vi.fn().mockResolvedValue([]),
  },
}));

vi.mock('../../../modules/atharva-veda/nivaran/services/executiveReportService', () => ({
  executiveReportService: {
    getPlatformDiscovery: vi.fn().mockResolvedValue({
      pillars: [],
      report_types: [],
      scope_types: [],
      ecosystem_components: [
        {
          key: 'executive_summary',
          label: 'Ecosystem Executive Overview',
          description: 'Overview matrix',
          default_selected: true,
        },
        {
          key: 'methodology',
          label: 'Methodology & Unit Boundaries',
          description: 'Required methodology',
          default_selected: true,
        },
      ],
    }),
    listReports: vi.fn().mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 10,
      total_pages: 0,
    }),
  },
}));

const vcUser: AuthenticatedUser = {
  id: 'vc-1',
  email: 'vc@csjmu.ac.in',
  login_id: 'VC-CSJMU-01',
  first_name: 'Vinay',
  last_name: 'Pathak',
  fullName: 'Prof. Vinay Pathak',
  roles: ['vice_chancellor'],
  authority_role: null,
  authority_designation: null,
  is_active: true,
  is_verified: true,
};

const deanUser: AuthenticatedUser = {
  id: 'dean-1',
  email: 'dean.rd@csjmu.ac.in',
  first_name: 'Namita',
  last_name: 'Tiwari',
  fullName: 'Prof. Namita Tiwari',
  roles: ['authority'],
  authority_role: 'DEAN',
  authority_designation: 'Dean R&D',
  is_active: true,
  is_verified: true,
};

const renderWithMemoryRouter = (initialEntry: string) =>
  render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>
  );

describe('VC & Dean Sidebar Navigation and Route Mapping Regression Suite', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.HTMLElement.prototype.scrollIntoView = vi.fn();
    vi.mocked(getNextWisdomShloka).mockResolvedValue(null);
    vi.mocked(twoFactorService.getStoredChallenge).mockReturnValue(null);
    vi.mocked(vcDirectiveService.getUnreadCount).mockResolvedValue({
      unread_count: 0,
      role: 'VICE_CHANCELLOR',
    });
    vi.mocked(notificationService.getSummary).mockResolvedValue({
      unread_count: 0,
      total_count: 0,
    } as any);
  });

  it('1 & 2. VC sidebar has distinct destinations; clicking Dashboard opens VC Executive Dashboard and clicking VC Directives opens VC Directives page', async () => {
    vi.mocked(authService.getToken).mockReturnValue('vc-jwt-token');
    vi.mocked(authService.getCurrentUser).mockResolvedValue(vcUser);

    renderWithMemoryRouter('/vc/directives');

    // Starts on VC Directives page
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /VC Directives & Communications/i })).toBeInTheDocument();
    });

    const dashboardLink = screen.getByRole('link', { name: /^Dashboard$/i });
    const profileLink = screen.getByTestId('sidebar-nav-profile');
    const directivesLink = screen.getByTestId('sidebar-nav-vc-directives');
    const commandCenterLink = screen.getByRole('link', { name: /^Executive Command Center$/i });
    const reportsLink = screen.getByRole('link', { name: /^Executive Reports$/i });

    // Distinct href destinations
    expect(dashboardLink).toHaveAttribute('href', '/dashboard');
    expect(profileLink).toHaveAttribute('href', '/profile');
    expect(directivesLink).toHaveAttribute('href', '/vc/directives');
    expect(commandCenterLink).toHaveAttribute('href', '/atharva-veda/dean/dashboard');
    expect(reportsLink).toHaveAttribute('href', '/atharva-veda/dean/reports');

    // On /vc/directives, VC Directives is active and Dashboard is NOT active
    expect(directivesLink).toHaveAttribute('aria-current', 'page');
    expect(dashboardLink).not.toHaveAttribute('aria-current', 'page');

    // 1. VC clicks Dashboard -> lands on VC Executive Dashboard (/dashboard)
    fireEvent.click(dashboardLink);

    await waitFor(() => {
      expect(screen.getByTestId('dashboard-welcome-banner')).toBeInTheDocument();
      expect(screen.getByTestId('dashboard-welcome-heading')).toHaveTextContent('Welcome, Vinay Pathak');
      expect(screen.getByText('Supreme Executive Authority • Office of the Vice Chancellor')).toBeInTheDocument();
      expect(screen.queryByRole('heading', { name: /VC Directives & Communications/i })).not.toBeInTheDocument();
    });

    expect(screen.getByRole('link', { name: /^Dashboard$/i })).toHaveAttribute('aria-current', 'page');
    expect(screen.getByTestId('sidebar-nav-vc-directives')).not.toHaveAttribute('aria-current', 'page');

    // 2. VC clicks VC Directives -> lands on VC Directives page
    fireEvent.click(screen.getByTestId('sidebar-nav-vc-directives'));

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /VC Directives & Communications/i })).toBeInTheDocument();
      expect(screen.queryByTestId('dashboard-welcome-banner')).not.toBeInTheDocument();
    });

    // VC clicks My Profile -> lands on VC Profile page
    fireEvent.click(screen.getByTestId('sidebar-nav-profile'));
    await waitFor(() => {
      expect(screen.getByTestId('card-personal-info')).toBeInTheDocument();
    });

    // VC clicks Executive Command Center -> lands on NIVARAN VC Executive Command Center
    fireEvent.click(screen.getByRole('link', { name: /^Executive Command Center$/i }));
    await waitFor(() => {
      expect(
        screen.getByRole('heading', { name: 'Vice Chancellor Executive Command Center' })
      ).toBeInTheDocument();
    });

    // VC clicks Executive Reports -> lands on Executive Reports page
    fireEvent.click(screen.getByRole('link', { name: /^Executive Reports$/i }));
    await waitFor(() => {
      expect(screen.getByText(/Centralized Multi-Pillar Executive Reports/i)).toBeInTheDocument();
    });
  });

  it('3. VC refreshes /dashboard -> remains on VC Executive Dashboard without redirecting to /vc/directives', async () => {
    vi.mocked(authService.getToken).mockReturnValue('vc-jwt-token');
    vi.mocked(authService.getCurrentUser).mockResolvedValue(vcUser);

    const { unmount } = renderWithMemoryRouter('/dashboard');

    await waitFor(() => {
      expect(screen.getByTestId('dashboard-welcome-banner')).toBeInTheDocument();
      expect(screen.getByText('Supreme Executive Authority • Office of the Vice Chancellor')).toBeInTheDocument();
    });

    unmount();

    // Simulate full browser refresh at /dashboard
    renderWithMemoryRouter('/dashboard');

    await waitFor(() => {
      expect(screen.getByTestId('dashboard-welcome-banner')).toBeInTheDocument();
      expect(screen.getByTestId('dashboard-welcome-heading')).toHaveTextContent('Welcome, Vinay Pathak');
      expect(screen.queryByRole('heading', { name: /VC Directives & Communications/i })).not.toBeInTheDocument();
    });

    expect(getRoleDashboardDestination({ isAuthenticated: true, isViceChancellor: true, user: vcUser })).toBe('/dashboard');
  });

  it('4. VC logs out from VC Directives and logs in again -> redirects to VC Executive Dashboard (/dashboard)', async () => {
    let activeToken: string | null = 'vc-jwt-token';
    vi.mocked(authService.getToken).mockImplementation(() => activeToken);
    vi.mocked(authService.getCurrentUser).mockResolvedValue(vcUser);
    vi.mocked(authService.logout).mockImplementation(() => {
      activeToken = null;
    });
    vi.mocked(authService.login).mockImplementation(async () => {
      activeToken = 'vc-jwt-token-2';
      return {
        access_token: 'vc-jwt-token-2',
        token_type: 'bearer',
        expires_in: 3600,
        requires_two_factor: false,
        requires_password_change: false,
      };
    });

    renderWithMemoryRouter('/vc/directives');

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /VC Directives & Communications/i })).toBeInTheDocument();
    });

    // VC logs out
    fireEvent.click(screen.getByTestId('sidebar-logout-btn'));

    await waitFor(() => {
      expect(authService.logout).toHaveBeenCalled();
      expect(screen.getByRole('tab', { name: /VC Login/i })).toBeInTheDocument();
    });

    // VC logs in again via VC Login tab
    fireEvent.click(screen.getByRole('tab', { name: /VC Login/i }));
    fireEvent.change(screen.getByLabelText(/VC Login ID/i), {
      target: { value: 'VC-CSJMU-01' },
    });
    fireEvent.change(screen.getByLabelText(/Security Credential/i), {
      target: { value: 'VcStrongPass123!' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Sign In as Authority/i }));

    await waitFor(() => {
      expect(screen.getByTestId('dashboard-welcome-banner')).toBeInTheDocument();
      expect(screen.getByTestId('dashboard-welcome-heading')).toHaveTextContent('Welcome, Vinay Pathak');
      expect(screen.queryByRole('heading', { name: /VC Directives & Communications/i })).not.toBeInTheDocument();
    });
  });

  it('5 & 6. Dean clicks Dashboard -> opens Dean Executive Dashboard; Dean opens Executive Command Center -> opens Dean Command Center', async () => {
    vi.mocked(authService.getToken).mockReturnValue('dean-jwt-token');
    vi.mocked(authService.getCurrentUser).mockResolvedValue(deanUser);

    renderWithMemoryRouter('/atharva-veda/dean/dashboard');

    // Starts at Executive Command Center (Dean)
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Dean Executive Command Center' })).toBeInTheDocument();
    });

    const dashboardLink = screen.getByRole('link', { name: /^Dashboard$/i });
    const profileLink = screen.getByTestId('sidebar-nav-profile');
    const commandCenterLink = screen.getByRole('link', { name: /^Executive Command Center$/i });
    const reportsLink = screen.getByRole('link', { name: /^Executive Reports$/i });

    expect(dashboardLink).toHaveAttribute('href', '/dashboard');
    expect(profileLink).toHaveAttribute('href', '/profile');
    expect(commandCenterLink).toHaveAttribute('href', '/atharva-veda/dean/dashboard');
    expect(reportsLink).toHaveAttribute('href', '/atharva-veda/dean/reports');
    expect(screen.queryByTestId('sidebar-nav-vc-directives')).not.toBeInTheDocument();

    // 5. Dean clicks Dashboard -> lands on /dashboard
    fireEvent.click(dashboardLink);
    await waitFor(() => {
      expect(screen.getByTestId('dashboard-welcome-banner')).toBeInTheDocument();
      expect(screen.getByTestId('dashboard-welcome-heading')).toHaveTextContent('Welcome, Namita Tiwari');
    });

    // 6. Dean opens Executive Command Center -> lands on /atharva-veda/dean/dashboard
    fireEvent.click(screen.getByRole('link', { name: /^Executive Command Center$/i }));
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Dean Executive Command Center' })).toBeInTheDocument();
    });

    // Dean opens My Profile -> lands on /profile
    fireEvent.click(screen.getByTestId('sidebar-nav-profile'));
    await waitFor(() => {
      expect(screen.getByTestId('card-personal-info')).toBeInTheDocument();
    });

    // Dean opens Executive Reports -> lands on /atharva-veda/dean/reports
    fireEvent.click(screen.getByRole('link', { name: /^Executive Reports$/i }));
    await waitFor(() => {
      expect(screen.getByText(/Centralized Multi-Pillar Executive Reports/i)).toBeInTheDocument();
    });

    expect(getRoleDashboardDestination({ isAuthenticated: true, isDean: true, user: deanUser })).toBe(
      '/atharva-veda/dean/dashboard'
    );
  });

  it('7. Browser back/forward navigation works cleanly across VC Dashboard, VC Directives, and Executive Command Center', async () => {
    vi.mocked(authService.getToken).mockReturnValue('vc-jwt-token');
    vi.mocked(authService.getCurrentUser).mockResolvedValue(vcUser);

    const router = createMemoryRouter(
      [
        {
          path: '*',
          element: (
            <AuthProvider>
              <AppRoutes />
            </AuthProvider>
          ),
        },
      ],
      { initialEntries: ['/dashboard'] }
    );

    render(<RouterProvider router={router} />);

    // 1) Initial: /dashboard
    await waitFor(() => {
      expect(screen.getByTestId('dashboard-welcome-banner')).toBeInTheDocument();
    });
    expect(router.state.location.pathname).toBe('/dashboard');

    // 2) Navigate to VC Directives
    fireEvent.click(screen.getByTestId('sidebar-nav-vc-directives'));
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /VC Directives & Communications/i })).toBeInTheDocument();
    });
    expect(router.state.location.pathname).toBe('/vc/directives');

    // 3) Navigate to Executive Command Center
    fireEvent.click(screen.getByRole('link', { name: /^Executive Command Center$/i }));
    await waitFor(() => {
      expect(
        screen.getByRole('heading', { name: 'Vice Chancellor Executive Command Center' })
      ).toBeInTheDocument();
    });
    expect(router.state.location.pathname).toBe('/atharva-veda/dean/dashboard');

    // 4) Navigate to Dashboard via sidebar
    fireEvent.click(screen.getByRole('link', { name: /^Dashboard$/i }));
    await waitFor(() => {
      expect(screen.getByTestId('dashboard-welcome-banner')).toBeInTheDocument();
    });
    expect(router.state.location.pathname).toBe('/dashboard');

    // 5) Browser Back -> Executive Command Center
    await act(async () => {
      await router.navigate(-1);
    });
    expect(router.state.location.pathname).toBe('/atharva-veda/dean/dashboard');
    await waitFor(() => {
      expect(
        screen.getByRole('heading', { name: 'Vice Chancellor Executive Command Center' })
      ).toBeInTheDocument();
    });

    // 6) Browser Back -> VC Directives
    await act(async () => {
      await router.navigate(-1);
    });
    expect(router.state.location.pathname).toBe('/vc/directives');
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /VC Directives & Communications/i })).toBeInTheDocument();
    });

    // 7) Browser Forward -> Executive Command Center
    await act(async () => {
      await router.navigate(1);
    });
    expect(router.state.location.pathname).toBe('/atharva-veda/dean/dashboard');
    await waitFor(() => {
      expect(
        screen.getByRole('heading', { name: 'Vice Chancellor Executive Command Center' })
      ).toBeInTheDocument();
    });

    // 8) Browser Forward -> Dashboard
    await act(async () => {
      await router.navigate(1);
    });
    expect(router.state.location.pathname).toBe('/dashboard');
    await waitFor(() => {
      expect(screen.getByTestId('dashboard-welcome-banner')).toBeInTheDocument();
    });
  });
});
