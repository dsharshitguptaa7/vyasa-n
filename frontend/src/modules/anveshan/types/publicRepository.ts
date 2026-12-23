import { PublicResearcherSummary } from './scopus';

export interface ManagerPublicSettings {
  target_type: 'SUPERVISOR' | 'FACULTY_RESEARCHER' | 'SCHOLAR';
  target_id: string;
  target_name: string;
  public_slug?: string | null;
  is_public_visible: boolean;
  public_photo_url?: string | null;
  is_photo_public: boolean;
  academic_qualifications?: string | null;
  is_qualifications_public: boolean;
  research_interests?: string | null;
  research_expertise?: string | null;
  is_interests_public: boolean;
  is_co_supervisor_public: boolean;
  research_achievements?: string | null;
  is_achievements_public: boolean;
  public_bio?: string | null;
  review_notes?: string | null;
  approved_at?: string | null;
  is_identifiers_public?: boolean;
  is_projects_public?: boolean;
  is_ip_public?: boolean;
  is_awards_public?: boolean;
  is_historical_scholars_public?: boolean;
}

export interface ManagerPublicSettingsUpdatePayload {
  is_public_visible?: boolean;
  public_photo_url?: string | null;
  is_photo_public?: boolean;
  academic_qualifications?: string | null;
  is_qualifications_public?: boolean;
  research_interests?: string | null;
  research_expertise?: string | null;
  is_interests_public?: boolean;
  is_co_supervisor_public?: boolean;
  research_achievements?: string | null;
  is_achievements_public?: boolean;
  public_bio?: string | null;
  review_notes?: string | null;
  is_identifiers_public?: boolean;
  is_projects_public?: boolean;
  is_ip_public?: boolean;
  is_awards_public?: boolean;
  is_historical_scholars_public?: boolean;
}

export interface ManagerGovernanceDocumentSummary {
  has_cv_uploaded: boolean;
  cv_review_status?: string | null;
  cv_latest_version_id?: string | null;
  cv_latest_version_number?: number | null;
  cv_latest_filename?: string | null;
  cv_latest_review_comment?: string | null;
  cv_approved_version_id?: string | null;
  cv_approved_version_number?: number | null;
  cv_is_public_opted_in: boolean;
  cv_is_publicly_accessible: boolean;
  cv_updated_at?: string | null;
  vault_total_count: number;
  vault_approved_count: number;
  vault_categories: string[];
}

export interface ManagerSupervisorGovernance {
  settings: ManagerPublicSettings;
  faculty_category: 'SUPERVISOR' | 'FACULTY_RESEARCHER';
  designation?: string | null;
  department_or_subject?: string | null;
  research_centre_name?: string | null;
  campus_or_college?: string | null;
  primary_research_area?: string | null;
  research_areas: string[];
  research_keywords: string[];
  scopus_verification_status: string;
  verified_scopus_id?: string | null;
  is_scopus_public_enabled: boolean;
  orcid?: string | null;
  wos_researcher_id?: string | null;
  google_scholar_url?: string | null;
  vidwan_id?: string | null;
  vidwan_url?: string | null;
  educational_qualifications?: EducationalQualificationItem[];
  teaching_experience?: TeachingExperienceItem[];
  administrative_roles?: AdministrativeRoleItem[];
  professional_recognitions?: string | null;
  publications_counts: {
    total_public?: number;
    scopus?: number;
    samiksha?: number;
    manual?: number;
  };
  supervision_counts: {
    total_canonical?: number;
    public_canonical?: number;
    historical?: number;
  };
  projects_count: number;
  patents_count: number;
  copyrights_count: number;
  consultancies_count: number;
  awards_count: number;
  fellowships_count: number;
  memberships_count: number;
  historical_scholars_count: number;
  documents: ManagerGovernanceDocumentSummary;
  public_preview: PublicSupervisorProfile;
}

export interface EducationalQualificationItem {
  id?: string | null;
  degree: string;
  specialization?: string | null;
  institution: string;
  passing_year: number;
  details?: string | null;
}

export interface TeachingExperienceItem {
  id?: string | null;
  institution: string;
  designation: string;
  department?: string | null;
  start_year: number;
  end_year?: number | null;
  is_current: boolean;
  description?: string | null;
}

