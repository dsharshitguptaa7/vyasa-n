import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Badge, Button, Card, Modal, PageContainer } from '@vyasa/ui';
import { formatRelativeTimeIST } from '@vyasa/ui';
import { useAuth } from '../../../context/AuthContext';
import { vcDirectiveService } from '../../../services/vcDirectiveService';
import type {
  EligibleAuthorityItem,
  VcDirectiveCategory,
  VcDirectiveConversationDetail,
  VcDirectiveConversationSummary,
  VcDirectiveMessage,
  VcDirectivePriority,
  VcDirectiveStatus,
} from '../../../types/vcDirective';
import { DirectiveThreadPane } from '../../directives/DirectiveThreadPane';
import {
  formatDirectiveCategoryLabel,
  getDirectivePriorityVariant,
  getDirectiveStatusLabel,
  getDirectiveStatusVariant,
  useDirectiveWebSocket,
} from '../../directives/useDirectiveWebSocket';

const CATEGORY_OPTIONS: VcDirectiveCategory[] = [
  'GENERAL_DIRECTIVE',
  'REVIEW_REQUEST',
  'POLICY_COMPLIANCE',
  'URGENT_CLARIFICATION',
  'PERFORMANCE_REVIEW',
];

const PRIORITY_OPTIONS: VcDirectivePriority[] = ['NORMAL', 'HIGH', 'URGENT'];

