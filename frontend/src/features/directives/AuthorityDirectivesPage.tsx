import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Badge, Card, PageContainer } from '@vyasa/ui';
import { formatRelativeTimeIST } from '@vyasa/ui';
import { useAuth } from '../../context/AuthContext';
import { vcDirectiveService } from '../../services/vcDirectiveService';
import type {
  VcDirectiveConversationDetail,
  VcDirectiveConversationSummary,
  VcDirectiveMessage,
  VcDirectiveStatus,
} from '../../types/vcDirective';
import { DirectiveThreadPane } from './DirectiveThreadPane';
import {
  getDirectivePriorityVariant,
  getDirectiveStatusLabel,
  getDirectiveStatusVariant,
  useDirectiveWebSocket,
} from './useDirectiveWebSocket';

const ELIGIBLE_AUTHORITY_ROLES = new Set([
  'authority',
  'dean',
  'dean_rd',
  'associate_dean',
  'assistant_dean',
  'manager',
  'registrar',
  'sama_content_admin',
  'sama_content_editor',
  'anudaan_admin',
  'anudaan_finance_officer',
  'anudaan_gallery_editor',
]);

export const AuthorityDirectivesPage: React.FC = () => {
  const { user, isViceChancellor, isAuthority, isDean, isAssociateDean, isAssistantDean, isManager, isSuperAdmin } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();

  const normalizedRoles = useMemo(
    () => ((user?.roles as string[]) || []).map((r) => r.toLowerCase()),
    [user]
  );

  const isVcUser =
    isViceChancellor || normalizedRoles.includes('vice_chancellor') || normalizedRoles.includes('vc');
  const hasAuthorityRole =
    isAuthority ||
    isDean ||
    isAssociateDean ||
    isAssistantDean ||
    isManager ||
    normalizedRoles.some((r) => ELIGIBLE_AUTHORITY_ROLES.has(r));

  const [conversations, setConversations] = useState<VcDirectiveConversationSummary[]>([]);
  const [selectedConversationId, setSelectedConversationId] = useState<string | null>(
    searchParams.get('conversation')
  );
  const [selectedDetail, setSelectedDetail] = useState<VcDirectiveConversationDetail | null>(null);

  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [priorityFilter, setPriorityFilter] = useState('');

  const [isLoadingList, setIsLoadingList] = useState(true);
  const [isLoadingDetail, setIsLoadingDetail] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [isUpdatingStatus, setIsUpdatingStatus] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadConversations = useCallback(async () => {
    if (!hasAuthorityRole || isVcUser) return;
    try {
      setIsLoadingList(true);
      const res = await vcDirectiveService.listParticipantConversations({
        search: searchTerm,
        status: statusFilter,
        priority: priorityFilter,
      });
      const list = res.conversations || [];
      setConversations(list);
      if (!selectedConversationId && list.length > 0) {
        setSelectedConversationId(list[0].id);
      }
    } catch (err: any) {
      setErrorMessage(err?.message || 'Unable to load VC Directives inbox.');
    } finally {
      setIsLoadingList(false);
    }
  }, [hasAuthorityRole, isVcUser, searchTerm, statusFilter, priorityFilter, selectedConversationId]);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  const loadDetail = useCallback(async (conversationId: string) => {
    try {
      setIsLoadingDetail(true);
      setErrorMessage(null);
      const detail = await vcDirectiveService.getParticipantConversationDetail(conversationId);
      setSelectedDetail(detail);
      setConversations((prev) =>
        prev.map((item) => (item.id === detail.id ? { ...item, ...detail, unread_count: 0 } : item))
      );
      vcDirectiveService.emitUnreadChanged();
    } catch (err: any) {
      setErrorMessage(err?.message || 'Unable to load directive conversation.');
    } finally {
      setIsLoadingDetail(false);
    }
  }, []);

  useEffect(() => {
    if (selectedConversationId && hasAuthorityRole && !isVcUser) {
      loadDetail(selectedConversationId);
    }
  }, [selectedConversationId, hasAuthorityRole, isVcUser, loadDetail]);

  const handleSelectConversation = (conversationId: string) => {
    setSelectedConversationId(conversationId);
    setSearchParams({ conversation: conversationId });
  };

  const handleWsMessageReceived = useCallback((msg: VcDirectiveMessage) => {
    setSelectedDetail((prev) => {
      if (!prev || prev.id !== msg.conversation_id) return prev;
      if (prev.messages.some((existing) => existing.id === msg.id)) return prev;
      return {
        ...prev,
        last_message_at: msg.created_at,
        last_message_preview: msg.message_text.slice(0, 140),
        messages: [...prev.messages, msg],
      };
    });
    setConversations((prev) =>
      prev.map((item) =>
        item.id === msg.conversation_id
          ? {
              ...item,
              last_message_at: msg.created_at,
              last_message_preview: msg.message_text.slice(0, 140),
            }
          : item
      )
    );
  }, []);

  const handleDeliveryReceipt = useCallback(
    (payload: { conversation_id: string; message_ids: string[]; delivered_at?: string | null }) => {
      const deliveredSet = new Set(payload.message_ids || []);
      setSelectedDetail((prev) => {
        if (!prev || prev.id !== payload.conversation_id) return prev;
        return {
          ...prev,
          messages: prev.messages.map((m) =>
            deliveredSet.has(m.id) && m.delivery_status === 'SENT'
              ? {
                  ...m,
                  delivery_status: 'DELIVERED',
                  delivered_at: payload.delivered_at ?? m.delivered_at,
                }
              : m
          ),
        };
      });
    },
    []
  );

  const handleReadReceipt = useCallback(
    (payload: { conversation_id: string; message_ids: string[]; read_at?: string | null }) => {
      const readSet = new Set(payload.message_ids || []);
      setSelectedDetail((prev) => {
        if (!prev || prev.id !== payload.conversation_id) return prev;
        return {
          ...prev,
          messages: prev.messages.map((m) =>
            readSet.has(m.id)
              ? {
                  ...m,
                  delivery_status: 'READ',
                  read_at: payload.read_at ?? m.read_at,
                }
              : m
          ),
        };
      });
    },
    []
  );

  const handleStatusUpdated = useCallback(
    (payload: { conversation_id: string; status: VcDirectiveStatus; message?: VcDirectiveMessage }) => {
      setSelectedDetail((prev) => {
        if (!prev || prev.id !== payload.conversation_id) return prev;
        const nextMessages =
          payload.message && !prev.messages.some((m) => m.id === payload.message?.id)
            ? [...prev.messages, payload.message]
            : prev.messages;
        return {
          ...prev,
          status: payload.status,
          messages: nextMessages,
        };
      });
      setConversations((prev) =>
        prev.map((item) =>
          item.id === payload.conversation_id ? { ...item, status: payload.status } : item
        )
      );
    },
    []
  );

  const handleTerminatedEvent = useCallback(
    (payload: {
      conversation_id: string;
      status: VcDirectiveStatus;
      is_terminated: boolean;
      terminated_at?: string | null;
      termination_reason?: string | null;
      system_message?: VcDirectiveMessage;
    }) => {
      setSelectedDetail((prev) => {
        if (!prev || prev.id !== payload.conversation_id) return prev;
        const nextMessages =
          payload.system_message && !prev.messages.some((m) => m.id === payload.system_message?.id)
            ? [...prev.messages, payload.system_message]
            : prev.messages;
        return {
          ...prev,
          status: 'TERMINATED',
          is_terminated: true,
          terminated_at: payload.terminated_at ?? prev.terminated_at,
          termination_reason: payload.termination_reason ?? prev.termination_reason,
          messages: nextMessages,
        };
      });
      setConversations((prev) =>
        prev.map((item) =>
          item.id === payload.conversation_id
            ? {
                ...item,
                status: 'TERMINATED',
                is_terminated: true,
                terminated_at: payload.terminated_at ?? item.terminated_at,
                termination_reason: payload.termination_reason ?? item.termination_reason,
              }
            : item
        )
      );
    },
    []
  );

  const { wsState, sendWsMessage, sendMarkRead } = useDirectiveWebSocket({
    conversationId: selectedDetail?.id,
    isTerminated: selectedDetail?.is_terminated || selectedDetail?.status === 'TERMINATED',
    asVc: false,
    onMessageReceived: handleWsMessageReceived,
    onDeliveryReceipt: handleDeliveryReceipt,
    onReadReceipt: handleReadReceipt,
    onStatusUpdated: handleStatusUpdated,
    onTerminated: handleTerminatedEvent,
    onSocketError: setErrorMessage,
  });

  useEffect(() => {
    if (wsState === 'connected' && selectedDetail?.id) {
      sendMarkRead();
    }
  }, [wsState, selectedDetail?.id, sendMarkRead]);

  const handleSendMessage = async (text: string, files: File[]) => {
    if (!selectedDetail?.id) return;
    setIsSending(true);
    setErrorMessage(null);
    const clientMsgId =
      typeof crypto !== 'undefined' && crypto.randomUUID ? crypto.randomUUID() : `auth-${Date.now()}`;

    try {
      if (files.length === 0 && wsState === 'connected' && sendWsMessage(text, clientMsgId)) {
        return;
      }
      const created = await vcDirectiveService.sendParticipantMessage(selectedDetail.id, {
        message_text: text,
        client_msg_id: clientMsgId,
        files,
      });
      handleWsMessageReceived(created);
    } catch (err: any) {
      setErrorMessage(err?.message || 'Failed to send reply.');
      throw err;
    } finally {
      setIsSending(false);
    }
  };

  const handleUpdateStatus = async (status: 'ACKNOWLEDGED' | 'ACTION_IN_PROGRESS') => {
    if (!selectedDetail?.id) return;
    try {
      setIsUpdatingStatus(true);
      setErrorMessage(null);
      await vcDirectiveService.updateDirectiveStatus(selectedDetail.id, { status });
      await loadDetail(selectedDetail.id);
      await loadConversations();
    } catch (err: any) {
      setErrorMessage(err?.message || 'Unable to update directive status.');
    } finally {
      setIsUpdatingStatus(false);
    }
  };

  if (isVcUser) {
    return (
      <PageContainer style={{ paddingTop: '28px' }}>
        <Card variant="scholarly" style={{ padding: '24px' }}>
          <h2 style={{ marginTop: 0, color: '#0f2b48' }}>VC Executive Communications</h2>
          <p style={{ color: '#475569' }}>
            You are signed in as Vice Chancellor. Manage and issue executive directives from the VC Directives &amp; Communications console.
          </p>
          <Link to="/vc/directives" style={{ color: '#c85602', fontWeight: 700 }}>
            Open VC Directives &amp; Communications &rarr;
          </Link>
        </Card>
      </PageContainer>
    );
  }

  if (!hasAuthorityRole || (isSuperAdmin && !hasAuthorityRole)) {
    return (
      <PageContainer style={{ paddingTop: '28px' }}>
        <Card variant="scholarly" style={{ padding: '24px' }}>
          <h2 style={{ marginTop: 0, color: '#991b1b' }}>Institutional Authority Access Required</h2>
          <p style={{ color: '#475569' }}>
            The VC Directives inbox is restricted to active institutional authorities addressed by the Office of the Vice Chancellor.
          </p>
        </Card>
      </PageContainer>
    );
  }

  return (
    <PageContainer style={{ paddingTop: '20px', paddingBottom: '28px' }}>
      <div style={{ marginBottom: '18px' }}>
        <div style={{ fontSize: '11.5px', fontWeight: 700, color: '#c85602', letterSpacing: '0.06em' }}>
          INSTITUTIONAL AUTHORITY INBOX
        </div>
        <h1 style={{ margin: '2px 0 4px', fontSize: '24px', color: 'var(--vyasa-primary, #0f2b48)' }}>
          VC Directives
        </h1>
        <p style={{ margin: 0, fontSize: '13.5px', color: 'var(--vyasa-text-secondary, #4b5565)' }}>
          Review directives from the Vice Chancellor, acknowledge compliance, download official circulars, and respond in real time.
        </p>
      </div>

      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'minmax(300px, 360px) minmax(0, 1fr)',
          gap: '18px',
          alignItems: 'start',
        }}
      >
        <Card
          variant="scholarly"
          style={{
            padding: '14px',
            display: 'flex',
            flexDirection: 'column',
            gap: '12px',
            maxHeight: '78vh',
          }}
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <input
              type="search"
              aria-label="Search VC Directives"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search subject or reference code..."
              style={{
                padding: '8px 10px',
                borderRadius: '7px',
                border: '1px solid #cbd5e1',
                fontSize: '13px',
              }}
            />
            <div style={{ display: 'flex', gap: '6px' }}>
              <select
                aria-label="Filter directives by status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                style={{
                  flex: 1,
                  padding: '6px 8px',
                  borderRadius: '6px',
                  border: '1px solid #cbd5e1',
                  fontSize: '12px',
                }}
              >
                <option value="">All Statuses</option>
                <option value="ACTIVE">Active</option>
                <option value="ACKNOWLEDGED">Acknowledged</option>
                <option value="ACTION_IN_PROGRESS">Action In Progress</option>
                <option value="TERMINATED">Terminated</option>
              </select>
              <select
                aria-label="Filter directives by priority"
                value={priorityFilter}
                onChange={(e) => setPriorityFilter(e.target.value)}
                style={{
                  flex: 1,
                  padding: '6px 8px',
                  borderRadius: '6px',
                  border: '1px solid #cbd5e1',
                  fontSize: '12px',
                }}
              >
                <option value="">All Priorities</option>
                <option value="URGENT">Urgent</option>
                <option value="HIGH">High</option>
                <option value="NORMAL">Normal</option>
              </select>
            </div>
          </div>

          <div style={{ overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {isLoadingList ? (
              <div style={{ padding: '20px', textAlign: 'center', fontSize: '13px', color: '#64748b' }}>
                Loading VC directives...
              </div>
            ) : conversations.length === 0 ? (
              <div style={{ padding: '20px', textAlign: 'center', fontSize: '13px', color: '#64748b' }}>
                No VC directives have been addressed to your office yet.
              </div>
            ) : (
              conversations.map((conv) => {
                const isSelected = conv.id === selectedConversationId;
                return (
                  <button
                    key={conv.id}
                    type="button"
                    onClick={() => handleSelectConversation(conv.id)}
                    style={{
                      textAlign: 'left',
                      padding: '11px 12px',
                      borderRadius: '8px',
                      border: isSelected
                        ? '1.5px solid #0f2b48'
                        : '1px solid var(--vyasa-border, #e3dcd1)',
                      backgroundColor: isSelected ? '#eff5fa' : '#ffffff',
                      cursor: 'pointer',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '5px',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '6px' }}>
                      <span style={{ fontSize: '11px', fontWeight: 700, color: '#0f2b48' }}>
                        {conv.directive_code}
                      </span>
                      <div style={{ display: 'flex', gap: '4px', alignItems: 'center' }}>
                        <Badge variant={getDirectivePriorityVariant(conv.priority)} size="sm">
                          {conv.priority}
                        </Badge>
                        {conv.unread_count > 0 && (
                          <Badge variant="danger" size="sm">
                            {conv.unread_count}
                          </Badge>
                        )}
                      </div>
                    </div>
                    <div
                      style={{
                        fontSize: '13.5px',
                        fontWeight: 700,
                        color: '#1e293b',
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                        whiteSpace: 'nowrap',
                      }}
                    >
                      {conv.subject}
                    </div>
                    <div style={{ fontSize: '12px', color: '#475569' }}>
                      From: {conv.vc_name}
                    </div>
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        gap: '6px',
                        marginTop: '2px',
                      }}
                    >
                      <Badge variant={getDirectiveStatusVariant(conv.status)} size="sm">
                        {getDirectiveStatusLabel(conv.status)}
                      </Badge>
                      <span style={{ fontSize: '11px', color: '#64748b' }}>
                        {conv.last_message_at ? formatRelativeTimeIST(conv.last_message_at) : ''}
                      </span>
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </Card>

        <DirectiveThreadPane
          mode="authority"
          currentUserId={user?.id || ''}
          detail={selectedDetail}
          isLoading={isLoadingDetail}
          wsState={wsState}
          isSending={isSending}
          isUpdatingStatus={isUpdatingStatus}
          errorMessage={errorMessage}
          onSendMessage={handleSendMessage}
          onUpdateStatus={handleUpdateStatus}
          onDismissError={() => setErrorMessage(null)}
        />
      </div>
    </PageContainer>
  );
};
