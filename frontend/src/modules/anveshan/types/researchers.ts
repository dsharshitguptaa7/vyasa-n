import type { SupervisionHistoryItem, SupervisorScholarItem, SupervisorScholarMetrics } from './scholars';
import type { ScholarScopusDetail, ScopusPublicationItem } from './scopus';
import type { ManagerPublicSettings } from './publicRepository';

export type ResearcherCategory = 'SCHOLAR' | 'SUPERVISOR' | 'FACULTY_RESEARCHER';

export const RESEARCHER_CATEGORY_LABELS: Record<ResearcherCategory, string> = {
  SCHOLAR: 'Research Scholar',
  SUPERVISOR: 'Supervisor',
  FACULTY_RESEARCHER: 'Faculty Researcher',
};

export interface SuperannuationHistoryItem {
  id: string;
  event_type: string;
  previous_dob?: string | null;
  new_dob?: string | null;
  previous_calculated_date?: string | null;
  new_calculated_date?: string | null;
  previous_effective_date?: string | null;
  new_effective_date: string;
  reason: string;
  changed_by_user_id?: string | null;
  created_at: string;
}

export interface SuperannuationOverridePayload {
  override_date: string;
  reason: string;
}

export type PublicVisibilityStatus = 'PUBLIC' | 'PRIVATE' | 'NOT_CONFIGURED';

export interface UnifiedResearcherItem {
  category: ResearcherCategory;
  entity_id: string;
  full_name: string;
  institutional_id?: string | null;
  record_source?: 'APPLICANT_PROFILE' | 'LINKED' | 'PHD_TRACKING' | 'MANUAL' | null;
  designation_or_status?: string | null;
  department_or_subject?: string | null;
  subject_ids?: string[];
  subject_names?: string[];
  research_centre_id?: string | null;
  research_centre_name?: string | null;
  campus_or_college?: string | null;
  research_area_or_topic?: string | null;
  supervisor_name?: string | null;
  active_scholars_count: number;
  scopus_verification_status: string;
  verified_scopus_id?: string | null;
  pending_scopus_id?: string | null;
  total_publications?: number | null;
  total_citations?: number | null;
  h_index?: number | null;
  is_active: boolean;
  is_public_visible: boolean;
  has_public_profile?: boolean | null;
  public_visibility_status?: PublicVisibilityStatus | null;
  missing_public_fields?: string[];
  public_slug?: string | null;
  superannuation_review_required: boolean;
  effective_superannuation_date?: string | null;
  photo_url?: string | null;
  updated_at?: string | null;
}

export interface UnifiedRepositoryCounts {
  total_researchers: number;
  total_research_scholars: number;
  active_research_scholars?: number;
  inactive_research_scholars?: number;
  pending_incomplete_records?: number;
  excluded_closed_phd_candidates?: number;
  total_supervisors: number;
  total_faculty_researchers: number;
  active_researchers: number;
  verified_scopus_profiles: number;
}

export interface PaginatedResearchersResponse {
  items: UnifiedResearcherItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  summary: UnifiedRepositoryCounts;
  available_departments: string[];
  available_designations: string[];
  available_research_areas: string[];
}

export interface RepositoryDistributionRow {
  id?: string | null;
  name: string;
  scholars: number;
  supervisors: number;
  faculty_researchers: number;
  total: number;
}

export interface ResearcherRepositoryAnalytics {
  total_researchers: number;
  total_research_scholars: number;
  active_research_scholars?: number;
  inactive_research_scholars?: number;
  pending_incomplete_records?: number;
  excluded_closed_phd_candidates?: number;
  total_supervisors: number;
  total_faculty_researchers: number;
  active_researchers: number;
  inactive_researchers: number;
  verified_scopus_profiles: number;
  pending_scopus_verifications: number;
  public_profiles_enabled: number;
  deduplicated_publications_count: number;
  deduplicated_citations_count: number;
  by_department: RepositoryDistributionRow[];
  by_research_centre: RepositoryDistributionRow[];
  superannuation_review_alerts: number;
}

export interface ResearcherActivityItem {
  timestamp?: string | null;
  kind: string;
  title: string;
  details: string;
  actor?: string | null;
}