export const VcDirectivesPage: React.FC = () => {
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();

  const [leftTab, setLeftTab] = useState<'conversations' | 'authorities'>('conversations');
  const [conversations, setConversations] = useState<VcDirectiveConversationSummary[]>([]);
  const [authorities, setAuthorities] = useState<EligibleAuthorityItem[]>([]);
  const [selectedConversationId, setSelectedConversationId] = useState<string | null>(
    searchParams.get('conversation')
  );
  const [selectedDetail, setSelectedDetail] = useState<VcDirectiveConversationDetail | null>(null);

  const [convSearch, setConvSearch] = useState('');
  const [convStatusFilter, setConvStatusFilter] = useState('');
  const [convPriorityFilter, setConvPriorityFilter] = useState('');

  const [authSearch, setAuthSearch] = useState('');
  const [authPillarFilter, setAuthPillarFilter] = useState('');
  const [authRoleFilter, setAuthRoleFilter] = useState('');

  const [isLoadingList, setIsLoadingList] = useState(true);
  const [isLoadingDetail, setIsLoadingDetail] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [isCreating, setIsCreating] = useState(false);
  const [isTerminating, setIsTerminating] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // New directive modal state
  const [isNewModalOpen, setIsNewModalOpen] = useState(false);
  const [newParticipantId, setNewParticipantId] = useState('');
  const [newSubject, setNewSubject] = useState('');
  const [newCategory, setNewCategory] = useState<VcDirectiveCategory>('GENERAL_DIRECTIVE');
  const [newPriority, setNewPriority] = useState<VcDirectivePriority>('HIGH');
  const [newInitialMessage, setNewInitialMessage] = useState('');
  const [newFiles, setNewFiles] = useState<File[]>([]);
  const [modalError, setModalError] = useState<string | null>(null);

  // Terminate modal state
  const [isTerminateModalOpen, setIsTerminateModalOpen] = useState(false);
  const [terminateReason, setTerminateReason] = useState('');

  const loadConversations = useCallback(async () => {
    try {
      setIsLoadingList(true);
      const res = await vcDirectiveService.listVcConversations({
        search: convSearch,
        status: convStatusFilter,
        priority: convPriorityFilter,
      });
      const list = res.conversations || [];
      setConversations(list);
      if (!selectedConversationId && list.length > 0) {
        setSelectedConversationId(list[0].id);
      }
    } catch (err: any) {
      setErrorMessage(err?.message || 'Unable to load VC directive conversations.');
    } finally {
      setIsLoadingList(false);
    }
  }, [convSearch, convStatusFilter, convPriorityFilter, selectedConversationId]);

  const loadAuthorities = useCallback(async () => {
    try {
      const res = await vcDirectiveService.listEligibleAuthorities({
        search: authSearch,
        pillar: authPillarFilter,
        role: authRoleFilter,
      });
      setAuthorities(res.authorities || []);
    } catch (err: any) {
      setErrorMessage(err?.message || 'Unable to load eligible authorities.');
    }
  }, [authSearch, authPillarFilter, authRoleFilter]);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  useEffect(() => {
    loadAuthorities();
  }, [loadAuthorities]);

  const loadDetail = useCallback(async (conversationId: string) => {
    try {
      setIsLoadingDetail(true);
      setErrorMessage(null);
      const detail = await vcDirectiveService.getVcConversationDetail(conversationId);
      setSelectedDetail(detail);
      setConversations((prev) =>
        prev.map((item) => (item.id === detail.id ? { ...item, ...detail, unread_count: 0 } : item))
      );
      vcDirectiveService.emitUnreadChanged();
    } catch (err: any) {
      setErrorMessage(err?.message || 'Unable to load conversation details.');
    } finally {
      setIsLoadingDetail(false);
    }
  }, []);

  useEffect(() => {
    if (selectedConversationId) {
      loadDetail(selectedConversationId);
    } else {
      setSelectedDetail(null);
    }
  }, [selectedConversationId, loadDetail]);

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
    asVc: true,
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
      typeof crypto !== 'undefined' && crypto.randomUUID ? crypto.randomUUID() : `vc-${Date.now()}`;

    try {
      if (files.length === 0 && wsState === 'connected' && sendWsMessage(text, clientMsgId)) {
        return;
      }
      const created = await vcDirectiveService.sendVcMessage(selectedDetail.id, {
        message_text: text,
        client_msg_id: clientMsgId,
        files,
      });
      handleWsMessageReceived(created);
    } catch (err: any) {
      setErrorMessage(err?.message || 'Failed to send message.');
      throw err;
    } finally {
      setIsSending(false);
    }
  };

  const recipientOptions = useMemo(() => {
    const byUserId = new Map<string, EligibleAuthorityItem>();
    for (const item of authorities) {
      if (!item.user_id) continue;
      if (!byUserId.has(item.user_id)) {
        byUserId.set(item.user_id, item);
      }
    }
    return Array.from(byUserId.values()).sort((a, b) =>
      a.name.localeCompare(b.name, undefined, { sensitivity: 'base' })
    );
  }, [authorities]);

  const openNewDirectiveForAuthority = (authorityId?: string) => {
    setNewParticipantId(authorityId || recipientOptions[0]?.user_id || '');
    setNewSubject('');
    setNewCategory('GENERAL_DIRECTIVE');
    setNewPriority('HIGH');
    setNewInitialMessage('');
    setNewFiles([]);
    setModalError(null);
    setIsNewModalOpen(true);
  };

  const handleCreateDirective = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newParticipantId) {
      setModalError('Please select a target institutional authority.');
      return;
    }
    if (!newSubject.trim() || newSubject.trim().length < 3) {
      setModalError('Subject is mandatory (minimum 3 characters).');
      return;
    }
    if (!newInitialMessage.trim()) {
      setModalError('Initial formal directive message is required.');
      return;
    }

    try {
      setIsCreating(true);
      setModalError(null);
      const created = await vcDirectiveService.createConversation({
        participant_user_id: newParticipantId,
        subject: newSubject.trim(),
        directive_category: newCategory,
        priority: newPriority,
        initial_message: newInitialMessage.trim(),
        files: newFiles,
      });
      setIsNewModalOpen(false);
      setLeftTab('conversations');
      setConversations((prev) => [created, ...prev]);
      setSelectedConversationId(created.id);
      setSelectedDetail(created);
      setSearchParams({ conversation: created.id });
    } catch (err: any) {
      setModalError(err?.message || 'Unable to issue executive directive.');
    } finally {
      setIsCreating(false);
    }
  };

  const handleTerminateConversation = async () => {
    if (!selectedDetail?.id) return;
    try {
      setIsTerminating(true);
      const updatedSummary = await vcDirectiveService.terminateConversation(
        selectedDetail.id,
        terminateReason
      );
      setIsTerminateModalOpen(false);
      setTerminateReason('');
      await loadDetail(updatedSummary.id);
      await loadConversations();
    } catch (err: any) {
      setErrorMessage(err?.message || 'Failed to terminate conversation.');
    } finally {
      setIsTerminating(false);
    }
  };

  const uniquePillars = useMemo(() => {
    const values = new Set<string>();
    authorities.forEach((a) => {
      if (a.pillar) values.add(a.pillar);
    });
    return Array.from(values).sort();
  }, [authorities]);

  const uniqueRoles = useMemo(() => {
    const values = new Set<string>();
    authorities.forEach((a) => {
      if (a.role) values.add(a.role);
    });
    return Array.from(values).sort();
  }, [authorities]);

  return (
    <PageContainer style={{ paddingTop: '20px', paddingBottom: '28px' }}>
      {/* Top Executive Header */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: '16px',
          flexWrap: 'wrap',
          marginBottom: '18px',
        }}
      >
        <div>
          <div style={{ fontSize: '11.5px', fontWeight: 700, color: '#c85602', letterSpacing: '0.06em' }}>
            OFFICE OF THE VICE CHANCELLOR • REAL-TIME DIRECTIVES
          </div>
          <h1 style={{ margin: '2px 0 4px', fontSize: '24px', color: 'var(--vyasa-primary, #0f2b48)' }}>
            VC Directives &amp; Communications
          </h1>
          <p style={{ margin: 0, fontSize: '13.5px', color: 'var(--vyasa-text-secondary, #4b5565)' }}>
            Issue formal institutional directives, coordinate with authorities in real time, and preserve official records.
          </p>
        </div>

        <Button variant="saffron" size="md" onClick={() => openNewDirectiveForAuthority()}>
          + Issue New Directive
        </Button>
      </div>

      {/* Main Split-Pane Workspace */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'minmax(310px, 370px) minmax(0, 1fr)',
          gap: '18px',
          alignItems: 'start',
        }}
      >
        {/* Left Pane: Conversations + Authorities Switcher */}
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
          <div style={{ display: 'flex', gap: '6px' }}>
            <Button
              variant={leftTab === 'conversations' ? 'primary' : 'outline'}
              size="sm"
              style={{ flex: 1 }}
              onClick={() => setLeftTab('conversations')}
            >
              Directives ({conversations.length})
            </Button>
            <Button
              variant={leftTab === 'authorities' ? 'primary' : 'outline'}
              size="sm"
              style={{ flex: 1 }}
              onClick={() => setLeftTab('authorities')}
            >
              Authorities ({authorities.length})
            </Button>
          </div>

          {leftTab === 'conversations' ? (
            <>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                <input
                  type="search"
                  aria-label="Search directives"
                  value={convSearch}
                  onChange={(e) => setConvSearch(e.target.value)}
                  placeholder="Search subject, authority, reference..."
                  style={{
                    padding: '8px 10px',
                    borderRadius: '7px',
                    border: '1px solid #cbd5e1',
                    fontSize: '13px',
                  }}
                />
                <div style={{ display: 'flex', gap: '6px' }}>
                  <select
                    aria-label="Filter by status"
                    value={convStatusFilter}
                    onChange={(e) => setConvStatusFilter(e.target.value)}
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
                    aria-label="Filter by priority"
                    value={convPriorityFilter}
                    onChange={(e) => setConvPriorityFilter(e.target.value)}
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
                    Loading directive threads...
                  </div>
                ) : conversations.length === 0 ? (
                  <div style={{ padding: '20px', textAlign: 'center', fontSize: '13px', color: '#64748b' }}>
                    No directive conversations match the current filters.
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
                          To: {conv.participant_name_snapshot} (
                          {conv.participant_designation_snapshot || conv.participant_role_snapshot})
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
            </>
          ) : (
            <>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                <input
                  type="search"
                  aria-label="Search institutional authorities"
                  value={authSearch}
                  onChange={(e) => setAuthSearch(e.target.value)}
                  placeholder="Search by name, designation, email..."
                  style={{
                    padding: '8px 10px',
                    borderRadius: '7px',
                    border: '1px solid #cbd5e1',
                    fontSize: '13px',
                  }}
                />
                <div style={{ display: 'flex', gap: '6px' }}>
                  <select
                    aria-label="Filter authority by pillar"
                    value={authPillarFilter}
                    onChange={(e) => setAuthPillarFilter(e.target.value)}
                    style={{
                      flex: 1,
                      padding: '6px 8px',
                      borderRadius: '6px',
                      border: '1px solid #cbd5e1',
                      fontSize: '12px',
                    }}
                  >
                    <option value="">All Pillars</option>
                    {uniquePillars.map((pillar) => (
                      <option key={pillar} value={pillar}>
                        {pillar}
                      </option>
                    ))}
                  </select>
                  <select
                    aria-label="Filter authority by role"
                    value={authRoleFilter}
                    onChange={(e) => setAuthRoleFilter(e.target.value)}
                    style={{
                      flex: 1,
                      padding: '6px 8px',
                      borderRadius: '6px',
                      border: '1px solid #cbd5e1',
                      fontSize: '12px',
                    }}
                  >
                    <option value="">All Roles</option>
                    {uniqueRoles.map((role) => (
                      <option key={role} value={role}>
                        {role}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div style={{ overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '8px' }}>
                {authorities.length === 0 ? (
                  <div style={{ padding: '20px', textAlign: 'center', fontSize: '13px', color: '#64748b' }}>
                    No eligible active institutional authorities found.
                  </div>
                ) : (
                  authorities.map((authItem) => (
                    <div
                      key={authItem.user_id}
                      style={{
                        padding: '10px 12px',
                        borderRadius: '8px',
                        border: '1px solid var(--vyasa-border, #e3dcd1)',
                        backgroundColor: '#ffffff',
                        display: 'flex',
                        flexDirection: 'column',
                        gap: '6px',
                      }}
                    >
                      <div style={{ fontWeight: 700, fontSize: '13.5px', color: '#0f2b48' }}>
                        {authItem.name}
                      </div>
                      <div style={{ fontSize: '12px', color: '#475569' }}>
                        {authItem.designation || authItem.role_label}
                        {authItem.pillar ? ` • ${authItem.pillar}` : ''}
                      </div>
                      <div style={{ fontSize: '11.5px', color: '#64748b' }}>{authItem.email}</div>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '2px' }}>
                        <Badge variant="primary" size="sm">
                          {authItem.role_label}
                        </Badge>
                        <Button
                          variant="saffron"
                          size="sm"
                          onClick={() => openNewDirectiveForAuthority(authItem.user_id)}
                        >
                          Issue Directive
                        </Button>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </>
          )}
        </Card>

        {/* Right Pane: Conversation Detail & Live Messaging */}
        <DirectiveThreadPane
          mode="vc"
          currentUserId={user?.id || ''}
          detail={selectedDetail}
          isLoading={isLoadingDetail}
          wsState={wsState}
          isSending={isSending}
          errorMessage={errorMessage}
          onSendMessage={handleSendMessage}
          onOpenTerminateModal={() => {
            setTerminateReason('');
            setIsTerminateModalOpen(true);
          }}
          onDismissError={() => setErrorMessage(null)}
        />
      </div>

      {/* Issue New Directive Modal */}
      <Modal
        isOpen={isNewModalOpen}
        onClose={() => setIsNewModalOpen(false)}
        title="Issue New Executive Directive"
        footer={
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
            <Button variant="outline" size="sm" onClick={() => setIsNewModalOpen(false)}>
              Cancel
            </Button>
            <Button variant="primary" size="sm" isLoading={isCreating} onClick={handleCreateDirective}>
              Send Formal Directive
            </Button>
          </div>
        }
      >
        <form onSubmit={handleCreateDirective} style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          {modalError && (
            <div
              role="alert"
              style={{
                padding: '9px 12px',
                borderRadius: '6px',
                backgroundColor: '#fef2f2',
                border: '1px solid #fecaca',
                color: '#991b1b',
                fontSize: '12.5px',
              }}
            >
              {modalError}
            </div>
          )}

          <div>
            <label style={{ display: 'block', fontSize: '12.5px', fontWeight: 600, marginBottom: '4px' }}>
              Target Institutional Authority *
            </label>
            <select
              aria-label="Target Institutional Authority"
              value={newParticipantId}
              onChange={(e) => setNewParticipantId(e.target.value)}
              style={{
                width: '100%',
                padding: '8px 10px',
                borderRadius: '7px',
                border: '1px solid #cbd5e1',
                fontSize: '13px',
              }}
              required
            >
              <option value="">-- Select Authority --</option>
              {recipientOptions.map((authItem) => (
                <option key={authItem.user_id} value={authItem.user_id}>
                  {authItem.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label style={{ display: 'block', fontSize: '12.5px', fontWeight: 600, marginBottom: '4px' }}>
              Directive Subject *
            </label>
            <input
              type="text"
              aria-label="Directive Subject"
              value={newSubject}
              onChange={(e) => setNewSubject(e.target.value)}
              placeholder="e.g., Quarterly Doctoral Review & Compliance Directive"
              style={{
                width: '100%',
                padding: '8px 10px',
                borderRadius: '7px',
                border: '1px solid #cbd5e1',
                fontSize: '13px',
                boxSizing: 'border-box',
              }}
              required
            />
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px' }}>
            <div>
              <label style={{ display: 'block', fontSize: '12.5px', fontWeight: 600, marginBottom: '4px' }}>
                Directive Category
              </label>
              <select
                aria-label="Directive Category"
                value={newCategory}
                onChange={(e) => setNewCategory(e.target.value as VcDirectiveCategory)}
                style={{
                  width: '100%',
                  padding: '8px 10px',
                  borderRadius: '7px',
                  border: '1px solid #cbd5e1',
                  fontSize: '13px',
                }}
              >
                {CATEGORY_OPTIONS.map((cat) => (
                  <option key={cat} value={cat}>
                    {formatDirectiveCategoryLabel(cat)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '12.5px', fontWeight: 600, marginBottom: '4px' }}>
                Priority
              </label>
              <select
                aria-label="Priority"
                value={newPriority}
                onChange={(e) => setNewPriority(e.target.value as VcDirectivePriority)}
                style={{
                  width: '100%',
                  padding: '8px 10px',
                  borderRadius: '7px',
                  border: '1px solid #cbd5e1',
                  fontSize: '13px',
                }}
              >
                {PRIORITY_OPTIONS.map((prio) => (
                  <option key={prio} value={prio}>
                    {prio}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label style={{ display: 'block', fontSize: '12.5px', fontWeight: 600, marginBottom: '4px' }}>
              Formal Directive Message *
            </label>
            <textarea
              aria-label="Formal Directive Message"
              rows={4}
              value={newInitialMessage}
              onChange={(e) => setNewInitialMessage(e.target.value)}
              placeholder="Enter clear instructions, timelines, and expected deliverables..."
              style={{
                width: '100%',
                padding: '8px 10px',
                borderRadius: '7px',
                border: '1px solid #cbd5e1',
                fontSize: '13px',
                fontFamily: 'inherit',
                boxSizing: 'border-box',
              }}
              required
            />
          </div>

          <div>
            <label style={{ display: 'block', fontSize: '12.5px', fontWeight: 600, marginBottom: '4px' }}>
              Supporting Documents (Optional, PDF / DOCX / PPTX / Images)
            </label>
            <input
              type="file"
              multiple
              accept=".pdf,.docx,.pptx,.png,.jpg,.jpeg,.webp,.txt"
              onChange={(e) => setNewFiles(Array.from(e.target.files || []).slice(0, 5))}
              style={{ fontSize: '12.5px' }}
            />
            {newFiles.length > 0 && (
              <div style={{ marginTop: '6px', fontSize: '12px', color: '#475569' }}>
                Attached: {newFiles.map((f) => f.name).join(', ')}
              </div>
            )}
          </div>
        </form>
      </Modal>

      {/* VC Terminate Conversation Modal */}
      <Modal
        isOpen={isTerminateModalOpen}
        onClose={() => setIsTerminateModalOpen(false)}
        title="Terminate Directive Conversation"
        footer={
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
            <Button variant="outline" size="sm" onClick={() => setIsTerminateModalOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              size="sm"
              isLoading={isTerminating}
              onClick={handleTerminateConversation}
              style={{ backgroundColor: '#b91c1c', borderColor: '#b91c1c' }}
            >
              Confirm Termination
            </Button>
          </div>
        }
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px', fontSize: '13.5px' }}>
          <p style={{ margin: 0, lineHeight: 1.55, color: '#334155' }}>
            Terminating this conversation switches it into permanent{' '}
            <strong>read-only historical mode</strong> for both you and the authority. All messages,
            delivery/read timestamps, and documents remain preserved.
          </p>
          <div>
            <label style={{ display: 'block', fontSize: '12.5px', fontWeight: 600, marginBottom: '4px' }}>
              Archival / Termination Note (Optional)
            </label>
            <textarea
              rows={3}
              value={terminateReason}
              onChange={(e) => setTerminateReason(e.target.value)}
              placeholder="e.g., Directive fulfilled and compliance verified."
              style={{
                width: '100%',
                padding: '8px 10px',
                borderRadius: '7px',
                border: '1px solid #cbd5e1',
                fontSize: '13px',
                fontFamily: 'inherit',
                boxSizing: 'border-box',
              }}
            />
          </div>
        </div>
      </Modal>
    </PageContainer>
  );
};