export interface AdministrativeRoleItem {
  id?: string | null;
  role: string;
  institution: string;
  start_year: number;
  end_year?: number | null;
  is_current: boolean;
  description?: string | null;
}

export type PhdCompletionStatus = 'ONGOING' | 'COMPLETE';

export interface PublicAssociatedScholar {
  id: string;
  slug: string;
  full_name: string;
  research_area?: string | null;
  research_status: string;
  batch?: string | null;
  registration_year?: number | null;
  completion_status?: PhdCompletionStatus;
  completion_year?: number | null;
  is_current: boolean;
  supervision_role?: 'SUPERVISOR' | 'CO_SUPERVISOR' | string | null;
}

export interface PublicAssociatedPublication {
  id: string;
  source: 'SAMIKSHA_CMS' | 'SCOPUS' | 'MANUAL';
  title: string;
  source_title?: string | null;
  year?: number | null;
  doi?: string | null;
  external_url?: string | null;
  category?: string | null;
  cited_by_count?: number | null;
  authors_display?: string | null;
  attribution?: string | null;
}

export interface PublicResearchCentre {
  id: string;
  name: string;
  centre_code?: string | null;
  centre_type: string;
  city_or_campus?: string | null;
  public_supervisors_count: number;
  public_scholars_count: number;
}

export interface PublicSupervisorCard {
  id: string;
  slug: string;
  faculty_category?: 'SUPERVISOR' | 'FACULTY_RESEARCHER';
  full_name: string;
  photo_url?: string | null;
  designation?: string | null;
  department_or_subject?: string | null;
  subject_ids?: string[];
  subject_names?: string[];
  campus_or_college?: string | null;
  research_centre_id?: string | null;
  research_centre_name?: string | null;
  academic_qualifications?: string | null;
  research_interests?: string | null;
  research_expertise?: string | null;
  public_achievements?: string | null;
  scopus_verified: boolean;
  verified_scopus_id?: string | null;
  scopus_profile_url?: string | null;
  total_publications?: number | null;
  total_citations?: number | null;
  h_index?: number | null;
  public_scholars_count: number;
  attribution?: string | null;
}

export interface PublicSupervisorProfile extends PublicSupervisorCard {
  scopus_indexed_publications?: number | null;
  total_all_publications?: number | null;
  public_bio?: string | null;
  primary_research_area?: string | null;
  research_areas?: string[];
  research_keywords?: string[];
  orcid?: string | null;
  wos_researcher_id?: string | null;
  google_scholar_url?: string | null;
  vidwan_id?: string | null;
  vidwan_url?: string | null;
  educational_qualifications?: EducationalQualificationItem[];
  teaching_experience?: TeachingExperienceItem[];
  administrative_roles?: AdministrativeRoleItem[];
  professional_recognitions?: string | null;
  scopus_subject_areas: string[];
  last_scopus_sync_at?: string | null;
  publications: PublicAssociatedPublication[];
  associated_scholars: PublicAssociatedScholar[];
  projects?: Array<{
    id: string;
    title: string;
    role: string;
    funding_agency: string;
    sanctioned_amount?: string | null;
    currency?: string;
    status: string;
    duration?: string | null;
  }>;
  patents?: Array<{
    id: string;
    title: string;
    patent_number?: string | null;
    inventors: string;
    current_status: string;
    country: string;
  }>;
  copyrights?: Array<{
    id: string;
    title: string;
    registration_number?: string | null;
    category: string;
  }>;
  consultancies?: Array<{
    id: string;
    title: string;
    organization: string;
    supervisor_role: string;
    duration?: string | null;
  }>;
  awards?: Array<{
    id: string;
    award_name: string;
    awarding_organization: string;
    award_year: number;
  }>;
  fellowships?: Array<{
    id: string;
    fellowship_name: string;
    funding_organization: string;
    award_year: number;
    duration?: string | null;
  }>;
  memberships?: Array<{
    id: string;
    organization: string;
    membership_type: string;
    current_status: string;
  }>;
  talks?: SupervisorTalkItem[];
  historical_scholars?: Array<{
    id: string;
    scholar_name: string;
    department?: string | null;
    research_topic?: string | null;
    supervision_role?: string | null;
    current_status: string;
    registration_year?: number | null;
    completion_status?: PhdCompletionStatus;
    completion_year?: number | null;
  }>;
  has_public_cv?: boolean;
  public_cv_updated_at?: string | null;
  yearly_trends?: PublicYearlyCitationTrend[];
  citations_entitlement_status?: string | null;
  annual_citations_available?: boolean;
  metric_snapshots?: PublicScopusMetricSnapshot[];
  google_scholar_metrics?: GoogleScholarMetrics | null;
}

