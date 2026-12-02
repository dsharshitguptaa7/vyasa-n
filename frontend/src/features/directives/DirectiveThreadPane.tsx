import React, { useEffect, useRef, useState } from 'react';
import { AppIcon, Badge, Button, Card } from '@vyasa/ui';
import { formatDateTimeIST, formatTimeIST } from '@vyasa/ui';
import { vcDirectiveService } from '../../services/vcDirectiveService';
import type {
  VcDirectiveAttachment,
  VcDirectiveConversationDetail,
  VcDirectiveDeliveryStatus,
  VcDirectiveMessage,
} from '../../types/vcDirective';
import {
  DirectiveWsConnectionState,
  formatDirectiveCategoryLabel,
  getDirectivePriorityVariant,
  getDirectiveStatusLabel,
  getDirectiveStatusVariant,
} from './useDirectiveWebSocket';

interface DirectiveThreadPaneProps {
  mode: 'vc' | 'authority';
  currentUserId: string;
  detail: VcDirectiveConversationDetail | null;
  isLoading: boolean;
  wsState: DirectiveWsConnectionState;
  isSending: boolean;
  isUpdatingStatus?: boolean;
  errorMessage: string | null;
  onSendMessage: (text: string, files: File[]) => Promise<void>;
  onUpdateStatus?: (status: 'ACKNOWLEDGED' | 'ACTION_IN_PROGRESS') => Promise<void>;
  onOpenTerminateModal?: () => void;
  onDismissError?: () => void;
}

const ACCEPTED_FILE_TYPES = '.pdf,.docx,.pptx,.png,.jpg,.jpeg,.webp,.txt';

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function getReceiptLabel(status: VcDirectiveDeliveryStatus): string {
  switch (status) {
    case 'READ':
      return 'Read';
    case 'DELIVERED':
      return 'Delivered';
    default:
      return 'Sent';
  }
}

