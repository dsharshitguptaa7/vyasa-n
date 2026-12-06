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
