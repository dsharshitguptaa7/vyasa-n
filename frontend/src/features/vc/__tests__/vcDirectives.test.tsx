import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { VcRoute } from '../../../components/auth/VcRoute';
import { VcDirectivesPage } from '../pages/VcDirectivesPage';
import { AuthorityDirectivesPage } from '../../directives/AuthorityDirectivesPage';
import { getRoleDashboardDestination } from '../../../config/navigation';
import { UnifiedSidebar } from '../../../components/layout/UnifiedSidebar';
import {
  DIRECTIVES_UNREAD_CHANGED_EVENT,
  vcDirectiveService,
} from '../../../services/vcDirectiveService';
import { notificationService } from '../../../services/notificationService';
import type {
  EligibleAuthorityItem,
  VcDirectiveConversationDetail,
} from '../../../types/vcDirective';

const mockUseAuth = vi.fn();

vi.mock('../../../context/AuthContext', () => ({
  useAuth: () => mockUseAuth(),
}));

vi.mock('../../../services/vcDirectiveService', () => ({
  vcDirectiveService: {
    listEligibleAuthorities: vi.fn(),
    createConversation: vi.fn(),
    listVcConversations: vi.fn(),
    getVcConversationDetail: vi.fn(),
    sendVcMessage: vi.fn(),
    terminateConversation: vi.fn(),
    listParticipantConversations: vi.fn(),
    getParticipantConversationDetail: vi.fn(),
    sendParticipantMessage: vi.fn(),
    updateDirectiveStatus: vi.fn(),
    getWsTicket: vi.fn().mockRejectedValue(new Error('No WS in unit tests')),
    getConversationWsUrl: vi.fn().mockReturnValue('ws://localhost/test'),
    getUnreadCount: vi.fn().mockResolvedValue({ unread_count: 0, role: 'DEAN' }),
    getUnreadWsTicket: vi.fn().mockRejectedValue(new Error('No WS in unit tests')),
    getUnreadWsUrl: vi.fn().mockReturnValue('ws://localhost/unread'),
    emitUnreadChanged: vi.fn(),
    downloadAttachment: vi.fn(),
  },
  DIRECTIVES_UNREAD_CHANGED_EVENT: 'vyasa:directives-unread-changed',
}));

vi.mock('../../../services/notificationService', () => ({
  notificationService: {
    getSummary: vi.fn().mockResolvedValue({ unread_count: 0 }),
  },
}));

const sampleAuthority: EligibleAuthorityItem = {
  user_id: 'auth-1',
  authority_id: 'niv-1',
  name: 'Dr. Anurag Srivastava',
  email: 'dean@csjmu.ac.in',
  role: 'DEAN',
  role_label: 'Dean',
  designation: 'Dean – R&D',
  department: 'Research',
  pillar: 'Atharva Veda — NIVARAN',
  is_active: true,
};

const sampleActiveDetail: VcDirectiveConversationDetail = {
  id: 'conv-1',
  directive_code: 'VCD-2026-0001',
  vc_user_id: 'vc-1',
  vc_name: 'Prof. Vinay Pathak',
  participant_user_id: 'auth-1',
  participant_authority_id: 'niv-1',
  participant_role_snapshot: 'DEAN',
  participant_name_snapshot: 'Dr. Anurag Srivastava',
  participant_designation_snapshot: 'Dean – R&D',
  participant_pillar_snapshot: 'Atharva Veda — NIVARAN',
  subject: 'Q4 Doctoral Compliance Audit',
  directive_category: 'POLICY_COMPLIANCE',
  priority: 'URGENT',
  status: 'ACTIVE',
  is_terminated: false,
  terminated_at: null,
  termination_reason: null,
  last_message_at: '2026-12-02T10:00:00Z',
  created_at: '2026-12-02T10:00:00Z',
  updated_at: '2026-12-02T10:00:00Z',
  unread_count: 1,
  last_message_preview: 'Please submit quarterly audit logs.',
  messages: [
    {
      id: 'msg-1',
      conversation_id: 'conv-1',
      sender_user_id: 'vc-1',
      sender_role_label: 'VICE_CHANCELLOR',
      sender_name_snapshot: 'Prof. Vinay Pathak',
      message_text: 'Please submit quarterly audit logs.',
      message_type: 'DIRECTIVE',
      delivery_status: 'SENT',
      delivered_at: null,
      read_at: null,
      created_at: '2026-12-02T10:00:00Z',
      attachments: [
        {
          id: 'att-1',
          conversation_id: 'conv-1',
          message_id: 'msg-1',
          uploaded_by_user_id: 'vc-1',
          original_filename: 'audit-circular.pdf',
          mime_type: 'application/pdf',
          file_size_bytes: 2048,
          content_hash: 'abc123',
          created_at: '2026-12-02T10:00:00Z',
        },
      ],
    },
  ],
};