export const DirectiveThreadPane: React.FC<DirectiveThreadPaneProps> = ({
  mode,
  currentUserId,
  detail,
  isLoading,
  wsState,
  isSending,
  isUpdatingStatus = false,
  errorMessage,
  onSendMessage,
  onUpdateStatus,
  onOpenTerminateModal,
  onDismissError,
}) => {
  const [draftText, setDraftText] = useState('');
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);
  const feedEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setDraftText('');
    setSelectedFiles([]);
    setLocalError(null);
  }, [detail?.id]);

  useEffect(() => {
    feedEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [detail?.messages?.length]);

  if (isLoading) {
    return (
      <Card
        variant="scholarly"
        style={{ minHeight: '520px', display: 'flex', alignItems: 'center', justifyContent: 'center' }}
      >
        <div style={{ textAlign: 'center', color: 'var(--vyasa-text-secondary, #4b5565)' }}>
          Loading executive directive record...
        </div>
      </Card>
    );
  }

  if (!detail) {
    return (
      <Card
        variant="scholarly"
        style={{
          minHeight: '520px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          textAlign: 'center',
          padding: '32px',
        }}
      >
        <div style={{ maxWidth: '420px' }}>
          <AppIcon name="mail" size={32} color="var(--vyasa-primary, #0f2b48)" />
          <h3 style={{ marginTop: '12px', marginBottom: '6px', color: 'var(--vyasa-primary, #0f2b48)' }}>
            {mode === 'vc' ? 'Select an Executive Directive Thread' : 'Select a VC Directive'}
          </h3>
          <p style={{ fontSize: '13.5px', color: 'var(--vyasa-text-secondary, #4b5565)', lineHeight: 1.55 }}>
            {mode === 'vc'
              ? 'Choose a conversation on the left or initiate a new directive to any active institutional authority.'
              : 'Select any directive issued by the Office of the Vice Chancellor to read messages, download documents, and update status.'}
          </p>
        </div>
      </Card>
    );
  }

  const messages = detail.messages || [];
  const isTerminated = detail.is_terminated || detail.status === 'TERMINATED';

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const incoming = Array.from(e.target.files || []);
    if (incoming.length === 0) return;
    setSelectedFiles((prev) => [...prev, ...incoming].slice(0, 5));
    e.target.value = '';
  };

  const handleRemoveFile = (index: number) => {
    setSelectedFiles((prev) => prev.filter((_, idx) => idx !== index));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isTerminated || isSending) return;
    const trimmed = draftText.trim();
    if (!trimmed) {
      setLocalError('Please enter a message before sending.');
      return;
    }
    setLocalError(null);
    const filesToSend = [...selectedFiles];
    setDraftText('');
    setSelectedFiles([]);
    try {
      await onSendMessage(trimmed, filesToSend);
    } catch {
      setDraftText(trimmed);
      setSelectedFiles(filesToSend);
    }
  };

  const handleDownloadAttachment = async (att: VcDirectiveAttachment) => {
    try {
      setDownloadingId(att.id);
      setLocalError(null);
      await vcDirectiveService.downloadAttachment(att.id, att.original_filename, mode === 'vc');
    } catch (err: any) {
      setLocalError(err?.message || 'Unable to download attachment.');
    } finally {
      setDownloadingId(null);
    }
  };

  return (
    <Card
      variant="scholarly"
      style={{
        display: 'flex',
        flexDirection: 'column',
        minHeight: '560px',
        maxHeight: '78vh',
        padding: 0,
        overflow: 'hidden',
      }}
    >
      {/* Header */}
      <div
        style={{
          padding: '16px 20px',
          borderBottom: '1px solid var(--vyasa-border, #e3dcd1)',
          backgroundColor: '#faf8f4',
          display: 'flex',
          flexDirection: 'column',
          gap: '10px',
        }}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'flex-start',
            gap: '12px',
            flexWrap: 'wrap',
          }}
        >
          <div style={{ minWidth: 0, flex: 1 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', marginBottom: '4px' }}>
              <span
                style={{
                  fontSize: '11.5px',
                  fontWeight: 700,
                  color: 'var(--vyasa-primary, #0f2b48)',
                  letterSpacing: '0.04em',
                }}
              >
                {detail.directive_code}
              </span>
              <Badge variant={getDirectivePriorityVariant(detail.priority)} size="sm">
                {detail.priority}
              </Badge>
              <Badge variant={getDirectiveStatusVariant(detail.status)} size="sm">
                {getDirectiveStatusLabel(detail.status)}
              </Badge>
              <Badge variant="neutral" size="sm">
                {formatDirectiveCategoryLabel(detail.directive_category)}
              </Badge>
            </div>
            <h2
              style={{
                margin: 0,
                fontSize: '17px',
                fontWeight: 700,
                color: 'var(--vyasa-primary, #0f2b48)',
                lineHeight: 1.3,
              }}
            >
              {detail.subject}
            </h2>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexShrink: 0 }}>
            {!isTerminated && (
              <Badge
                variant={wsState === 'connected' ? 'success' : wsState === 'connecting' ? 'info' : 'warning'}
                size="sm"
              >
                {wsState === 'connected'
                  ? 'Live Sync'
                  : wsState === 'connecting'
                    ? 'Connecting...'
                    : 'REST Fallback'}
              </Badge>
            )}

            {mode === 'vc' && !isTerminated && onOpenTerminateModal && (
              <Button
                variant="outline"
                size="sm"
                onClick={onOpenTerminateModal}
                style={{
                  borderColor: '#b91c1c',
                  color: '#b91c1c',
                }}
              >
                Terminate Conversation
              </Button>
            )}
          </div>
        </div>

        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: '12px',
            flexWrap: 'wrap',
            fontSize: '12.5px',
            color: 'var(--vyasa-text-secondary, #4b5565)',
          }}
        >
          <div>
            {mode === 'vc' ? (
              <span>
                Addressed Authority: <strong>{detail.participant_name_snapshot}</strong> (
                {detail.participant_designation_snapshot || detail.participant_role_snapshot}
                {detail.participant_pillar_snapshot ? ` • ${detail.participant_pillar_snapshot}` : ''})
              </span>
            ) : (
              <span>
                Issued By: <strong>{detail.vc_name}</strong> (Office of the Vice Chancellor)
              </span>
            )}
          </div>

          {mode === 'authority' && !isTerminated && onUpdateStatus && (
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              {detail.status === 'ACTIVE' && (
                <Button
                  variant="teal"
                  size="sm"
                  isLoading={isUpdatingStatus}
                  onClick={() => onUpdateStatus('ACKNOWLEDGED')}
                >
                  Acknowledge Directive
                </Button>
              )}
              {(detail.status === 'ACTIVE' || detail.status === 'ACKNOWLEDGED') && (
                <Button
                  variant="saffron"
                  size="sm"
                  isLoading={isUpdatingStatus}
                  onClick={() => onUpdateStatus('ACTION_IN_PROGRESS')}
                >
                  Mark Action in Progress
                </Button>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Terminated Read-Only Notice */}
      {isTerminated && (
        <div
          data-testid="directive-terminated-banner"
          style={{
            padding: '10px 20px',
            backgroundColor: '#f1f5f9',
            borderBottom: '1px solid #cbd5e1',
            display: 'flex',
            alignItems: 'center',
            gap: '10px',
            fontSize: '12.5px',
            color: '#334155',
          }}
        >
          <AppIcon name="shield" size={16} color="#475569" />
          <div>
            <strong>Conversation Terminated by Vice Chancellor</strong>
            {detail.terminated_at ? ` on ${formatDateTimeIST(detail.terminated_at)}` : ''}. This record
            is preserved in read-only historical mode.
            {detail.termination_reason ? ` Reason: ${detail.termination_reason}` : ''}
          </div>
        </div>
      )}

      {/* Error Banner */}
      {(errorMessage || localError) && (
        <div
          role="alert"
          style={{
            padding: '10px 20px',
            backgroundColor: '#fef2f2',
            borderBottom: '1px solid #fecaca',
            color: '#991b1b',
            fontSize: '12.5px',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: '10px',
          }}
        >
          <span>{localError || errorMessage}</span>
          <button
            type="button"
            onClick={() => {
              setLocalError(null);
              onDismissError?.();
            }}
            style={{
              background: 'transparent',
              border: 'none',
              color: '#991b1b',
              cursor: 'pointer',
              fontWeight: 700,
            }}
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Message Feed */}
      <div
        data-testid="directive-message-feed"
        style={{
          flex: 1,
          overflowY: 'auto',
          padding: '18px 20px',
          display: 'flex',
          flexDirection: 'column',
          gap: '12px',
          backgroundColor: '#fdfcf9',
        }}
      >
        {messages.map((msg: VcDirectiveMessage) => {
          const isSystem =
            msg.message_type === 'STATUS_UPDATE' || msg.message_type === 'SYSTEM_TERMINATION';
          if (isSystem) {
            return (
              <div
                key={msg.id}
                style={{
                  alignSelf: 'center',
                  maxWidth: '88%',
                  padding: '7px 14px',
                  borderRadius: '9999px',
                  backgroundColor:
                    msg.message_type === 'SYSTEM_TERMINATION' ? '#fee2e2' : '#eef2f7',
                  color: msg.message_type === 'SYSTEM_TERMINATION' ? '#991b1b' : '#334155',
                  fontSize: '12px',
                  fontWeight: 600,
                  textAlign: 'center',
                }}
              >
                {msg.message_text} • {formatTimeIST(msg.created_at)}
              </div>
            );
          }

          const isMine = msg.sender_user_id === currentUserId;
          const isOfficialDirective = msg.message_type === 'DIRECTIVE';

          return (
            <div
              key={msg.id}
              style={{
                alignSelf: isMine ? 'flex-end' : 'flex-start',
                maxWidth: '78%',
                minWidth: '240px',
                display: 'flex',
                flexDirection: 'column',
                gap: '6px',
                padding: '12px 14px',
                borderRadius: '10px',
                backgroundColor: isMine ? '#0f2b48' : '#ffffff',
                color: isMine ? '#ffffff' : '#1e293b',
                border: isOfficialDirective
                  ? '1.5px solid #c85602'
                  : isMine
                    ? '1px solid #0f2b48'
                    : '1px solid var(--vyasa-border, #e3dcd1)',
                boxShadow: '0 1px 2px rgba(15, 43, 72, 0.05)',
              }}
            >
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  gap: '10px',
                  fontSize: '11px',
                  opacity: isMine ? 0.9 : 0.78,
                }}
              >
                <span style={{ fontWeight: 700 }}>
                  {msg.sender_name_snapshot}
                  {isOfficialDirective ? ' • FORMAL DIRECTIVE' : ''}
                </span>
                <span>{formatDateTimeIST(msg.created_at)}</span>
              </div>

              <div
                style={{
                  whiteSpace: 'pre-wrap',
                  lineHeight: 1.5,
                  fontSize: '13.5px',
                  wordBreak: 'break-word',
                }}
              >
                {msg.message_text}
              </div>

              {msg.attachments && msg.attachments.length > 0 && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', marginTop: '4px' }}>
                  {msg.attachments.map((att) => (
                    <button
                      key={att.id}
                      type="button"
                      disabled={downloadingId === att.id}
                      onClick={() => handleDownloadAttachment(att)}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        gap: '8px',
                        padding: '7px 10px',
                        borderRadius: '6px',
                        backgroundColor: isMine ? 'rgba(255,255,255,0.12)' : '#f8fafc',
                        border: isMine ? '1px solid rgba(255,255,255,0.22)' : '1px solid #cbd5e1',
                        color: isMine ? '#ffffff' : '#0f2b48',
                        fontSize: '12px',
                        cursor: 'pointer',
                        textAlign: 'left',
                      }}
                    >
                      <span style={{ display: 'flex', alignItems: 'center', gap: '6px', minWidth: 0 }}>
                        <AppIcon name="file-text" size={14} color={isMine ? '#ffffff' : '#0f2b48'} />
                        <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                          {att.original_filename}
                        </span>
                      </span>
                      <span style={{ fontSize: '11px', opacity: 0.85, flexShrink: 0 }}>
                        {downloadingId === att.id ? 'Downloading...' : formatFileSize(att.file_size_bytes)}
                      </span>
                    </button>
                  ))}
                </div>
              )}

              {isMine && (
                <div
                  data-testid={`receipt-${msg.id}`}
                  style={{
                    alignSelf: 'flex-end',
                    fontSize: '10.5px',
                    opacity: 0.85,
                    fontWeight: 600,
                  }}
                >
                  {getReceiptLabel(msg.delivery_status)}
                  {msg.read_at ? ` • ${formatTimeIST(msg.read_at)}` : ''}
                </div>
              )}
            </div>
          );
        })}
        <div ref={feedEndRef} />
      </div>

      {/* Composer */}
      {!isTerminated && (
        <form
          onSubmit={handleSubmit}
          style={{
            padding: '12px 16px',
            borderTop: '1px solid var(--vyasa-border, #e3dcd1)',
            backgroundColor: '#ffffff',
            display: 'flex',
            flexDirection: 'column',
            gap: '8px',
          }}
        >
          {selectedFiles.length > 0 && (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
              {selectedFiles.map((file, idx) => (
                <span
                  key={`${file.name}-${idx}`}
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '6px',
                    padding: '4px 8px',
                    backgroundColor: '#eff5fa',
                    border: '1px solid #cadbef',
                    borderRadius: '6px',
                    fontSize: '12px',
                    color: '#0f2b48',
                  }}
                >
                  <span>
                    {file.name} ({formatFileSize(file.size)})
                  </span>
                  <button
                    type="button"
                    aria-label={`Remove ${file.name}`}
                    onClick={() => handleRemoveFile(idx)}
                    style={{
                      background: 'transparent',
                      border: 'none',
                      cursor: 'pointer',
                      fontWeight: 700,
                      color: '#b91c1c',
                    }}
                  >
                    &times;
                  </button>
                </span>
              ))}
            </div>
          )}

          <div style={{ display: 'flex', gap: '10px', alignItems: 'flex-end' }}>
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept={ACCEPTED_FILE_TYPES}
              onChange={handleFileChange}
              style={{ display: 'none' }}
            />
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => fileInputRef.current?.click()}
              title="Attach supporting document (PDF, DOCX, PPTX, images)"
            >
              Attach
            </Button>

            <textarea
              value={draftText}
              onChange={(e) => setDraftText(e.target.value)}
              placeholder={
                mode === 'vc'
                  ? 'Write a follow-up directive or instruction...'
                  : 'Write an official update or response to the Vice Chancellor...'
              }
              rows={2}
              style={{
                flex: 1,
                padding: '9px 12px',
                borderRadius: '8px',
                border: '1px solid var(--vyasa-border, #cbd5e1)',
                fontSize: '13.5px',
                fontFamily: 'inherit',
                resize: 'vertical',
                minHeight: '42px',
              }}
            />

            <Button type="submit" variant="primary" size="md" isLoading={isSending} disabled={!draftText.trim()}>
              Send
            </Button>
          </div>
        </form>
      )}
    </Card>
  );
};
