export type ScholarResearchStatus =
  | 'REGISTERED'
  | 'COURSEWORK'
  | 'IN_PROGRESS'
  | 'THESIS_SUBMITTED'
  | 'AWARDED'
  | 'COMPLETED'
  | 'DISCONTINUED';

export const SCHOLAR_STATUS_LABELS: Record<string, string> = {
  REGISTERED: 'Registered',
  COURSEWORK: 'Coursework',
  IN_PROGRESS: 'Research in Progress',
  THESIS_SUBMITTED: 'Thesis Submitted',
  AWARDED: 'Awarded',
  COMPLETED: 'Completed',
  DISCONTINUED: 'Discontinued',
};

export interface SupervisionHistoryItem {
  id: string;
  supervisor_id: string;
  supervisor_name: string;
  supervisor_designation?: string | null;
  supervisor_code?: string | null;
  research_centre_id?: string | null;
  research_centre_name?: string | null;
  is_current: boolean;
  assigned_from: string;
  ended_at?: string | null;
  change_reason?: string | null;
  created_at?: string | null;
}

export interface ResearchScholarItem {
  scholar_id: string;
  user_id?: string | null;
  applicant_profile_id?: string | null;
  phd_candidate_id?: string | null;
  student_record_id?: string | null;
  record_source: 'APPLICANT_PROFILE' | 'LINKED' | 'PHD_TRACKING' | 'MANUAL';
  scholar_name: string;
  first_name?: string | null;
  last_name?: string | null;
  registration_number?: string | null;
  university_roll_number?: string | null;
  email?: string | null;
  contact_number?: string | null;
  subject_id?: string | null;
  subject_name?: string | null;
  department?: string | null;
  research_centre_id?: string | null;
  research_centre_name?: string | null;
  research_centre_code?: string | null;
  campus_or_college?: string | null;
  supervisor_id?: string | null;
  supervisor_name?: string | null;
  supervisor_designation?: string | null;
  co_supervisor_name?: string | null;
  batch?: string | null;
  registration_date?: string | null;
  registration_year?: number | null;
  research_title?: string | null;
  research_area?: string | null;
  profile_photo_url?: string | null;
  research_status: string;
  award_or_completion_date?: string | null;
  is_active?: boolean;
  account_status: string;
  phd_case_code?: string | null;
  phd_workflow_stage?: string | null;
  research_mode?: string | null;
  scopus_verification_status?: string;
  verified_scopus_id?: string | null;
  pending_review_scopus_id?: string | null;
  is_public_visible?: boolean;
  public_slug?: string | null;
}

export interface ResearchScholarDetail extends ResearchScholarItem {
  supervisor_email?: string | null;
  supervisor_code?: string | null;
  supervisor_assigned_from?: string | null;
  supervision_history: SupervisionHistoryItem[];
  student_record_number?: string | null;
  total_grievances: number;
  open_grievances: number;
}

export interface ResearchScholarSummary {
  total_scholars: number;
  active_research_scholars?: number;
  inactive_research_scholars?: number;
  pending_incomplete_records?: number;
  excluded_closed_phd_candidates?: number;
  currently_registered: number;
  completed_awarded: number;
  with_supervisor: number;
  without_supervisor: number;
  discontinued: number;
}

export interface PaginatedResearchScholarsResponse {
  items: ResearchScholarItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  summary: ResearchScholarSummary;
  available_years: number[];
  available_campuses: string[];
}

export interface ResearchScholarUpdatePayload {
  full_name?: string | null;
  email?: string | null;
  contact_number?: string | null;
  registration_number?: string | null;
  university_roll_number?: string | null;
  department?: string | null;
  subject_id?: string | null;
  research_centre_id?: string | null;
  campus_or_college?: string | null;
  co_supervisor_name?: string | null;
  batch?: string | null;
  registration_date?: string | null;
  research_title?: string | null;
  research_area?: string | null;
  profile_photo_url?: string | null;
  research_status?: ScholarResearchStatus;
  award_or_completion_date?: string | null;
  is_active?: boolean;
  edit_reason?: string | null;
}

export interface ResearchScholarCreatePayload {
  full_name: string;
  registration_number?: string | null;
  university_roll_number?: string | null;
  email?: string | null;
  contact_number?: string | null;
  department?: string | null;
  subject_id?: string | null;
  research_centre_id?: string | null;
  campus_or_college?: string | null;
  supervisor_id?: string | null;
  co_supervisor_name?: string | null;
  batch?: string | null;
  registration_date?: string | null;
  research_title?: string | null;
  research_area?: string | null;
  profile_photo_url?: string | null;
  research_status?: ScholarResearchStatus;
  award_or_completion_date?: string | null;
  scopus_author_id?: string | null;
  verify_scopus_immediately?: boolean;
  is_public_enabled?: boolean;
}

export interface EndScholarSupervisionPayload {
  ended_at?: string | null;
  change_reason: string;
  research_status?: ScholarResearchStatus;
}

export interface AssignScholarSupervisorPayload {
  supervisor_id: string;
  assigned_from?: string | null;
  change_reason?: string | null;
  co_supervisor_name?: string | null;
}

export interface SupervisorScholarMetrics {
  currently_guided: number;
  previously_guided: number;
  completed_awarded: number;
  total_scholars: number;
}

export interface SupervisorScholarItem {
  scholar_id: string;
  scholar_name: string;
  registration_number?: string | null;
  subject_name?: string | null;
  research_centre_name?: string | null;
  research_status: string;
  assigned_from?: string | null;
  ended_at?: string | null;
  change_reason?: string | null;
  award_or_completion_date?: string | null;
  co_supervisor_name?: string | null;
}

export interface ResearchCentreScholarMetrics {
  total_scholars: number;
  currently_registered: number;
  completed_scholars: number;
  associated_supervisors: number;
}

export interface ResearchCentreScholarItem {
  scholar_id: string;
  scholar_name: string;
  registration_number?: string | null;
  subject_name?: string | null;
  supervisor_name?: string | null;
  research_status: string;
  registration_year?: number | null;
  award_or_completion_date?: string | null;
}