export interface GoogleScholarMetrics {
  id?: string;
  google_scholar_user_id: string;
  profile_url: string;
  h_index_all?: number | null;
  h_index_since_2021?: number | null;
  citations_all?: number | null;
  citations_since_2021?: number | null;
  i10_index_all?: number | null;
  i10_index_since_2021?: number | null;
  source: string;
  retrieval_method: string;
  status?: string;
  error_message?: string | null;
  confirmed_by_supervisor?: boolean;
  fetched_at: string;
}

export interface GoogleScholarFetchPreview {
  status: 'SUCCESS' | 'PROVIDER_UNAVAILABLE' | 'ACCESS_RESTRICTED' | 'FAILED';
  retrieval_method: 'AUTOMATICALLY_FETCHED' | 'SELF_REPORTED';
  manual_fallback_required: boolean;
  message: string;
  google_scholar_user_id: string;
  canonical_profile_url: string;
  h_index_all?: number | null;
  h_index_since_2021?: number | null;
  citations_all?: number | null;
  citations_since_2021?: number | null;
  i10_index_all?: number | null;
  i10_index_since_2021?: number | null;
  source: string;
  fetched_at: string;
}

export interface PublicScopusMetricSnapshot {
  snapshot_date: string;
  total_publications?: number | null;
  total_citations?: number | null;
  h_index?: number | null;
}

export interface PublicYearlyCitationTrend {
  year: number;
  publications: number;
  citations?: number | null;
}

export interface PublicScholarCard {
  id: string;
  slug: string;
  full_name: string;
  photo_url?: string | null;
  department?: string | null;
  subject_name?: string | null;
  research_centre_id?: string | null;
  research_centre_name?: string | null;
  campus_or_college?: string | null;
  supervisor_name?: string | null;
  supervisor_public_id?: string | null;
  supervisor_public_slug?: string | null;
  co_supervisor_name?: string | null;
  research_area?: string | null;
  batch?: string | null;
  registration_year?: number | null;
  research_status: string;
  award_year?: number | null;
  approved_achievements?: string | null;
  scopus_verified: boolean;
  verified_scopus_id?: string | null;
  scopus_profile_url?: string | null;
  total_publications?: number | null;
  total_citations?: number | null;
  h_index?: number | null;
  attribution?: string | null;
}

export interface PublicScholarProfile extends PublicScholarCard {
  scopus_indexed_publications?: number | null;
  total_all_publications?: number | null;
  public_bio?: string | null;
  orcid?: string | null;
  scopus_subject_areas: string[];
  last_scopus_sync_at?: string | null;
  publications: PublicAssociatedPublication[];
  yearly_trends?: PublicYearlyCitationTrend[];
  citations_entitlement_status?: string | null;
  annual_citations_available?: boolean;
  metric_snapshots?: PublicScopusMetricSnapshot[];
  google_scholar_metrics?: GoogleScholarMetrics | null;
}

export interface PublicResearchHighlight {
  id: string;
  kind: 'SPOTLIGHT' | 'SUPERVISOR_ACHIEVEMENT' | 'SCHOLAR_ACHIEVEMENT';
  title: string;
  summary: string;
  researcher_name?: string | null;
  researcher_url?: string | null;
  media_url?: string | null;
  source_label: string;
}

export interface PublicAnveshanRepository {
  overview: {
    title: string;
    subtitle: string;
    public_supervisors_count: number;
    public_faculty_researchers_count?: number;
    public_scholars_count: number;
    active_centres_count: number;
    verified_scopus_profiles_count: number;
    published_samiksha_count: number;
    verified_scopus_publications_count: number;
    highlights_count: number;
  };
  supervisors: PublicSupervisorCard[];
  faculty_researchers?: PublicSupervisorCard[];
  scholars: PublicScholarCard[];
  research_centres: PublicResearchCentre[];
  publications: PublicAssociatedPublication[];
  scopus_profiles: PublicResearcherSummary[];
  highlights: PublicResearchHighlight[];
  available_subjects: string[];
  available_campuses: string[];
  available_years: number[];
}