export interface ResearcherProfileFull {
  category: ResearcherCategory;
  entity_id: string;
  full_name: string;
  is_active: boolean;
  overview: Record<string, any>;
  institutional_info: Record<string, any> & {
    superannuation_history?: SuperannuationHistoryItem[];
  };
  research_interests_expertise: Record<string, any>;
  scopus_profile?: ScholarScopusDetail | null;
  publications: ScopusPublicationItem[];
  research_metrics: {
    total_publications?: number | null;
    scopus_indexed_publications?: number | null;
    total_all_publications?: number | null;
    total_citations?: number | null;
    h_index?: number | null;
    last_successful_sync_at?: string | null;
    citation_count_by_year?: Record<string, number>;
    metrics_entitlement_status?: string;
    attribution?: string | null;
  };
  supervision: {
    applicable?: boolean;
    metrics?: SupervisorScholarMetrics;
    currently_guided_scholars?: SupervisorScholarItem[];
    completed_scholars?: SupervisorScholarItem[];
    previously_guided_scholars?: SupervisorScholarItem[];
    current_supervisor_id?: string | null;
    current_supervisor_name?: string | null;
    current_supervisor_designation?: string | null;
    current_supervisor_email?: string | null;
    current_supervisor_code?: string | null;
    co_supervisor_name?: string | null;
    supervisor_assigned_from?: string | null;
    supervision_history?: SupervisionHistoryItem[];
  };
  verification_visibility: {
    scopus_verification_status: string;
    is_scopus_public_enabled: boolean;
    public_settings: ManagerPublicSettings;
  };
  activity_sync_history: ResearcherActivityItem[];
}

export type SupervisorAccessProvisioningState =
  | 'NOT_PROVISIONED'
  | 'PENDING_PASSWORD_CHANGE'
  | 'ACTIVE'
  | 'SUSPENDED';

export interface SupervisorAccessAuditItem {
  id: string;
  action: string;
  actor_user_id?: string | null;
  details: Record<string, any>;
  created_at: string;
}

export interface SupervisorAccessStatus {
  supervisor_id: string;
  full_name: string;
  faculty_category: string;
  employee_or_faculty_code?: string | null;
  status: SupervisorAccessProvisioningState;
  is_provisioned: boolean;
  is_active: boolean;
  must_change_password: boolean;
  token_version?: number | null;
  linked_user_id?: string | null;
  linked_login_id?: string | null;
  linked_email?: string | null;
  suspended_at?: string | null;
  suspension_reason?: string | null;
  recent_activity: SupervisorAccessAuditItem[];
}

export interface SupervisorCredentialIssuance {
  access_status: SupervisorAccessStatus;
  login_identifier: string;
  temporary_credential: string;
  one_time_notice: string;
}

export interface SupervisorSelfAccessStatus {
  supervisor_id: string;
  full_name: string;
  faculty_category: string;
  employee_or_faculty_code?: string | null;
  login_id?: string | null;
  linked_email?: string | null;
  status: 'ACTIVE' | 'PENDING_PASSWORD_CHANGE' | 'SUSPENDED';
  is_active: boolean;
  must_change_password: boolean;
  account_created_at?: string | null;
}

export interface SupervisorSelfProfile {
  supervisor_id: string;
  full_name: string;
  faculty_category: string;
  employee_or_faculty_code?: string | null;
  designation?: string | null;
  email?: string | null;
  phone?: string | null;
  subject_id?: string | null;
  subject_name?: string | null;
  subject_ids?: string[];
  subject_names?: string[];
  research_centre_id?: string | null;
  research_centre_name?: string | null;
  campus_or_college?: string | null;
  affiliation_name?: string | null;
  academic_qualifications?: string | null;
  research_expertise?: string | null;
  research_interests?: string | null;
  effective_superannuation_date?: string | null;
  is_superannuation_overridden: boolean;
  scopus_verification_status: string;
  verified_scopus_id?: string | null;
  active_scholars_count: number;
  is_active: boolean;
  is_public_visible: boolean;
  upcoming_phases_notice: string[];
}