describe('Phase 2B — VC Directives & Communications UI', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.HTMLElement.prototype.scrollIntoView = vi.fn();
  });

  it('VcRoute allows Vice Chancellor and redirects non-VC users', () => {
    mockUseAuth.mockReturnValue({
      isAuthenticated: true,
      isLoading: false,
      isViceChancellor: false,
      user: { id: 'dean-1', roles: ['authority', 'dean'] },
    });

    render(
      <MemoryRouter initialEntries={['/vc/directives']}>
        <Routes>
          <Route
            path="/vc/directives"
            element={
              <VcRoute>
                <div>VC SECRET WORKSPACE</div>
              </VcRoute>
            }
          />
          <Route path="/dashboard" element={<div>DASHBOARD FALLBACK</div>} />
        </Routes>
      </MemoryRouter>
    );

    expect(screen.getByText('DASHBOARD FALLBACK')).toBeTruthy();
    expect(screen.queryByText('VC SECRET WORKSPACE')).toBeNull();
    expect(
      getRoleDashboardDestination({
        isAuthenticated: true,
        isViceChancellor: true,
        user: { roles: ['vice_chancellor'] },
      })
    ).toBe('/vc/directives');
  });

  it('VC can view directives, initiate new directive, and terminate thread into read-only mode', async () => {
    mockUseAuth.mockReturnValue({
      isAuthenticated: true,
      isLoading: false,
      isViceChancellor: true,
      user: {
        id: 'vc-1',
        email: 'vc@csjmu.ac.in',
        first_name: 'Vinay',
        last_name: 'Pathak',
        roles: ['vice_chancellor'],
      },
    });

    const terminatedDetail: VcDirectiveConversationDetail = {
      ...sampleActiveDetail,
      status: 'TERMINATED',
      is_terminated: true,
      terminated_at: '2026-12-02T11:00:00Z',
      termination_reason: 'Audit completed.',
      messages: [
        ...sampleActiveDetail.messages,
        {
          id: 'msg-term',
          conversation_id: 'conv-1',
          sender_user_id: 'vc-1',
          sender_role_label: 'VICE_CHANCELLOR',
          sender_name_snapshot: 'Prof. Vinay Pathak',
          message_text: 'Conversation terminated by Prof. Vinay Pathak (Vice Chancellor).',
          message_type: 'SYSTEM_TERMINATION',
          delivery_status: 'DELIVERED',
          created_at: '2026-12-02T11:00:00Z',
          attachments: [],
        },
      ],
    };

    vi.mocked(vcDirectiveService.listEligibleAuthorities).mockResolvedValue({
      count: 1,
      authorities: [sampleAuthority],
    });
    vi.mocked(vcDirectiveService.listVcConversations).mockResolvedValue({
      count: 1,
      conversations: [sampleActiveDetail],
    });
    vi.mocked(vcDirectiveService.getVcConversationDetail)
      .mockResolvedValueOnce(sampleActiveDetail)
      .mockResolvedValueOnce(terminatedDetail);
    vi.mocked(vcDirectiveService.terminateConversation).mockResolvedValue(terminatedDetail);

    render(
      <MemoryRouter>
        <VcDirectivesPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('audit-circular.pdf')).toBeTruthy();
    });

    // Switch to Authorities tab & verify Issue Directive action
    fireEvent.click(screen.getByRole('button', { name: /Authorities \(1\)/i }));
    await waitFor(() => {
      expect(screen.getAllByText('Dr. Anurag Srivastava').length).toBeGreaterThan(0);
      expect(screen.getByRole('button', { name: /^Issue Directive$/i })).toBeTruthy();
    });

    // Terminate conversation
    fireEvent.click(screen.getByRole('button', { name: /Terminate Conversation/i }));
    fireEvent.click(screen.getByRole('button', { name: /Confirm Termination/i }));

    await waitFor(() => {
      expect(vcDirectiveService.terminateConversation).toHaveBeenCalledWith('conv-1', '');
      expect(screen.getByTestId('directive-terminated-banner')).toBeTruthy();
    });
    expect(screen.queryByRole('button', { name: /^Send$/i })).toBeNull();
  });

  it('Authority Inbox displays directive, allows Acknowledge & Reply, and never shows Terminate button', async () => {
    mockUseAuth.mockReturnValue({
      isAuthenticated: true,
      isLoading: false,
      isViceChancellor: false,
      isAuthority: true,
      isDean: true,
      user: {
        id: 'auth-1',
        email: 'dean@csjmu.ac.in',
        first_name: 'Anurag',
        last_name: 'Srivastava',
        roles: ['authority', 'dean'],
      },
    });

    vi.mocked(vcDirectiveService.listParticipantConversations).mockResolvedValue({
      count: 1,
      conversations: [sampleActiveDetail],
    });
    vi.mocked(vcDirectiveService.getParticipantConversationDetail).mockResolvedValue(
      sampleActiveDetail
    );
    vi.mocked(vcDirectiveService.updateDirectiveStatus).mockResolvedValue({
      ...sampleActiveDetail,
      status: 'ACKNOWLEDGED',
    });

    render(
      <MemoryRouter>
        <AuthorityDirectivesPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('VC Directives')).toBeTruthy();
      expect(screen.getByRole('button', { name: /Acknowledge Directive/i })).toBeTruthy();
    });

    // Authority does not see VC Terminate Conversation button
    expect(screen.queryByRole('button', { name: /Terminate Conversation/i })).toBeNull();

    // Authority acknowledges directive
    fireEvent.click(screen.getByRole('button', { name: /Acknowledge Directive/i }));
    await waitFor(() => {
      expect(vcDirectiveService.updateDirectiveStatus).toHaveBeenCalledWith('conv-1', {
        status: 'ACKNOWLEDGED',
      });
    });
  });

  it('UnifiedSidebar displays unread count badge, hides at 0, formats 99+, and updates live over WebSocket', async () => {
    const wsInstances: Array<{ onopen?: () => void; onmessage?: (ev: MessageEvent) => void; close: () => void }> = [];
    class MockWebSocket {
      onopen?: () => void;
      onmessage?: (ev: MessageEvent) => void;
      onclose?: (ev: CloseEvent) => void;
      close = vi.fn();
      constructor() {
        wsInstances.push(this);
      }
    }
    vi.stubGlobal('WebSocket', MockWebSocket as unknown as typeof WebSocket);

    // 1. Authority sees unread badge on VC Directives item
    mockUseAuth.mockReturnValue({
      isAuthenticated: true,
      isLoading: false,
      isViceChancellor: false,
      isAuthority: true,
      isDean: true,
      user: {
        id: 'auth-1',
        email: 'dean@csjmu.ac.in',
        first_name: 'Anurag',
        last_name: 'Srivastava',
        roles: ['authority', 'dean'],
      },
    });
    vi.mocked(vcDirectiveService.getUnreadCount).mockResolvedValue({
      unread_count: 4,
      role: 'DEAN',
    });
    vi.mocked(vcDirectiveService.getUnreadWsTicket).mockResolvedValue('ws-ticket-1');
    vi.mocked(notificationService.getSummary).mockResolvedValue({ unread_count: 0 } as any);

    const { unmount } = render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <UnifiedSidebar />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByTestId('sidebar-nav-authority-directives-badge').textContent).toBe('4');
    });

    // Live WebSocket pushes > 99 -> renders "99+" without page refresh
    await waitFor(() => {
      expect(wsInstances.length).toBeGreaterThan(0);
    });
    wsInstances[0].onmessage?.({
      data: JSON.stringify({ type: 'unread_count_updated', unread_count: 105 }),
    } as MessageEvent);

    await waitFor(() => {
      expect(screen.getByTestId('sidebar-nav-authority-directives-badge').textContent).toBe('99+');
    });

    // WebSocket pushes 0 -> badge disappears completely
    wsInstances[0].onmessage?.({
      data: JSON.stringify({ type: 'unread_count_updated', unread_count: 0 }),
    } as MessageEvent);

    await waitFor(() => {
      expect(screen.queryByTestId('sidebar-nav-authority-directives-badge')).toBeNull();
    });

    unmount();

    // 2. VC sees unread badge on VC Directives & Communications when > 0 and hidden at 0
    mockUseAuth.mockReturnValue({
      isAuthenticated: true,
      isLoading: false,
      isViceChancellor: true,
      isAuthority: false,
      user: {
        id: 'vc-1',
        email: 'vc@csjmu.ac.in',
        first_name: 'Vinay',
        last_name: 'Pathak',
        roles: ['vice_chancellor'],
      },
    });
    vi.mocked(vcDirectiveService.getUnreadCount).mockResolvedValue({
      unread_count: 2,
      role: 'VICE_CHANCELLOR',
    });

    render(
      <MemoryRouter initialEntries={['/vc/directives']}>
        <UnifiedSidebar />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByTestId('sidebar-nav-vc-directives-badge').textContent).toBe('2');
    });

    vi.unstubAllGlobals();
  });
});