export interface SupervisorProfileKeyStatus {
  supervisor_id: string;
  full_name: string;
  employee_or_faculty_code?: string | null;
  is_configured: boolean;
  key_version: number;
  issued_at?: string | null;
  revoked_at?: string | null;
  last_verified_at?: string | null;
  is_locked: boolean;
  locked_until?: string | null;
}

export interface SupervisorProfileKeyIssued {
  status: SupervisorProfileKeyStatus;
  secret_key: string;
  one_time_notice: string;
}

export interface PublicProfileOptionItem {
  id: string;
  name: string;
  code?: string | null;
  city_or_campus?: string | null;
}

export interface PublicProfileEditState {
  supervisor_id: string;
  full_name: string;
  designation?: string | null;
  session_expires_at?: string | null;
  academic_qualifications?: string | null;
  research_expertise?: string | null;
  research_interests?: string | null;
  public_bio?: string | null;
  research_achievements?: string | null;
  subject_id?: string | null;
  subject_name?: string | null;
  subject_ids?: string[];
  subject_names?: string[];
  research_centre_id?: string | null;
  research_centre_name?: string | null;
  subjects: PublicProfileOptionItem[];
  research_centres: PublicProfileOptionItem[];
  educational_qualifications?: EducationalQualificationItem[];
  teaching_experience?: TeachingExperienceItem[];
  administrative_roles?: AdministrativeRoleItem[];
}

export interface PublicProfileVerifyResponse {
  verified: boolean;
  csrf_token: string;
  expires_at?: string | null;
  edit_state: PublicProfileEditState;
}

export interface PublicProfileDirectUpdatePayload {
  academic_qualifications?: string | null;
  research_expertise?: string | null;
  research_interests?: string | null;
  public_bio?: string | null;
  research_achievements?: string | null;
  subject_id?: string | null;
  research_centre_id?: string | null;
}

export type SupervisorPublicationType = 'JOURNAL' | 'BOOK' | 'BOOK_CHAPTER' | 'CONFERENCE_PAPER';
export type SupervisorPublicationIndexing = 'SCOPUS' | 'WEB_OF_SCIENCE' | 'UGC_CARE' | 'OTHER';
export type SupervisorProjectRole = 'PRINCIPAL_INVESTIGATOR' | 'CO_PI' | 'COLLABORATOR';
export type SupervisorProjectStatus = 'ONGOING' | 'COMPLETED';
export type ScholarStatusGroup = 'CURRENTLY_ENROLLED' | 'THESIS_SUBMITTED' | 'DEGREE_AWARDED';

export interface SupervisorPublicationItem {
  id: string;
  source: 'MANUAL' | 'SCOPUS' | 'SAMIKSHA_CMS';
  is_verified: boolean;
  is_editable: boolean;
  publication_type: string;
  title: string;
  authors?: string | null;
  venue_name?: string | null;
  publisher?: string | null;
  publication_year?: number | null;
  volume?: string | null;
  issue?: string | null;
  page_numbers?: string | null;
  doi?: string | null;
  indexing?: string | null;
  issn_isbn?: string | null;
  publication_url?: string | null;
  cited_by_count?: number | null;
}

export interface SupervisorProjectItem {
  id: string;
  title: string;
  role: SupervisorProjectRole;
  funding_agency: string;
  sanctioned_amount?: number | string | null;
  currency: string;
  start_date?: string | null;
  end_date?: string | null;
  duration?: string | null;
  status: SupervisorProjectStatus;
  description?: string | null;
}

export interface SupervisorPatentItem {
  id: string;
  title: string;
  patent_number?: string | null;
  inventors: string;
  filing_date?: string | null;
  grant_date?: string | null;
  current_status: string;
  country: string;
}

export interface SupervisorCopyrightItem {
  id: string;
  title: string;
  registration_number?: string | null;
  registration_date?: string | null;
  category: string;
  description?: string | null;
}

export interface SupervisorConsultancyItem {
  id: string;
  title: string;
  organization: string;
  supervisor_role: string;
  amount?: number | string | null;
  currency: string;
  duration?: string | null;
  description?: string | null;
}

export type SupervisionRole = 'SUPERVISOR' | 'CO_SUPERVISOR';

