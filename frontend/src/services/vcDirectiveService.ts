import { config } from '../config';
import { apiClient, ApiError } from './apiClient';
import { authService } from './authService';
import type {
  CreateVcDirectivePayload,
  EligibleAuthorityListResponse,
  SendVcDirectiveMessagePayload,
  UpdateVcDirectiveStatusPayload,
  VcDirectiveConversationDetail,
  VcDirectiveConversationListResponse,
  VcDirectiveConversationSummary,
  VcDirectiveMessage,
  VcDirectiveWsTicketResponse,
} from '../types/vcDirective';

function buildQuery(params?: Record<string, string | undefined>): string {
  if (!params) return '';
  const searchParams = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value && value.trim()) {
      searchParams.set(key, value.trim());
    }
  });
  const encoded = searchParams.toString();
  return encoded ? `?${encoded}` : '';
}

function unwrapData<T>(response: { data?: T } | T): T {
  if (response && typeof response === 'object' && 'data' in response && response.data !== undefined) {
    return response.data;
  }
  return response as T;
}

export const DIRECTIVES_UNREAD_CHANGED_EVENT = 'vyasa:directives-unread-changed';

export interface VcDirectiveUnreadCountResponse {
  unread_count: number;
  role: string;
}

function buildWsBaseFromApi(): string {
  const apiBase = config.apiBaseUrl.replace(/\/+$/, '');
  if (apiBase.startsWith('https://')) {
    return `wss://${apiBase.slice('https://'.length)}`;
  }
  if (apiBase.startsWith('http://')) {
    return `ws://${apiBase.slice('http://'.length)}`;
  }
  if (typeof window !== 'undefined') {
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    return `${proto}//${window.location.host}${apiBase.startsWith('/') ? apiBase : `/${apiBase}`}`;
  }
  return apiBase;
}

