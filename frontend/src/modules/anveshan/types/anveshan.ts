export type {
  PhdPaginatedResponse,
  PhdResearchCentreType,
  PhdRoutingSubject,
} from '../../sama-veda/phd/types/phdTracking';
export * from './scholars';
export type { SupervisorScholarItem } from './scholars';
export * from './scopus';
export * from './publicRepository';
export * from './researchers';
import type {
  PhdResearchCentre as BaseResearchCentre,
  PhdResearchCentreDetail as BaseResearchCentreDetail,
  PhdSupervisor as BaseSupervisor,
} from '../../sama-veda/phd/types/phdTracking';
import type {
  ResearchCentreScholarItem,
  ResearchCentreScholarMetrics,
  SupervisorScholarItem,
  SupervisorScholarMetrics,
} from './scholars';

export interface PhdSupervisor extends BaseSupervisor {
  scholar_metrics?: SupervisorScholarMetrics;
  scopus_verification_status?: string | null;
  verified_scopus_id?: string | null;
  pending_scopus_id?: string | null;
  scopus_h_index?: number | null;
  scopus_total_publications?: number | null;
  scopus_total_citations?: number | null;
  scopus_shared_with_scholar?: boolean;
  is_public_visible?: boolean;
  public_slug?: string | null;
}

export interface AnveshanSupervisorDetail extends PhdSupervisor {
  currently_guided_scholars?: SupervisorScholarItem[];
  previously_guided_scholars?: SupervisorScholarItem[];
  completed_scholars?: SupervisorScholarItem[];
}

export interface PhdResearchCentre extends BaseResearchCentre {
  scholar_metrics?: ResearchCentreScholarMetrics;
}

export interface PhdResearchCentreDetail extends BaseResearchCentreDetail {
  scholar_metrics?: ResearchCentreScholarMetrics;
  scholars?: ResearchCentreScholarItem[];
}

export type ScholarReviewType = 'WRITTEN' | 'VIDEO';
export type ScholarReviewConsentStatus =
  | 'NOT_REQUESTED'
  | 'PENDING'
  | 'APPROVED'
  | 'DECLINED'
  | 'WITHDRAWN';
export type ScholarReviewVisibilityStatus = 'DRAFT' | 'PUBLISHED' | 'UNPUBLISHED';

export interface EligibleReviewScholar {
  applicant_profile_id: string | null;
  phd_candidate_id: string | null;
  full_name: string;
  registration_number?: string | null;
  department?: string | null;
  is_current: boolean;
  has_user_account: boolean;
}

export interface SupervisorScholarReview {
  id: string;
  supervisor_id: string;
  review_type: ScholarReviewType;
  title: string;
  content?: string | null;
  youtube_url?: string | null;
  youtube_video_id?: string | null;
  scholar_applicant_profile_id?: string | null;
  scholar_phd_candidate_id?: string | null;
  scholar_display_name?: string | null;
  scholar_verified_association: boolean;
  consent_status: ScholarReviewConsentStatus;
  visibility_status: ScholarReviewVisibilityStatus;
  consent_requested_at?: string | null;
  consent_responded_at?: string | null;
  published_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface SupervisorScholarReviewCreateInput {
  review_type: ScholarReviewType;
  title: string;
  content?: string | null;
  youtube_url?: string | null;
  scholar_applicant_profile_id?: string | null;
  scholar_phd_candidate_id?: string | null;
}

export interface SupervisorScholarReviewUpdateInput {
  title?: string;
  content?: string | null;
  youtube_url?: string | null;
  scholar_applicant_profile_id?: string | null;
  scholar_phd_candidate_id?: string | null;
}

export type ScholarConsentAuditAction =
  | 'CONSENT_REQUESTED'
  | 'CONSENT_APPROVED'
  | 'CONSENT_DECLINED'
  | 'CONSENT_WITHDRAWN';

export interface ScholarConsentAuditItem {
  id: string;
  review_id: string;
  action: ScholarConsentAuditAction;
  previous_consent_status?: ScholarReviewConsentStatus | null;
  new_consent_status: ScholarReviewConsentStatus;
  actor_user_id?: string | null;
  actor_role: 'SUPERVISOR' | 'SCHOLAR';
  notes?: string | null;
  created_at: string;
}

export interface ScholarConsentRequestItem {
  review_id: string;
  supervisor_id: string;
  supervisor_name: string;
  supervisor_designation?: string | null;
  review_type: ScholarReviewType;
  title: string;
  content?: string | null;
  youtube_url?: string | null;
  youtube_video_id?: string | null;
  consent_status: ScholarReviewConsentStatus;
  visibility_status: ScholarReviewVisibilityStatus;
  consent_requested_at?: string | null;
  consent_responded_at?: string | null;
  audit_history: ScholarConsentAuditItem[];
}

export interface PublicScholarReview {
  id: string;
  review_type: ScholarReviewType;
  title: string;
  content?: string | null;
  youtube_url?: string | null;
  youtube_video_id?: string | null;
  scholar_display_name?: string | null;
  scholar_verified_attribution: boolean;
  published_at?: string | null;
  created_at: string;
}
