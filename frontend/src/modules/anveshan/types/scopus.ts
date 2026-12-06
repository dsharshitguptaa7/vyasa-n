export interface ScopusPreviewPublication {
  title: string;
  source_title?: string | null;
  publication_year?: number | null;
  cited_by_count: number;
  doi?: string | null;
  scopus_eid?: string | null;
}

export interface ScopusAuthorPreview {
  scopus_author_id: string;
  lookup_performed: boolean;
  lookup_status: string;
  scopus_author_name?: string | null;
  scopus_affiliation_name?: string | null;
  scopus_subject_areas: string[];
  scopus_profile_url?: string | null;
  orcid?: string | null;
  total_publications?: number | null;
  total_citations?: number | null;
  h_index?: number | null;
  metrics_entitlement_status: string;
  author_retrieval_entitlement_status?: string;
  publication_derived_metrics?: boolean;
  http_status?: number | null;
  elsevier_error_code?: string | null;
  elsevier_error_message?: string | null;
  entitlement_note?: string | null;
  possible_mismatch_warning?: string | null;
  duplicate_conflict_scholar_id?: string | null;
  duplicate_conflict_scholar_name?: string | null;
  duplicate_is_same_person?: boolean;
  duplicate_conflict_role?: string | null;
  recent_publications?: ScopusPreviewPublication[];
  co_authors?: string[];
}

export interface ScopusLinkHistoryItem {
  id: string;
  action_type: string;
  previous_scopus_id?: string | null;
  new_scopus_id?: string | null;
  previous_status?: string | null;
  new_status?: string | null;
  actor_role?: string | null;
  reason?: string | null;
  created_at: string;
}

export interface ScopusPublicationItem {
  id: string;
  scopus_eid?: string | null;
  scopus_pub_id?: string | null;
  doi?: string | null;
  title: string;
  source_title?: string | null;
  issn?: string | null;
  publication_date?: string | null;
  publication_year?: number | null;
  document_type?: string | null;
  cited_by_count: number;
  co_authors: Array<{
    authid?: string;
    authname?: string;
    surname?: string;
    given_name?: string;
  }>;
  scopus_link_url?: string | null;
  open_access_flag?: boolean | null;
  data_source: string;
}

export interface ScopusYearCount {
  year: number;
  publications: number;
  citations?: number | null;
}

export interface ScopusSyncLogItem {
  id: string;
  scopus_profile_id?: string | null;
  scopus_author_id?: string | null;
  trigger_type: string;
  status: string;
  publications_fetched: number;
  publications_upserted: number;
  api_requests_made: number;
  retries_attempted: number;
  http_status?: number | null;
  rate_limit_limit?: number | null;
  rate_limit_remaining?: number | null;
  rate_limit_reset_at?: string | null;
  error_code?: string | null;
  error_message?: string | null;
  started_at: string;
  completed_at?: string | null;
}

export interface ScholarScopusDetail {
  profile_id?: string | null;
  scholar_id: string;
  scholar_name: string;
  target_type?: string;
  supervisor_id?: string | null;
  shared_with_supervisor?: boolean;
  shared_with_scholar?: boolean;
  verification_status: string;
  candidate_submitted_scopus_id?: string | null;
  candidate_submitted_at?: string | null;
  pending_review_scopus_id?: string | null;
  verified_scopus_id?: string | null;
  verified_at?: string | null;
  verification_notes?: string | null;
  possible_mismatch_warning?: string | null;
  scopus_author_name?: string | null;
  scopus_affiliation_name?: string | null;
  scopus_subject_areas: string[];
  scopus_profile_url?: string | null;
  orcid?: string | null;
  total_publications?: number | null;
  total_citations?: number | null;
  h_index?: number | null;
  metrics_entitlement_status: string;
  citations_entitlement_status: string;
  last_entitlement_note?: string | null;
  sync_status: string;
  last_sync_attempt_at?: string | null;
  last_successful_sync_at?: string | null;
  next_scheduled_sync_at?: string | null;
  last_sync_error?: string | null;
  is_public_enabled: boolean;
  is_public_visible: boolean;
  data_source: string;
  attribution: string;
  publications: ScopusPublicationItem[];
  yearly_trends: ScopusYearCount[];
  link_history: ScopusLinkHistoryItem[];
  sync_logs: ScopusSyncLogItem[];
}

export interface PublicResearcherSummary {
  scholar_id: string;
  full_name: string;
  directory_role?: string;
  supervisor_id?: string | null;
  designation?: string | null;
  department?: string | null;
  subject_name?: string | null;
  research_centre_name?: string | null;
  campus_or_college?: string | null;
  research_area?: string | null;
  research_status: string;
  supervisor_name?: string | null;
  scopus_author_id: string;
  scopus_profile_url?: string | null;
  orcid?: string | null;
  total_publications?: number | null;
  total_citations?: number | null;
  h_index?: number | null;
  last_successful_sync_at?: string | null;
  data_source: string;
  attribution: string;
}

export interface PublicResearcherProfile extends PublicResearcherSummary {
  scopus_indexed_publications?: number | null;
  total_all_publications?: number | null;
  scopus_subject_areas: string[];
  scopus_affiliation_name?: string | null;
  metrics_entitlement_status: string;
  citations_entitlement_status: string;
  annual_citations_available?: boolean;
  publications: ScopusPublicationItem[];
  yearly_trends: ScopusYearCount[];
  metric_snapshots?: Array<{
    snapshot_date: string;
    total_publications?: number | null;
    total_citations?: number | null;
    h_index?: number | null;
  }>;
  google_scholar_metrics?: {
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
    fetched_at: string;
  } | null;
}

export interface AnveshanScopusAnalytics {
  data_source: string;
  attribution: string;
  verified_researchers: number;
  shared_profiles_count?: number;
  pending_verification_researchers: number;
  synced_researchers: number;
  unique_publications: number;
  aggregate_citations: number;
  last_university_sync_at?: string | null;
  year_trends: ScopusYearCount[];
  h_index_distribution?: Array<{
    bucket: string;
    count: number;
  }>;
  researcher_metrics: Array<{
    scholar_id: string;
    scholar_name: string;
    directory_role?: string;
    scopus_author_id: string;
    subject_name?: string | null;
    research_centre_name?: string | null;
    supervisor_name?: string | null;
    total_publications: number;
    total_citations: number;
    h_index?: number | null;
    last_successful_sync_at?: string | null;
  }>;
  supervisor_outputs: Array<{
    supervisor_id: string;
    supervisor_name: string;
    designation?: string | null;
    research_centre_name?: string | null;
    verified_scholars_count: number;
    distinct_publications: number;
    distinct_citations: number;
  }>;
  centre_outputs: Array<{
    research_centre_id: string;
    research_centre_name: string;
    centre_code?: string | null;
    campus_or_college?: string | null;
    verified_scholars_count: number;
    distinct_publications: number;
    distinct_citations: number;
  }>;
  note: string;
}

export interface ScopusEntitlementStatusResponse {
  configured: boolean;
  has_inst_token: boolean;
  verified_at: string;
  endpoints: Record<string, string>;
  endpoint_details?: Record<
    string,
    {
      status: string;
      http_status?: number | null;
      elsevier_error_code?: string | null;
      detail?: string;
    }
  >;
  rate_limits?: Record<string, { limit?: number; remaining?: number; reset_at?: string | null }>;
  message?: string;
}
