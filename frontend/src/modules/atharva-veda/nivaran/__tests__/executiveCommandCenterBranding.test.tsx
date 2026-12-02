import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useNavigate } from 'react-router-dom';
import { AuthProvider, useAuth } from '../../../../context/AuthContext';
import { AuthorityScopedRoute } from '../../../../components/auth/AuthorityScopedRoute';
import { DeanExecutiveDashboardPage } from '../pages/DeanExecutiveDashboardPage';
import { authService } from '../../../../services/authService';
import { grievanceService } from '../services/grievanceService';
import { DeanDashboardDataResponse, ExecutiveLedgerResponse } from '../types/deanDashboard';

vi.mock('../../../../services/authService', () => ({
  authService: {
    getToken: vi.fn(),
    setToken: vi.fn(),
    removeToken: vi.fn(),
    getCurrentUser: vi.fn(),
    login: vi.fn(),
    logout: vi.fn(),
  },
}));

vi.mock('../services/grievanceService', () => ({
  grievanceService: {
    getDeanExecutiveDashboard: vi.fn(),
    getDeanDashboardCases: vi.fn(),
    getCommitteeRequests: vi.fn(),
    getCommittees: vi.fn(),
  },
}));

const mockDashboardData: DeanDashboardDataResponse = {
  generated_at: '2026-12-02T10:00:00Z',
  kpis: {
    total_cases: 12,
    active_cases: 8,
    pending_cases: 4,
    in_progress_cases: 3,
    resolved_cases: 3,
    closed_cases: 1,
    escalated_cases: 2,
    awaiting_info_cases: 1,
    critical_urgent_cases: 1,
    reopened_cases: 0,
    resolution_rate: 33.3,
    avg_resolution_time_hours: 24.0,
    avg_resolution_time_display: '1d 0h',
    ai_prediction_accuracy: 91.5,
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
    category_ratified: 10,
    assigned_to_assistant_dean: 8,
    unresolved_manager_queue: 2,
    oldest_pending_manager_case: null,
    avg_manager_age_display: '2h',
    ai_accuracy_percentage: 91.5,
    ai_predictions_total: 10,
    recent_overrides: [],
  },
  category_analytics: [],
  grievance_cluster_analytics: [],
  subject_cluster_analytics: [],
  priority_analysis: { counts: { CRITICAL: 1, HIGH: 2, MEDIUM: 5, LOW: 4 }, by_authority_level: {} },
  time_trends: [],
  routing_analytics: { by_routing_type: [], transitions: [] },
  fixed_authorities: [],
  resolution_analytics: {
    total_resolved: 4,
    resolution_rate: 33.3,
    avg_lifecycle_hours: 24.0,
    avg_lifecycle_display: '1d 0h',
    resolutions_by_authority_level: {},
    resolutions_by_category: {},
    resolutions_by_cluster: {},
  },
  oldest_cases: [],
  attention_items: [],
  recent_activities: [],
  routing_health: {
    grievances_with_active_assignment: 8,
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
};

const mockLedgerData: ExecutiveLedgerResponse = {
  items: [],
  total: 0,
  page: 1,
  page_size: 15,
  total_pages: 0,
};

const LoginHarness: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();

  const handleLogin = async () => {
    await login('user@example.edu', 'secret');
    navigate('/atharva-veda/dean/dashboard');
  };

  return (
    <button type="button" onClick={handleLogin}>
      Sign In To Executive Center
    </button>
  );
};

const renderProtectedCommandCenter = (initialPath = '/atharva-veda/dean/dashboard') => {
  return render(
    <AuthProvider>
      <MemoryRouter initialEntries={[initialPath]}>
        <Routes>
          <Route path="/login-harness" element={<LoginHarness />} />
          <Route path="/authority/login" element={<div>Authority Login</div>} />
          <Route
            path="/atharva-veda/dean/dashboard"
            element={
              <AuthorityScopedRoute
                allowedRoles={['DEAN', 'VICE_CHANCELLOR']}
                roleTitle="Dean or Vice Chancellor"
              >
                <DeanExecutiveDashboardPage />
              </AuthorityScopedRoute>
            }
          />
        </Routes>
      </MemoryRouter>
    </AuthProvider>
  );
};

