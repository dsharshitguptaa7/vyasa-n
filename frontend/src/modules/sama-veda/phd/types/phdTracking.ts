export type PhdWorkflowStage =
  | 'QC_DRAFT'
  | 'SUBMITTED_TO_DEAN'
  | 'RETURNED_BY_DEAN'
  | 'REJECTED_BY_DEAN'
  | 'DEAN_APPROVED'
  | 'VC_EOFFICE_PENDING'
  | 'VC_RETURNED'
  | 'VC_REJECTED'
  | 'VC_APPROVED'
  | 'REPORTS_PENDING'
  | 'READY_FOR_VIVA'
  | 'CLOSED'
  | 'CANCELLED';

export type PhdResearchMode = 'FULL_TIME' | 'PART_TIME' | 'OTHER';
export type PhdResearchCentreType = 'UNIVERSITY_DEPARTMENT' | 'AFFILIATED_COLLEGE_CENTRE' | 'OTHER';

export type PhdCommitteeOutcome =
  | 'RECOMMENDED'
  | 'RECOMMENDED_WITH_MODIFICATIONS'
  | 'DEFERRED'
  | 'NOT_RECOMMENDED';

export type PhdStep1ApprovalDecision = 'PENDING' | 'APPROVED' | 'RETURNED' | 'REJECTED';
export type PhdVcEofficeStatus = 'VC_EOFFICE_PENDING' | 'VC_APPROVED' | 'VC_RETURNED' | 'VC_REJECTED';

export type PhdEvaluationReportStatus = 'PENDING' | 'RECEIVED' | 'SUPERSEDED_BY_REPLACEMENT';
export type PhdEvaluationRecommendation =
  | 'RECOMMENDED_FOR_AWARD'
  | 'MINOR_REVISION'
  | 'MAJOR_REVISION'
  | 'NOT_RECOMMENDED'
  | 'SEE_REMARKS';

export type PhdDirectivePriority = 'NORMAL' | 'HIGH' | 'URGENT';
export type PhdDirectiveStatus = 'OPEN' | 'RESPONDED' | 'UNDER_REVIEW' | 'CLOSED';

export type PhdDocumentCategory =
  | 'QUALITY_CHECK_DOSSIER'
  | 'COMMITTEE_REVIEW_MINUTES'
  | 'PLAGIARISM_REPORT'
  | 'DEAN_SUPPORTING'
  | 'VC_EOFFICE_PROOF'
  | 'THESIS_DISPATCH_PROOF'
  | 'EXPERT_DISPATCH_PROOF'
  | 'EXPERT_REPORT'
  | 'REPLACED_EXPERT_LATE_REPORT'
  | 'DIRECTIVE_ATTACHMENT'
  | 'VIVA_SUPPORTING'
  | 'OTHER';

export interface PhdPaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface PhdRoutingSubject {
  subject_id: string;
  subject_name: string;
  subject_code?: string | null;
  subject_is_active: boolean;
  cluster_id?: string | null;
  cluster_number?: number | null;
  cluster_name?: string | null;
  cluster_is_active: boolean;
  assistant_dean_authority_id?: string | null;
  assistant_dean_user_id?: string | null;
  assistant_dean_name?: string | null;
  assistant_dean_email?: string | null;
  assistant_dean_is_active: boolean;
  is_routable: boolean;
  routing_issue_code?: string | null;
  routing_issue_message?: string | null;
}

export interface PhdResearchCentre {
  id: string;
  centre_code?: string | null;
  name: string;
  centre_type: PhdResearchCentreType;
  city_or_campus?: string | null;
  is_active: boolean;
  supervisor_count?: number;
  active_supervisor_count?: number;
  candidate_count?: number;
  applicant_profile_count?: number;
  created_by_user_id: string;
  created_at: string;
  updated_at: string;
}

export interface SupervisorSubjectItem {
  id: string;
  name: string;
  code?: string | null;
  is_active: boolean;
  is_primary: boolean;
}

export interface PhdSupervisor {
  id: string;
  faculty_category?: 'SUPERVISOR' | 'FACULTY_RESEARCHER' | string;
  full_name: string;
  designation?: string | null;
  employee_or_faculty_code?: string | null;
  date_of_birth?: string | null;
  date_of_superannuation?: string | null;
  calculated_superannuation_date?: string | null;
  effective_superannuation_date?: string | null;
  is_superannuation_overridden?: boolean;
  superannuation_override_reason?: string | null;
  superannuation_override_at?: string | null;
  superannuation_review_required?: boolean;
  email?: string | null;
  phone?: string | null;
  subject_id?: string | null;
  subject_name?: string | null;
  subject_ids?: string[];
  subject_names?: string[];
  subjects?: SupervisorSubjectItem[];
  campus_or_college?: string | null;
  research_centre_id?: string | null;
  research_centre_name?: string | null;
  research_centre_campus?: string | null;
  affiliation_name?: string | null;
  academic_qualifications?: string | null;
  research_expertise?: string | null;
  research_interests?: string | null;
  photo_url?: string | null;
  candidate_count?: number;
  is_active: boolean;
  created_by_user_id: string;
  created_at: string;
  updated_at: string;
}

