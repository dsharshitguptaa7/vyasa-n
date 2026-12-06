import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { getAnveshanNavItems, getSamikshaNavItems } from '../../../config/navigation';
import { AuthContext, AuthContextValue } from '../../../context/AuthContext';
import { PhdPendencyDashboardPage } from '../phd/pages/PhdPendencyDashboardPage';
import { PhdCandidateDetailPage } from '../phd/pages/PhdCandidateDetailPage';
import { phdTrackingService } from '../phd/services/phdTrackingService';

function buildAuth(overrides: Partial<AuthContextValue>): AuthContextValue {
  return {
    user: { id: 'u1', email: 'actor@csjmu.ac.in', roles: ['authority'], first_name: 'Test', last_name: 'Actor' } as AuthContextValue['user'],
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

describe('SAMIKSHA Ph.D. Process Tracking Module', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('exposes Ph.D. Process Tracking nav links strictly to internal Ph.D. actors and excludes super_admin/applicant', () => {
    const mgrNav = getSamikshaNavItems(buildAuth({ isManager: true, authorityRole: 'MANAGER' }));
    expect(mgrNav.some((i) => i.id === 'phd-dashboard')).toBe(true);
    expect(mgrNav.some((i) => i.id === 'phd-register')).toBe(true);
    expect(mgrNav.some((i) => i.id === 'phd-registries')).toBe(false);

    const mgrAnveshan = getAnveshanNavItems(buildAuth({ isManager: true, authorityRole: 'MANAGER' }));
    expect(mgrAnveshan.map((i) => i.id)).toEqual([
      'anveshan-supervisors',
      'anveshan-research-centres',
      'anveshan-research-scholars',
      'anveshan-research-analytics',
    ]);

    const vcNav = getSamikshaNavItems(
      buildAuth({ isViceChancellor: true, isAuthority: false, user: { id: 'vc', email: 'vc@csjmu.ac.in', roles: ['vice_chancellor'] } as AuthContextValue['user'] })
    );
    expect(vcNav.some((i) => i.id === 'phd-dashboard')).toBe(true);

    const saNav = getSamikshaNavItems(
      buildAuth({
        isSuperAdmin: true,
        isAdmin: true,
        isManager: true,
        user: { id: 'sa', email: 'sa@csjmu.ac.in', roles: ['super_admin'] } as AuthContextValue['user'],
      })
    );
    expect(saNav.some((i) => i.id === 'phd-dashboard')).toBe(false);

    const assocNav = getSamikshaNavItems(
      buildAuth({ isAssociateDean: true, authorityRole: 'ASSOCIATE_DEAN' })
    );
    expect(assocNav.some((i) => i.id === 'phd-dashboard')).toBe(false);
  });

  it('renders PhdPendencyDashboardPage KPI metrics and pending expert table', async () => {
    vi.spyOn(phdTrackingService, 'getPendencyDashboard').mockResolvedValue({
      total_registered: 4,
      in_progress_count: 3,
      closed_count: 1,
      cancelled_count: 0,
      awaiting_expert_reports_count: 2,
      overdue_expert_reports_count: 1,
      overdue_threshold_days: 15,
      stage_counts: { REPORTS_PENDING: 2, CLOSED: 1 },
      pending_expert_evaluations: [
        {
          candidate_id: 'cand-1',
          case_code: 'PHD-2026-0001',
          registration_number: 'PHD/2026/01',
          candidate_name: 'Aarav Sharma',
          subject_name: 'Computer Science',
          expert_assignment_id: 'exp-1',
          slot_number: 1,
          expert_name: 'Prof. K. Verma',
          expert_institution: 'IIT Kanpur',
          dispatch_date: '2026-09-01',
          thesis_sent_date: '2026-09-01',
          days_pending: 24,
          is_overdue: true,
        },
      ],
      active_candidate_pendencies: [],
      recently_updated: [],
    });

    render(
      <AuthContext.Provider value={buildAuth({ isManager: true, authorityRole: 'MANAGER' })}>
        <MemoryRouter initialEntries={['/modules/sama-veda/phd']}>
          <Routes>
            <Route path="/modules/sama-veda/phd" element={<PhdPendencyDashboardPage />} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );

    await waitFor(() => {
      expect(screen.getByText('Ph.D. Process Overview')).toBeInTheDocument();
      expect(screen.getByText(/Prof\. K\. Verma/)).toBeInTheDocument();
      expect(screen.getByText('24 days')).toBeInTheDocument();
      expect(screen.getByText('Delayed')).toBeInTheDocument();
    });
  });

  it('renders PhdCandidateDetailPage with Manager edit button hidden for read-only VC', async () => {
    vi.spyOn(phdTrackingService, 'getCandidateDetail').mockResolvedValue({
      id: 'cand-1',
      case_code: 'PHD-2026-0001',
      registration_number: 'PHD/2026/01',
      candidate_name: 'Aarav Sharma',
      candidate_email: 'aarav@csjmu.ac.in',
      subject_id: 'subj-1',
      subject_name_snapshot: 'Computer Science',
      research_centre_name_snapshot: 'UIET Kanpur',
      supervisor_name_snapshot: 'Dr. Meena',
      admission_batch: '2026',
      research_mode: 'FULL_TIME',
      workflow_stage: 'REPORTS_PENDING',
      step1_status: 'VC_APPROVED',
      step2_status: 'REPORTS_IN_PROGRESS',
      is_cancelled: false,
      version: 2,
      created_at: '2026-09-01T10:00:00Z',
      updated_at: '2026-09-10T10:00:00Z',
      stage_history: [],
      documents: [],
      committee_reviews: [],
      dean_records: [],
      vc_eoffice_records: [],
      expert_slots: [],
      viva_schedules: [],
      instructions: [],
      created_by_user_id: 'mgr-1',
    });

    render(
      <AuthContext.Provider
        value={buildAuth({
          isViceChancellor: true,
          isAuthority: false,
          user: { id: 'vc', email: 'vc@csjmu.ac.in', roles: ['vice_chancellor'] } as AuthContextValue['user'],
        })}
      >
        <MemoryRouter initialEntries={['/modules/sama-veda/phd/candidates/cand-1']}>
          <Routes>
            <Route path="/modules/sama-veda/phd/candidates/:candidateId" element={<PhdCandidateDetailPage />} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );

    await waitFor(() => {
      expect(screen.getByText('Aarav Sharma')).toBeInTheDocument();
      expect(screen.getByText('Vice Chancellor Read-Only Overview')).toBeInTheDocument();
    });
    expect(screen.queryByRole('button', { name: 'Edit Record Details' })).not.toBeInTheDocument();
  });

  it('updates instruction thread immediately on Assistant Dean reply without full dossier reload', async () => {
    const getDetailSpy = vi.spyOn(phdTrackingService, 'getCandidateDetail').mockResolvedValue({
      id: 'cand-1',
      case_code: 'PHD-2026-0001',
      registration_number: 'PHD/2026/01',
      candidate_name: 'Aarav Sharma',
      candidate_email: 'aarav@csjmu.ac.in',
      subject_id: 'subj-1',
      subject_name_snapshot: 'Computer Science',
      research_centre_name_snapshot: 'UIET Kanpur',
      supervisor_name_snapshot: 'Dr. Meena',
      admission_batch: '2026',
      research_mode: 'FULL_TIME',
      workflow_stage: 'REPORTS_PENDING',
      step1_status: 'VC_APPROVED',
      step2_status: 'REPORTS_IN_PROGRESS',
      is_cancelled: false,
      version: 2,
      created_at: '2026-09-01T10:00:00Z',
      updated_at: '2026-09-10T10:00:00Z',
      stage_history: [],
      documents: [],
      committee_reviews: [],
      dean_records: [],
      vc_eoffice_records: [],
      expert_slots: [],
      viva_schedules: [],
      instructions: [
        {
          id: 'ins-1',
          directive_code: 'PHD-INS-2026-001',
          candidate_id: 'cand-1',
          subject_title: 'Verify Dispatch Docket',
          priority: 'HIGH',
          status: 'OPEN',
          initiated_by_name_snapshot: 'Dr. Dean',
          target_name_snapshot: 'Dr. AD One',
          last_activity_at: '2026-09-10T10:00:00Z',
          created_at: '2026-09-10T10:00:00Z',
          messages: [
            {
              id: 'msg-1',
              directive_id: 'ins-1',
              sequence_no: 1,
              message_type: 'DIRECTIVE_ISSUED',
              sender_user_id: 'dean-1',
              sender_role_snapshot: 'DEAN',
              sender_name_snapshot: 'Dr. Dean',
              body: 'Please verify physical dispatch docket.',
              created_at: '2026-09-10T10:00:00Z',
            },
          ],
        },
      ],
      created_by_user_id: 'mgr-1',
    });

    const replySpy = vi.spyOn(phdTrackingService, 'replyToInstruction').mockResolvedValue({
      id: 'ins-1',
      directive_code: 'PHD-INS-2026-001',
      candidate_id: 'cand-1',
      subject_title: 'Verify Dispatch Docket',
      priority: 'HIGH',
      status: 'RESPONDED',
      initiated_by_name_snapshot: 'Dr. Dean',
      target_name_snapshot: 'Dr. AD One',
      last_activity_at: '2026-09-11T11:00:00Z',
      created_at: '2026-09-10T10:00:00Z',
      messages: [
        {
          id: 'msg-1',
          directive_id: 'ins-1',
          sequence_no: 1,
          message_type: 'DIRECTIVE_ISSUED',
          sender_user_id: 'dean-1',
          sender_role_snapshot: 'DEAN',
          sender_name_snapshot: 'Dr. Dean',
          body: 'Please verify physical dispatch docket.',
          created_at: '2026-09-10T10:00:00Z',
        },
        {
          id: 'msg-2',
          directive_id: 'ins-1',
          sequence_no: 2,
          message_type: 'ASSISTANT_DEAN_RESPONSE',
          sender_user_id: 'ad-1',
          sender_role_snapshot: 'ASSISTANT_DEAN',
          sender_name_snapshot: 'Dr. AD One',
          body: 'AD1 verified dispatch receipt in Cluster A.',
          created_at: '2026-09-11T11:00:00Z',
        },
      ],
    });

    render(
      <AuthContext.Provider value={buildAuth({ isAssistantDean: true, authorityRole: 'ASSISTANT_DEAN' })}>
        <MemoryRouter initialEntries={['/modules/sama-veda/phd/candidates/cand-1']}>
          <Routes>
            <Route path="/modules/sama-veda/phd/candidates/:candidateId" element={<PhdCandidateDetailPage />} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );

    await waitFor(() => {
      expect(screen.getByText('Aarav Sharma')).toBeInTheDocument();
    });
    expect(getDetailSpy).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole('button', { name: /Instructions & Documents/i }));
    const input = screen.getByPlaceholderText('Write a response or status update...');
    fireEvent.change(input, { target: { value: 'AD1 verified dispatch receipt in Cluster A.' } });

    const sendBtn = screen.getByRole('button', { name: 'Send Reply' });
    fireEvent.click(sendBtn);

    await waitFor(() => {
      expect(replySpy).toHaveBeenCalledWith('ins-1', {
        body: 'AD1 verified dispatch receipt in Cluster A.',
        status_update: null,
      });
      expect(screen.getByText('RESPONDED')).toBeInTheDocument();
      expect(screen.getByText('AD1 verified dispatch receipt in Cluster A.')).toBeInTheDocument();
      expect(screen.getByText('Response saved.')).toBeInTheDocument();
    });

    // Loading spinner cleared & input cleared immediately without re-fetching entire candidate dossier
    expect(input).toHaveValue('');
    expect(sendBtn.querySelector('.vyasa-spinner')).toBeNull();
    expect(getDetailSpy).toHaveBeenCalledTimes(1);
  });

  it('renders all 4 analytics charts from live API dashboard data', async () => {
    vi.spyOn(phdTrackingService, 'getPendencyDashboard').mockResolvedValue({
      overdue_threshold_days: 15,
      total_registered: 5,
      in_progress_count: 3,
      closed_count: 1,
      cancelled_count: 1,
      overdue_expert_reports_count: 1,
      stage_counts: {
        REPORTS_PENDING: 2,
        VC_EOFFICE_PENDING: 1,
        CLOSED: 1,
        CANCELLED: 1,
      },
      pending_expert_evaluations: [],
      active_candidate_pendencies: [],
      recently_updated: [],
      expert_reports_overview: {
        active_assigned_count: 6,
        active_reports_received_count: 4,
        active_reports_awaited_count: 2,
        replaced_experts_count: 1,
      },
      monthly_activity: [
        { month: '2026-08', label: 'Aug 2026', new_registrations: 2, progress_updates: 3 },
        { month: '2026-09', label: 'Sep 2026', new_registrations: 3, progress_updates: 5 },
      ],
    });

    render(
      <AuthContext.Provider value={buildAuth({ isManager: true, authorityRole: 'MANAGER' })}>
        <MemoryRouter>
          <PhdPendencyDashboardPage />
        </MemoryRouter>
      </AuthContext.Provider>
    );

    await waitFor(() => {
      expect(screen.getByText('Candidate Progress Overview')).toBeInTheDocument();
      expect(screen.getByText('Candidate Status Distribution')).toBeInTheDocument();
      expect(screen.getByText('Expert Report Overview')).toBeInTheDocument();
      expect(screen.getByText('Monthly Activity')).toBeInTheDocument();
      expect(screen.getByRole('img', { name: 'Candidate status distribution donut chart' })).toBeInTheDocument();
      expect(screen.getByRole('img', { name: 'Monthly activity bar chart' })).toBeInTheDocument();
      expect(screen.getAllByText('Reports Awaited').length).toBeGreaterThanOrEqual(2);
      expect(screen.getByText('Replaced Experts')).toBeInTheDocument();
      expect(screen.getByText('Aug 2026')).toBeInTheDocument();
      expect(screen.getByText('Sep 2026')).toBeInTheDocument();
    });
  });

  it('renders clean empty states across charts and Assistant Dean cluster badge on zero-record view', async () => {
    vi.spyOn(phdTrackingService, 'getPendencyDashboard').mockResolvedValue({
      overdue_threshold_days: 15,
      total_registered: 0,
      in_progress_count: 0,
      closed_count: 0,
      cancelled_count: 0,
      overdue_expert_reports_count: 0,
      stage_counts: {},
      pending_expert_evaluations: [],
      active_candidate_pendencies: [],
      recently_updated: [],
      expert_reports_overview: {
        active_assigned_count: 0,
        active_reports_received_count: 0,
        active_reports_awaited_count: 0,
        replaced_experts_count: 0,
      },
      monthly_activity: [],
    });

    render(
      <AuthContext.Provider value={buildAuth({ isAssistantDean: true, authorityRole: 'ASSISTANT_DEAN' })}>
        <MemoryRouter>
          <PhdPendencyDashboardPage />
        </MemoryRouter>
      </AuthContext.Provider>
    );

    await waitFor(() => {
      expect(screen.getByText('Assistant Dean Subject Cluster View')).toBeInTheDocument();
      expect(screen.getByText('No candidate records yet')).toBeInTheDocument();
      expect(screen.getByText('No records to summarize')).toBeInTheDocument();
      expect(screen.getByText('No expert assignments yet')).toBeInTheDocument();
      expect(screen.getByText('No dated activity recorded')).toBeInTheDocument();
    });
  });
});