describe('Executive Command Center Dynamic Role Branding (Real AuthProvider + Route Guard)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(grievanceService.getDeanExecutiveDashboard).mockResolvedValue(mockDashboardData);
    vi.mocked(grievanceService.getDeanDashboardCases).mockResolvedValue(mockLedgerData);
    vi.mocked(grievanceService.getCommitteeRequests).mockResolvedValue([]);
    vi.mocked(grievanceService.getCommittees).mockResolvedValue([]);
  });

  it('1. Direct route navigation / refresh as Dean renders Dean Executive Command Center', async () => {
    vi.mocked(authService.getToken).mockReturnValue('dean-jwt-token');
    vi.mocked(authService.getCurrentUser).mockResolvedValue({
      id: 'dean-user-1',
      email: 'any.dean@university.edu',
      first_name: 'Dean',
      last_name: 'Officer',
      roles: ['authority'],
      authority_role: 'DEAN',
      authority_designation: 'Dean',
    });

    renderProtectedCommandCenter('/atharva-veda/dean/dashboard');

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Dean Executive Command Center' })).toBeInTheDocument();
      expect(screen.queryByText('Vice Chancellor Executive Command Center')).not.toBeInTheDocument();
      expect(
        screen.getByText(
          'Comprehensive institutional redressal intelligence, stage-by-stage workflow progression, authority workload distribution, and administrative surveillance.'
        )
      ).toBeInTheDocument();
      expect(screen.getByText('EXECUTIVE OVERSIGHT')).toBeInTheDocument();
    });
  });

  it('2. Direct route navigation / refresh as Vice Chancellor renders Vice Chancellor Executive Command Center without relying on email or name', async () => {
    vi.mocked(authService.getToken).mockReturnValue('vc-jwt-token');
    vi.mocked(authService.getCurrentUser).mockResolvedValue({
      id: 'vc-user-1',
      email: 'arbitrary.person@example.org',
      first_name: 'Generic',
      last_name: 'Name',
      roles: ['vice_chancellor'],
      authority_role: null,
      authority_designation: null,
    });

    renderProtectedCommandCenter('/atharva-veda/dean/dashboard');

    await waitFor(() => {
      expect(
        screen.getByRole('heading', { name: 'Vice Chancellor Executive Command Center' })
      ).toBeInTheDocument();
      expect(screen.queryByText('Dean Executive Command Center')).not.toBeInTheDocument();
      expect(
        screen.getByText(
          'Comprehensive institutional oversight, executive intelligence, performance analytics, and administrative surveillance.'
        )
      ).toBeInTheDocument();
      expect(screen.getByText('SUPREME EXECUTIVE OVERSIGHT')).toBeInTheDocument();
    });
  });

  it('3. Post-login navigation as Vice Chancellor dynamically applies VC branding', async () => {
    vi.mocked(authService.getToken).mockReturnValue(null);
    vi.mocked(authService.login).mockResolvedValue({
      access_token: 'fresh-vc-token',
      token_type: 'bearer',
      expires_in: 3600,
    });
    vi.mocked(authService.getCurrentUser).mockResolvedValue({
      id: 'vc-user-2',
      email: 'another.account@example.org',
      roles: ['VICE_CHANCELLOR'],
      authority_role: null,
    });

    renderProtectedCommandCenter('/login-harness');

    fireEvent.click(screen.getByRole('button', { name: /Sign In To Executive Center/i }));

    await waitFor(() => {
      expect(
        screen.getByRole('heading', { name: 'Vice Chancellor Executive Command Center' })
      ).toBeInTheDocument();
      expect(screen.queryByText('Dean Executive Command Center')).not.toBeInTheDocument();
    });
  });

  it('4. Vice Chancellor receives read-only Committee Governance oversight without operational mutation buttons', async () => {
    vi.mocked(authService.getToken).mockReturnValue('vc-jwt-token');
    vi.mocked(authService.getCurrentUser).mockResolvedValue({
      id: 'vc-user-1',
      email: 'vc@csjmu.ac.in',
      roles: ['vice_chancellor'],
      authority_role: null,
      authority_designation: null,
    });
    vi.mocked(grievanceService.getCommitteeRequests).mockResolvedValue([
      {
        id: 'req-1',
        grievance_id: 'g-1',
        grievance_tracking_id: 'GRV-2026-001',
        requested_by_id: 'auth-1',
        requested_by_name: 'Dr. Assistant Dean',
        requested_by_role: 'ASSISTANT_DEAN',
        request_status: 'PENDING',
        justification: 'Fact-finding panel required',
        created_at: '2026-12-01T10:00:00Z',
      },
    ]);

    renderProtectedCommandCenter('/atharva-veda/dean/dashboard');

    await waitFor(() => {
      expect(
        screen.getByRole('heading', { name: 'Vice Chancellor Executive Command Center' })
      ).toBeInTheDocument();
      expect(screen.getByText('Read-Only Executive Oversight')).toBeInTheDocument();
      expect(screen.getByText(/Fact-finding panel required/i)).toBeInTheDocument();
    });

    expect(screen.queryByRole('button', { name: /\+ Form Inquiry Committee Directly/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /^Approve Request$/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /^Request Clarification$/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /^Reject$/i })).not.toBeInTheDocument();
  });
});
