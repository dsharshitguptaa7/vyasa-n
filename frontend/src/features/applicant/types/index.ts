export interface ApplicantProfileData {
  id: string;
  user_id: string;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  phone?: string | null;
  roles: string[];
  is_active: boolean;
  is_verified: boolean;
  phd_registration_number?: string | null;
  department?: string | null;
  subject_id?: string | null;
  subject_name?: string | null;
  scopus_author_id?: string | null;
  scopus_verification_status?: string | null;
  scopus_summary?: {
    verification_status?: string;
    candidate_submitted_scopus_id?: string | null;
    pending_review_scopus_id?: string | null;
    verified_scopus_id?: string | null;
    scopus_profile_url?: string | null;
    total_publications?: number | null;
    total_citations?: number | null;
    h_index?: number | null;
    last_successful_sync_at?: string | null;
    is_public_visible?: boolean;
  } | null;
  created_at: string;
}

export type ApplicantTabKey = 'overview' | 'academic' | 'pillars' | 'notifications' | 'account';