export interface EditorCanonicalScholarSearchItem {
  scholar_key: string;
  applicant_profile_id?: string | null;
  phd_candidate_id?: string | null;
  scholar_name: string;
  registration_number?: string | null;
  department?: string | null;
  research_centre_name?: string | null;
  current_status: string;
  research_topic?: string | null;
  existing_primary_supervisor_name?: string | null;
  already_linked_roles: SupervisionRole[];
}

export interface SupervisorScholarItem {
  id: string;
  supervision_id?: string | null;
  source: 'INSTITUTIONAL_CANONICAL' | 'HISTORICAL_SELF_REPORTED';
  is_editable: boolean;
  is_current?: boolean;
  scholar_name: string;
  registration_number?: string | null;
  department?: string | null;
  research_topic?: string | null;
  supervision_role: string;
  batch?: string | null;
  registration_date?: string | null;
  thesis_submission_date?: string | null;
  degree_award_date?: string | null;
  completion_year?: number | null;
  current_status: string;
  status_group: ScholarStatusGroup;
  completion_status?: PhdCompletionStatus;
}

export interface SupervisorAwardItem {
  id: string;
  award_name: string;
  awarding_organization: string;
  award_year: number;
  description?: string | null;
}

export interface SupervisorFellowshipItem {
  id: string;
  fellowship_name: string;
  funding_organization: string;
  award_year: number;
  duration?: string | null;
  description?: string | null;
}

export interface SupervisorMembershipItem {
  id: string;
  organization: string;
  membership_type: string;
  membership_id?: string | null;
  start_date?: string | null;
  expiry_date?: string | null;
  current_status: string;
}

export type TalkEntryType = 'INVITED_TALK' | 'LECTURE';

export interface SupervisorTalkItem {
  id: string;
  entry_type: TalkEntryType;
  title: string;
  event_date: string;
  youtube_url?: string | null;
  youtube_video_id?: string | null;
  organizer?: string | null;
  venue?: string | null;
  description?: string | null;
}

export interface SupervisorFullEditorWorkspace {
  supervisor_id: string;
  session_expires_at?: string | null;
  full_name: string;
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
  has_photo: boolean;
  is_photo_public: boolean;
  photo_preview_url?: string | null;
  subjects: PublicProfileOptionItem[];
  research_centres: PublicProfileOptionItem[];
  educational_qualifications?: EducationalQualificationItem[];
  teaching_experience?: TeachingExperienceItem[];
  administrative_roles?: AdministrativeRoleItem[];
  primary_research_area?: string | null;
  research_areas: string[];
  academic_qualifications?: string | null;
  research_expertise?: string | null;
  research_interests?: string | null;
  research_keywords: string[];
  public_bio?: string | null;
  orcid?: string | null;
  scopus_author_id?: string | null;
  verified_scopus_id?: string | null;
  scopus_verification_status: string;
  wos_researcher_id?: string | null;
  google_scholar_url?: string | null;
  vidwan_id?: string | null;
  vidwan_url?: string | null;
  google_scholar_metrics?: GoogleScholarMetrics | null;
  google_scholar_latest_attempt?: GoogleScholarMetrics | null;
  google_scholar_history?: GoogleScholarMetrics[];
  publications: SupervisorPublicationItem[];
  projects: SupervisorProjectItem[];
  patents: SupervisorPatentItem[];
  copyrights: SupervisorCopyrightItem[];
  consultancies: SupervisorConsultancyItem[];
  scholars: SupervisorScholarItem[];
  awards: SupervisorAwardItem[];
  fellowships: SupervisorFellowshipItem[];
  memberships: SupervisorMembershipItem[];
  talks?: SupervisorTalkItem[];
  research_achievements?: string | null;
  professional_recognitions?: string | null;
  has_cv: boolean;
  cv_filename?: string | null;
  cv_version_number?: number | null;
  cv_review_status?: string | null;
  cv_review_comment?: string | null;
  cv_is_public_opted_in: boolean;
  cv_has_approved_version?: boolean;
  cv_is_publicly_accessible: boolean;
  cv_last_updated_at?: string | null;
  is_public_visible: boolean;
  is_qualifications_public: boolean;
  is_interests_public: boolean;
  is_achievements_public: boolean;
  is_identifiers_public: boolean;
  is_projects_public: boolean;
  is_ip_public: boolean;
  is_awards_public: boolean;
  is_historical_scholars_public: boolean;
}