export type SupervisorDocumentKind = 'PROFILE_PHOTO' | 'ACADEMIC_CV' | 'VAULT_DOCUMENT';

export type SupervisorVaultCategory =
  | 'HIGHEST_QUALIFICATION'
  | 'PHD_MPHIL_CERTIFICATE'
  | 'EXPERIENCE_CERTIFICATE'
  | 'APPOINTMENT_EMPLOYMENT'
  | 'RESEARCH_AWARD_FELLOWSHIP'
  | 'PROFESSIONAL_MEMBERSHIP'
  | 'OTHER_ACADEMIC_DOCUMENT';

export const VAULT_CATEGORY_LABELS: Record<SupervisorVaultCategory, string> = {
  HIGHEST_QUALIFICATION: 'Highest Qualification Certificates',
  PHD_MPHIL_CERTIFICATE: 'PhD / MPhil Certificates',
  EXPERIENCE_CERTIFICATE: 'Experience Certificates',
  APPOINTMENT_EMPLOYMENT: 'Appointment / Employment Documents',
  RESEARCH_AWARD_FELLOWSHIP: 'Research Awards and Fellowships',
  PROFESSIONAL_MEMBERSHIP: 'Professional Membership Evidence',
  OTHER_ACADEMIC_DOCUMENT: 'Other Academic Supporting Documents',
};

export type SupervisorDocumentReviewStatus =
  | 'UPLOADED'
  | 'SUBMITTED'
  | 'APPROVED'
  | 'REJECTED'
  | 'CORRECTIONS_REQUESTED'
  | 'SUPERSEDED'
  | 'ARCHIVED';

export interface SupervisorDocumentVersion {
  id: string;
  document_id: string;
  supervisor_id: string;
  version_number: number;
  original_filename: string;
  detected_mime_type: string;
  file_size_bytes: number;
  sha256_checksum: string;
  review_status: SupervisorDocumentReviewStatus;
  submitted_at?: string | null;
  reviewed_by_user_id?: string | null;
  reviewed_at?: string | null;
  review_comment?: string | null;
  is_archived: boolean;
  archived_at?: string | null;
  archived_by_user_id?: string | null;
  archive_reason?: string | null;
  created_at: string;
}

export interface SupervisorDocument {
  id: string;
  supervisor_id: string;
  document_kind: SupervisorDocumentKind;
  category: string;
  title: string;
  description?: string | null;
  latest_version_id?: string | null;
  current_approved_version_id?: string | null;
  is_public_opted_in: boolean;
  public_opted_in_at?: string | null;
  is_photo_public?: boolean | null;
  is_public_profile_visible?: boolean | null;
  is_publicly_accessible: boolean;
  latest_version?: SupervisorDocumentVersion | null;
  current_approved_version?: SupervisorDocumentVersion | null;
  versions: SupervisorDocumentVersion[];
  created_at: string;
  updated_at: string;
}

export interface ManagerDocumentReviewQueueItem {
  version_id: string;
  document_id: string;
  supervisor_id: string;
  supervisor_name: string;
  employee_or_faculty_code?: string | null;
  document_kind: SupervisorDocumentKind;
  category: string;
  title: string;
  version_number: number;
  original_filename: string;
  detected_mime_type: string;
  file_size_bytes: number;
  review_status: SupervisorDocumentReviewStatus;
  submitted_at?: string | null;
  reviewed_at?: string | null;
  review_comment?: string | null;
  is_archived: boolean;
  archived_at?: string | null;
  archive_reason?: string | null;
  created_at: string;
}

export interface SupervisorCvCompletenessSection {
  key: string;
  label: string;
  available: boolean;
  count?: number | null;
  status_text: string;
  guidance?: string | null;
}

export interface SupervisorCvCompleteness {
  supervisor_id: string;
  supervisor_name: string;
  generated_at: string;
  data_coverage_date: string;
  has_existing_cv: boolean;
  current_cv_filename?: string | null;
  current_cv_version_number?: number | null;
  current_cv_updated_at?: string | null;
  completeness_percentage: number;
  available_sections_count: number;
  total_sections_count: number;
  sections: SupervisorCvCompletenessSection[];
  missing_guidance: string[];
}