export interface PhdResearchCentreDetail extends PhdResearchCentre {
  supervisors: PhdSupervisor[];
}

export interface PhdStageHistoryEntry {
  id: string;
  candidate_id: string;
  event_category: string;
  step_domain: string;
  from_stage?: string | null;
  to_stage: string;
  action_name: string;
  actor_user_id: string;
  actor_authority_id?: string | null;
  actor_role_snapshot: string;
  actor_name_snapshot: string;
  remarks?: string | null;
  metadata_json?: Record<string, unknown> | null;
  created_at: string;
}

export interface PhdDocumentItem {
  id: string;
  candidate_id: string;
  category: PhdDocumentCategory;
  document_group_key: string;
  version_number: number;
  is_current: boolean;
  replaces_document_id?: string | null;
  title: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  sha256_checksum: string;
  uploaded_by_user_id: string;
  uploaded_by_role_snapshot: string;
  is_archived: boolean;
  archived_reason?: string | null;
  created_at: string;
}

export interface PhdCommitteeReviewItem {
  id: string;
  candidate_id: string;
  review_cycle_number: number;
  committee_name: string;
  meeting_date: string;
  committee_members_json: Array<Record<string, unknown>>;
  review_outcome: PhdCommitteeOutcome;
  remarks: string;
  supporting_document_id?: string | null;
  recorded_by_user_id: string;
  created_at: string;
  updated_at: string;
}

export interface PhdDeanRecordItem {
  id: string;
  candidate_id: string;
  round_number: number;
  committee_review_id: string;
  submitted_by_user_id: string;
  submission_remarks?: string | null;
  submitted_at: string;
  decision: PhdStep1ApprovalDecision;
  decided_by_user_id?: string | null;
  decided_by_name_snapshot?: string | null;
  decision_remarks?: string | null;
  decided_at?: string | null;
}

export interface PhdVcEofficeRecordItem {
  id: string;
  candidate_id: string;
  eoffice_round_number: number;
  is_current: boolean;
  step1_approval_id: string;
  eoffice_file_number: string;
  sent_to_vc_date: string;
  initiation_remarks?: string | null;
  initiated_by_role_snapshot: string;
  initiated_by_name_snapshot: string;
  created_at: string;
  vc_status: PhdVcEofficeStatus;
  vc_decision_date?: string | null;
  decision_remarks?: string | null;
  proof_document_id?: string | null;
  decided_recorded_by_role_snapshot?: string | null;
  decided_recorded_by_name_snapshot?: string | null;
  decided_recorded_at?: string | null;
}

export interface PhdExpertEvaluationItem {
  id: string;
  expert_assignment_id: string;
  report_status: PhdEvaluationReportStatus;
  report_version: number;
  first_report_received_date?: string | null;
  report_received_date?: string | null;
  recommendation?: PhdEvaluationRecommendation | null;
  remarks?: string | null;
  last_correction_reason?: string | null;
  report_document_id?: string | null;
  recorded_at?: string | null;
  superseded_at?: string | null;
  late_report_received_date?: string | null;
  late_report_document_id?: string | null;
  late_report_remarks?: string | null;
  late_report_recorded_at?: string | null;
}

export interface PhdExpertSlotItem {
  id: string;
  candidate_id: string;
  slot_number: 1 | 2 | 3;
  assignment_sequence: number;
  is_current: boolean;
  expert_name: string;
  expert_designation?: string | null;
  expert_institution: string;
  expert_email: string;
  expert_phone?: string | null;
  expert_specialization?: string | null;
  expert_category?: string | null;
  dispatch_date: string;
  dispatch_reference?: string | null;
  dispatch_document_id?: string | null;
  assigned_at: string;
  replaced_at?: string | null;
  replacement_reason?: string | null;
  replaced_by_assignment_id?: string | null;
  evaluation?: PhdExpertEvaluationItem | null;
  days_pending?: number | null;
  is_overdue: boolean;
}

export interface PhdVivaScheduleItem {
  id: string;
  candidate_id: string;
  reschedule_sequence: number;
  is_current: boolean;
  previous_schedule_id?: string | null;
  selected_expert_assignment_id: string;
  selected_expert_name_snapshot: string;
  selected_expert_institution_snapshot: string;
  viva_date: string;
  viva_venue_or_mode?: string | null;
  remarks?: string | null;
  change_reason?: string | null;
  supporting_document_id?: string | null;
  all_three_reports_verified: boolean;
  scheduled_by_role_snapshot: string;
  scheduled_at: string;
}

