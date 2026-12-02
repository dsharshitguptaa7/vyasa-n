import { useCallback, useEffect, useRef, useState } from 'react';
import { vcDirectiveService } from '../../services/vcDirectiveService';
import type {
  VcDirectiveMessage,
  VcDirectivePriority,
  VcDirectiveStatus,
} from '../../types/vcDirective';

export type DirectiveWsConnectionState = 'idle' | 'connecting' | 'connected' | 'disconnected';

interface UseDirectiveWebSocketOptions {
  conversationId?: string | null;
  isTerminated?: boolean;
  asVc?: boolean;
  onMessageReceived: (message: VcDirectiveMessage) => void;
  onDeliveryReceipt?: (payload: {
    conversation_id: string;
    message_ids: string[];
    delivered_at?: string | null;
  }) => void;
  onReadReceipt?: (payload: {
    conversation_id: string;
    message_ids: string[];
    read_at?: string | null;
  }) => void;
  onStatusUpdated?: (payload: {
    conversation_id: string;
    status: VcDirectiveStatus;
    message?: VcDirectiveMessage;
  }) => void;
  onTerminated?: (payload: {
    conversation_id: string;
    status: VcDirectiveStatus;
    is_terminated: boolean;
    terminated_at?: string | null;
    termination_reason?: string | null;
    system_message?: VcDirectiveMessage;
  }) => void;
  onSocketError?: (errorMessage: string) => void;
}

const NON_RETRYABLE_CLOSE_CODES = new Set([1008, 4401, 4403, 4404, 4409]);

