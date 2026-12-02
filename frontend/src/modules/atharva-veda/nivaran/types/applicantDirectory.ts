export type ApplicantAccountStatus = 'ACTIVE' | 'SUSPENDED' | 'DELETED';

export interface ApplicantGrievanceHistoryItem {
  id: string;
  grievance_id: string;
  title: string;
  status: string;
  priority: string;
  category_name: string;
  subject_name?: string | null;
  assigned_authority_name?: string | null;
  created_at: string;
  resolved_at?: string | null;
  closed_at?: string | null;
  e_file_id?: string | null;
  e_file_number?: string | null;
}

export interface ApplicantEFileItem {
  id: string;
  e_file_number: string;
  grievance_id: string;
  grievance_ref: string;
  status: string;
  page_count: number;
  content_hash?: string | null;
  is_sealed: boolean;
  sealed_at?: string | null;
  created_at: string;
}

export interface ApplicantAuditHistoryItem {
  id: string;
  action: string;
  actor_user_id?: string | null;
  actor_email?: string | null;
  reason?: string | null;
  details?: Record<string, unknown> | null;
  ip_address?: string | null;
  created_at: string;
}

export interface ApplicantStatusSummary {
  registered_applicants: number;
  active_applicants: number;
  suspended_applicants: number;
  deleted_applicants: number;
  total_applicants: number;
}

export interface ApplicantDirectoryItem {
  user_id: string;
  full_name: string;
  first_name: string;
  last_name: string;
  registration_id?: string | null;
  university_roll_number?: string | null;
  email: string;
  mobile_number?: string | null;
  department?: string | null;
  subject_id?: string | null;
  subject_name?: string | null;
  registration_date: string;
  account_status: ApplicantAccountStatus;
  is_active: boolean;
  is_verified: boolean;
  is_deleted: boolean;
  total_grievances: number;
  open_grievances: number;
  resolved_grievances: number;
  closed_grievances: number;
  student_record_id?: string | null;
  student_record_number?: string | null;
  suspended_at?: string | null;
  suspension_reason?: string | null;
  deleted_at?: string | null;
  deletion_reason?: string | null;
}

export interface PaginatedApplicantDirectoryResponse {
  items: ApplicantDirectoryItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  summary: ApplicantStatusSummary;
}

export interface ApplicantDirectoryDetailResponse extends ApplicantDirectoryItem {
  updated_at?: string | null;
  grievances: ApplicantGrievanceHistoryItem[];
  efiles: ApplicantEFileItem[];
  audit_history: ApplicantAuditHistoryItem[];
}