export interface PhdInstructionMessageItem {
  id: string;
  directive_id: string;
  sequence_no: number;
  message_type: string;
  sender_user_id: string;
  sender_role_snapshot: string;
  sender_name_snapshot: string;
  body: string;
  attachment_document_id?: string | null;
  created_at: string;
}

export interface PhdInstructionThread {
  id: string;
  directive_code: string;
  candidate_id: string;
  subject_title: string;
  priority: PhdDirectivePriority;
  status: PhdDirectiveStatus;
  initiated_by_name_snapshot: string;
  target_name_snapshot?: string | null;
  last_activity_at: string;
  closed_at?: string | null;
  closure_remarks?: string | null;
  created_at: string;
  messages: PhdInstructionMessageItem[];
}

export interface PhdCandidateSummary {
  id: string;
  case_code: string;
  registration_number: string;
  enrollment_number?: string | null;
  candidate_name: string;
  candidate_email: string;
  candidate_phone?: string | null;
  subject_id: string;
  subject_name_snapshot: string;
  subject_cluster_id_snapshot?: string | null;
  research_centre_id?: string | null;
  research_centre_name_snapshot: string;
  supervisor_id?: string | null;
  supervisor_name_snapshot: string;
  supervisor_email_snapshot?: string | null;
  supervisor_designation_snapshot?: string | null;
  co_supervisor_name?: string | null;
  admission_batch: string;
  admission_date?: string | null;
  research_mode: PhdResearchMode;
  thesis_title?: string | null;
  workflow_stage: PhdWorkflowStage;
  step1_status: string;
  step2_status: string;
  thesis_sent_date?: string | null;
  is_cancelled: boolean;
  version: number;
  created_at: string;
  updated_at: string;
  live_routing?: PhdRoutingSubject | null;
}

export interface PhdCandidateDetail extends PhdCandidateSummary {
  thesis_dispatch_reference?: string | null;
  thesis_dispatch_remarks?: string | null;
  thesis_dispatch_document_id?: string | null;
  cancelled_at?: string | null;
  cancellation_reason?: string | null;
  closed_at?: string | null;
  created_by_user_id: string;
  updated_by_user_id?: string | null;
  stage_history: PhdStageHistoryEntry[];
  documents: PhdDocumentItem[];
  committee_reviews: PhdCommitteeReviewItem[];
  dean_records: PhdDeanRecordItem[];
  vc_eoffice_records: PhdVcEofficeRecordItem[];
  expert_slots: PhdExpertSlotItem[];
  viva_schedules: PhdVivaScheduleItem[];
  instructions: PhdInstructionThread[];
}

export interface PhdPendingExpertItem {
  candidate_id: string;
  case_code: string;
  registration_number: string;
  candidate_name: string;
  subject_name: string;
  expert_assignment_id: string;
  slot_number: 1 | 2 | 3;
  expert_name: string;
  expert_institution: string;
  dispatch_date: string;
  thesis_sent_date?: string | null;
  days_pending: number;
  is_overdue: boolean;
}

export interface PhdCandidatePendencyItem {
  candidate_id: string;
  case_code: string;
  registration_number: string;
  candidate_name: string;
  subject_name: string;
  cluster_name?: string | null;
  assistant_dean_name?: string | null;
  workflow_stage: PhdWorkflowStage;
  days_since_last_update: number;
  reports_received_count: number;
  reports_pending_count: number;
  updated_at: string;
}

export interface PhdRecentlyUpdatedItem {
  candidate_id: string;
  case_code: string;
  registration_number: string;
  candidate_name: string;
  subject_name: string;
  workflow_stage: PhdWorkflowStage;
  updated_at: string;
}

export interface PhdExpertReportOverview {
  active_assigned_count: number;
  active_reports_received_count: number;
  active_reports_awaited_count: number;
  replaced_experts_count: number;
}

export interface PhdMonthlyActivityItem {
  month: string;
  label: string;
  new_registrations: number;
  progress_updates: number;
}

export interface PhdPendencyDashboard {
  total_registered: number;
  in_progress_count: number;
  closed_count: number;
  cancelled_count: number;
  awaiting_expert_reports_count: number;
  overdue_expert_reports_count: number;
  overdue_threshold_days: number;
  stage_counts: Record<string, number>;
  pending_expert_evaluations: PhdPendingExpertItem[];
  active_candidate_pendencies: PhdCandidatePendencyItem[];
  recently_updated: PhdRecentlyUpdatedItem[];
  expert_reports_overview?: PhdExpertReportOverview;
  monthly_activity?: PhdMonthlyActivityItem[];
}