export function useDirectiveWebSocket({
  conversationId,
  isTerminated = false,
  asVc = false,
  onMessageReceived,
  onDeliveryReceipt,
  onReadReceipt,
  onStatusUpdated,
  onTerminated,
  onSocketError,
}: UseDirectiveWebSocketOptions) {
  const [wsState, setWsState] = useState<DirectiveWsConnectionState>('idle');
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const reconnectAttemptsRef = useRef<number>(0);

  const callbacksRef = useRef({
    onMessageReceived,
    onDeliveryReceipt,
    onReadReceipt,
    onStatusUpdated,
    onTerminated,
    onSocketError,
  });

  useEffect(() => {
    callbacksRef.current = {
      onMessageReceived,
      onDeliveryReceipt,
      onReadReceipt,
      onStatusUpdated,
      onTerminated,
      onSocketError,
    };
  }, [
    onMessageReceived,
    onDeliveryReceipt,
    onReadReceipt,
    onStatusUpdated,
    onTerminated,
    onSocketError,
  ]);

  useEffect(() => {
    if (!conversationId || isTerminated || typeof WebSocket === 'undefined') {
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
      setWsState('idle');
      return;
    }

    let isMounted = true;
    reconnectAttemptsRef.current = 0;

    const connect = async () => {
      if (!isMounted) return;
      try {
        setWsState('connecting');
        const ticket = await vcDirectiveService.getWsTicket(conversationId, asVc);
        if (!isMounted) return;

        const wsUrl = vcDirectiveService.getConversationWsUrl(conversationId, ticket);
        const ws = new WebSocket(wsUrl);
        wsRef.current = ws;

        ws.onopen = () => {
          if (!isMounted) {
            ws.close();
            return;
          }
          setWsState('connected');
          reconnectAttemptsRef.current = 0;
        };

        ws.onmessage = (event) => {
          if (!isMounted) return;
          try {
            const frame = JSON.parse(event.data);
            const eventType = frame?.type;
            if (eventType === 'directive_message' && frame.payload) {
              callbacksRef.current.onMessageReceived(frame.payload as VcDirectiveMessage);
            } else if (eventType === 'delivery_receipt') {
              callbacksRef.current.onDeliveryReceipt?.({
                conversation_id: frame.conversation_id,
                message_ids: frame.message_ids || [],
                delivered_at: frame.delivered_at,
              });
            } else if (eventType === 'read_receipt') {
              callbacksRef.current.onReadReceipt?.({
                conversation_id: frame.conversation_id,
                message_ids: frame.message_ids || [],
                read_at: frame.read_at,
              });
            } else if (eventType === 'directive_status_updated') {
              callbacksRef.current.onStatusUpdated?.({
                conversation_id: frame.conversation_id,
                status: frame.status as VcDirectiveStatus,
                message: frame.message as VcDirectiveMessage | undefined,
              });
            } else if (eventType === 'conversation_terminated') {
              callbacksRef.current.onTerminated?.({
                conversation_id: frame.conversation_id,
                status: (frame.status || 'TERMINATED') as VcDirectiveStatus,
                is_terminated: Boolean(frame.is_terminated ?? true),
                terminated_at: frame.terminated_at,
                termination_reason: frame.termination_reason,
                system_message: frame.system_message as VcDirectiveMessage | undefined,
              });
            } else if (eventType === 'error' && (frame.detail || frame.message)) {
              callbacksRef.current.onSocketError?.(String(frame.detail || frame.message));
            }
          } catch {
            // Ignore malformed socket frames
          }
        };

        ws.onclose = (closeEvent) => {
          if (!isMounted) return;
          if (wsRef.current === ws) {
            wsRef.current = null;
          }
          setWsState('disconnected');
          if (NON_RETRYABLE_CLOSE_CODES.has(closeEvent.code) || isTerminated) {
            return;
          }
          const attempts = reconnectAttemptsRef.current;
          const delay = Math.min(2000 * Math.pow(1.5, attempts), 30000);
          reconnectAttemptsRef.current += 1;
          reconnectTimerRef.current = setTimeout(connect, delay);
        };

        ws.onerror = () => {
          if (!isMounted) return;
          setWsState('disconnected');
        };
      } catch {
        if (!isMounted) return;
        setWsState('disconnected');
        const attempts = reconnectAttemptsRef.current;
        const delay = Math.min(2500 * Math.pow(1.5, attempts), 30000);
        reconnectAttemptsRef.current += 1;
        reconnectTimerRef.current = setTimeout(connect, delay);
      }
    };

    connect();

    return () => {
      isMounted = false;
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
        reconnectTimerRef.current = null;
      }
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [conversationId, isTerminated, asVc]);

  const sendWsMessage = useCallback(
    (messageText: string, clientMsgId: string): boolean => {
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        wsRef.current.send(
          JSON.stringify({
            action: 'send_message',
            message_text: messageText,
            client_msg_id: clientMsgId,
          })
        );
        return true;
      }
      return false;
    },
    []
  );

  const sendMarkRead = useCallback(() => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ action: 'mark_read' }));
    }
  }, []);

  return {
    wsState,
    sendWsMessage,
    sendMarkRead,
  };
}

export function getDirectiveStatusVariant(
  status: VcDirectiveStatus
): 'primary' | 'teal' | 'saffron' | 'neutral' | 'warning' | 'success' | 'danger' | 'info' {
  switch (status) {
    case 'ACTIVE':
      return 'primary';
    case 'ACKNOWLEDGED':
      return 'info';
    case 'ACTION_IN_PROGRESS':
      return 'saffron';
    case 'TERMINATED':
      return 'neutral';
    default:
      return 'neutral';
  }
}

export function getDirectiveStatusLabel(status: VcDirectiveStatus): string {
  switch (status) {
    case 'ACTIVE':
      return 'Active';
    case 'ACKNOWLEDGED':
      return 'Acknowledged';
    case 'ACTION_IN_PROGRESS':
      return 'Action In Progress';
    case 'TERMINATED':
      return 'Terminated (Read-Only)';
    default:
      return status;
  }
}

export function getDirectivePriorityVariant(
  priority: VcDirectivePriority
): 'neutral' | 'warning' | 'danger' {
  switch (priority) {
    case 'URGENT':
      return 'danger';
    case 'HIGH':
      return 'warning';
    default:
      return 'neutral';
  }
}

export function formatDirectiveCategoryLabel(category: string): string {
  return category.replace(/_/g, ' ');
}
