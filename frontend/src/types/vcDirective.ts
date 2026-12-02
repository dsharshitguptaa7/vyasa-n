export type VcDirectiveStatus = 'ACTIVE' | 'ACKNOWLEDGED' | 'ACTION_IN_PROGRESS' | 'TERMINATED';

export type VcDirectiveCategory =
  | 'GENERAL_DIRECTIVE'
  | 'REVIEW_REQUEST'
  | 'POLICY_COMPLIANCE'
  | 'URGENT_CLARIFICATION'
  | 'PERFORMANCE_REVIEW';

export type VcDirectivePriority = 'NORMAL' | 'HIGH' | 'URGENT';

export type VcDirectiveMessageType =
  | 'DIRECTIVE'
  | 'MESSAGE'
  | 'STATUS_UPDATE'
  | 'SYSTEM_TERMINATION';

export type VcDirectiveDeliveryStatus = 'SENT' | 'DELIVERED' | 'READ';

export interface EligibleAuthorityItem {
  user_id: string;
  authority_id?: string | null;
  name: string;
  email: string;
  role: string;
  role_label: string;
  designation?: string | null;
  department?: string | null;
  pillar: string;
  is_active: boolean;
}

export interface EligibleAuthorityListResponse {
  count: number;
  authorities: EligibleAuthorityItem[];
}

export interface VcDirectiveAttachment {
  id: string;
  conversation_id: string;
  message_id: string;
  uploaded_by_user_id: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  content_hash: string;
  created_at: string;
}

export interface VcDirectiveMessage {
  id: string;
  conversation_id: string;
  sender_user_id: string;
  sender_role_label: string;
  sender_name_snapshot: string;
  message_text: string;
  message_type: VcDirectiveMessageType;
  delivery_status: VcDirectiveDeliveryStatus;
  delivered_at?: string | null;
  read_at?: string | null;
  created_at: string;
  attachments: VcDirectiveAttachment[];
}

export interface VcDirectiveConversationSummary {
  id: string;
  directive_code: string;
  vc_user_id: string;
  vc_name: string;
  participant_user_id: string;
  participant_authority_id?: string | null;
  participant_role_snapshot: string;
  participant_name_snapshot: string;
  participant_designation_snapshot?: string | null;
  participant_pillar_snapshot?: string | null;
  subject: string;
  directive_category: VcDirectiveCategory | string;
  priority: VcDirectivePriority;
  status: VcDirectiveStatus;
  is_terminated: boolean;
  terminated_at?: string | null;
  termination_reason?: string | null;
  last_message_at?: string | null;
  created_at: string;
  updated_at: string;
  unread_count: number;
  last_message_preview?: string | null;
}

export interface VcDirectiveConversationListResponse {
  count: number;
  conversations: VcDirectiveConversationSummary[];
}

export interface VcDirectiveConversationDetail extends VcDirectiveConversationSummary {
  messages: VcDirectiveMessage[];
}

export interface CreateVcDirectivePayload {
  participant_user_id: string;
  subject: string;
  directive_category: VcDirectiveCategory;
  priority: VcDirectivePriority;
  initial_message: string;
  files?: File[];
}

export interface SendVcDirectiveMessagePayload {
  message_text: string;
  client_msg_id?: string;
  files?: File[];
}

export interface UpdateVcDirectiveStatusPayload {
  status: 'ACKNOWLEDGED' | 'ACTION_IN_PROGRESS';
  note?: string;
}

export interface VcDirectiveWsTicketResponse {
  ticket: string;
  expires_in_seconds: number;
  conversation_id: string;
}