export const vcDirectiveService = {
  emitUnreadChanged(unreadCount?: number): void {
    if (typeof window !== 'undefined') {
      window.dispatchEvent(
        new CustomEvent(DIRECTIVES_UNREAD_CHANGED_EVENT, {
          detail: typeof unreadCount === 'number' ? { unreadCount } : undefined,
        })
      );
    }
  },

  async getUnreadCount(): Promise<VcDirectiveUnreadCountResponse> {
    const res = await apiClient.get<VcDirectiveUnreadCountResponse>('/directives/unread-count');
    return unwrapData(res);
  },

  async getUnreadWsTicket(): Promise<string> {
    const res = await apiClient.post<{ ticket: string; expires_in_seconds: number }>(
      '/directives/unread-ws-ticket'
    );
    return unwrapData(res).ticket;
  },

  getUnreadWsUrl(ticket?: string): string {
    const basePath = `${buildWsBaseFromApi()}/directives/ws`;
    if (ticket && ticket.trim()) {
      return `${basePath}?ticket=${encodeURIComponent(ticket.trim())}`;
    }
    return basePath;
  },
  async listEligibleAuthorities(params?: {
    search?: string;
    pillar?: string;
    role?: string;
  }): Promise<EligibleAuthorityListResponse> {
    const query = buildQuery(params);
    const res = await apiClient.get<EligibleAuthorityListResponse>(`/vc/directives/authorities${query}`);
    return unwrapData(res);
  },

  async createConversation(payload: CreateVcDirectivePayload): Promise<VcDirectiveConversationDetail> {
    const files = payload.files || [];
    if (files.length > 0) {
      const formData = new FormData();
      formData.append('participant_user_id', payload.participant_user_id);
      formData.append('subject', payload.subject);
      formData.append('directive_category', payload.directive_category);
      formData.append('priority', payload.priority);
      formData.append('initial_message', payload.initial_message);
      files.forEach((file) => {
        formData.append('files', file);
      });
      const res = await apiClient.postFormData<VcDirectiveConversationDetail>(
        '/vc/directives/conversations',
        formData
      );
      return unwrapData(res);
    }

    const res = await apiClient.post<VcDirectiveConversationDetail>('/vc/directives/conversations', {
      participant_user_id: payload.participant_user_id,
      subject: payload.subject,
      directive_category: payload.directive_category,
      priority: payload.priority,
      initial_message: payload.initial_message,
    });
    return unwrapData(res);
  },

  async listVcConversations(params?: {
    status?: string;
    priority?: string;
    search?: string;
  }): Promise<VcDirectiveConversationListResponse> {
    const query = buildQuery(params);
    const res = await apiClient.get<VcDirectiveConversationListResponse>(`/vc/directives/conversations${query}`);
    return unwrapData(res);
  },

  async getVcConversationDetail(conversationId: string): Promise<VcDirectiveConversationDetail> {
    const res = await apiClient.get<VcDirectiveConversationDetail>(
      `/vc/directives/conversations/${encodeURIComponent(conversationId)}`
    );
    return unwrapData(res);
  },

  async sendVcMessage(
    conversationId: string,
    payload: SendVcDirectiveMessagePayload
  ): Promise<VcDirectiveMessage> {
    const endpoint = `/vc/directives/conversations/${encodeURIComponent(conversationId)}/messages`;
    const files = payload.files || [];
    if (files.length > 0) {
      const formData = new FormData();
      formData.append('message_text', payload.message_text);
      if (payload.client_msg_id) {
        formData.append('client_msg_id', payload.client_msg_id);
      }
      files.forEach((file) => formData.append('files', file));
      const res = await apiClient.postFormData<VcDirectiveMessage>(endpoint, formData);
      return unwrapData(res);
    }

    const res = await apiClient.post<VcDirectiveMessage>(endpoint, {
      message_text: payload.message_text,
      client_msg_id: payload.client_msg_id,
    });
    return unwrapData(res);
  },

  async terminateConversation(
    conversationId: string,
    reason?: string
  ): Promise<VcDirectiveConversationSummary> {
    const res = await apiClient.post<VcDirectiveConversationSummary>(
      `/vc/directives/conversations/${encodeURIComponent(conversationId)}/terminate`,
      { reason: reason?.trim() || undefined }
    );
    return unwrapData(res);
  },

  async listParticipantConversations(params?: {
    status?: string;
    priority?: string;
    search?: string;
  }): Promise<VcDirectiveConversationListResponse> {
    const query = buildQuery(params);
    const res = await apiClient.get<VcDirectiveConversationListResponse>(`/directives/conversations${query}`);
    return unwrapData(res);
  },

  async getParticipantConversationDetail(conversationId: string): Promise<VcDirectiveConversationDetail> {
    const res = await apiClient.get<VcDirectiveConversationDetail>(
      `/directives/conversations/${encodeURIComponent(conversationId)}`
    );
    return unwrapData(res);
  },

  async sendParticipantMessage(
    conversationId: string,
    payload: SendVcDirectiveMessagePayload
  ): Promise<VcDirectiveMessage> {
    const endpoint = `/directives/conversations/${encodeURIComponent(conversationId)}/messages`;
    const files = payload.files || [];
    if (files.length > 0) {
      const formData = new FormData();
      formData.append('message_text', payload.message_text);
      if (payload.client_msg_id) {
        formData.append('client_msg_id', payload.client_msg_id);
      }
      files.forEach((file) => formData.append('files', file));
      const res = await apiClient.postFormData<VcDirectiveMessage>(endpoint, formData);
      return unwrapData(res);
    }

    const res = await apiClient.post<VcDirectiveMessage>(endpoint, {
      message_text: payload.message_text,
      client_msg_id: payload.client_msg_id,
    });
    return unwrapData(res);
  },

  async updateDirectiveStatus(
    conversationId: string,
    payload: UpdateVcDirectiveStatusPayload
  ): Promise<VcDirectiveConversationSummary> {
    const res = await apiClient.patch<VcDirectiveConversationSummary>(
      `/directives/conversations/${encodeURIComponent(conversationId)}/status`,
      payload
    );
    return unwrapData(res);
  },

  async getWsTicket(conversationId: string, asVc = false): Promise<string> {
    const prefix = asVc ? '/vc' : '';
    const res = await apiClient.post<VcDirectiveWsTicketResponse>(
      `${prefix}/directives/conversations/${encodeURIComponent(conversationId)}/ws-ticket`
    );
    const data = unwrapData(res);
    return data.ticket;
  },

  getConversationWsUrl(conversationId: string, ticket?: string): string {
    const basePath = `${buildWsBaseFromApi()}/directives/conversations/${encodeURIComponent(conversationId)}/ws`;
    if (ticket && ticket.trim()) {
      return `${basePath}?ticket=${encodeURIComponent(ticket.trim())}`;
    }
    return basePath;
  },

  async downloadAttachment(attachmentId: string, filename: string, asVc = false): Promise<void> {
    const prefix = asVc ? '/vc' : '';
    const url = `${config.apiBaseUrl}${prefix}/directives/attachments/${encodeURIComponent(attachmentId)}/download`;
    const token = authService.getToken();

    const response = await fetch(url, {
      method: 'GET',
      credentials: 'include',
      headers: {
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
    });

    if (!response.ok) {
      let message = `Failed to download attachment (HTTP ${response.status})`;
      try {
        const errData = await response.json();
        message = errData?.detail || errData?.message || message;
      } catch {
        // ignore JSON parse failure
      }
      throw new ApiError(message, response.status);
    }

    const blob = await response.blob();
    const objectUrl = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = objectUrl;
    link.download = filename || 'directive-attachment';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(objectUrl);
  },
};
