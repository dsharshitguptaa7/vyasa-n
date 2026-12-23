import { config } from '../../../config';
import { apiClient } from '../../../services/apiClient';
import { authService } from '../../../services/authService';
import { ApiResponse } from '../../../types/api';
import type {
  BulkImportBatchDetail,
  BulkImportBatchListResponse,
  BulkImportEntityType,
  BulkImportExecutionResponse,
  BulkImportPreviewResponse,
} from '../types/bulkImport';
import type {
  EligibleReviewScholar,
  PublicScholarReview,
  ScholarConsentRequestItem,
  SupervisorScholarReview,
  SupervisorScholarReviewCreateInput,
  SupervisorScholarReviewUpdateInput,
} from '../types/anveshan';
import {
  AnveshanScopusAnalytics,
  AnveshanSupervisorDetail,
  AssignScholarSupervisorPayload,
  EditorCanonicalScholarSearchItem,
  EndScholarSupervisionPayload,
  GoogleScholarFetchPreview,
  ManagerPublicSettings,
  ManagerPublicSettingsUpdatePayload,
  ManagerSupervisorGovernance,
  PublicProfileDirectUpdatePayload,
  PublicProfileEditState,
  PublicProfileVerifyResponse,
  SupervisorFullEditorWorkspace,
  SupervisorProfileKeyIssued,
  SupervisorProfileKeyStatus,
  PaginatedResearchersResponse,
  PaginatedResearchScholarsResponse,
  PhdPaginatedResponse,
  PhdResearchCentre,
  PhdResearchCentreDetail,
  PhdResearchCentreType,
  PhdRoutingSubject,
  PhdSupervisor,
  PublicAnveshanRepository,
  PublicResearchCentre,
  PublicResearcherProfile,
  PublicResearcherSummary,
  PublicScholarCard,
  PublicScholarProfile,
  PublicSupervisorCard,
  PublicSupervisorProfile,
  ResearcherCategory,
  ResearcherProfileFull,
  ResearcherRepositoryAnalytics,
  ResearchScholarCreatePayload,
  SupervisionRole,
  ResearchScholarDetail,
  ResearchScholarUpdatePayload,
  ScholarScopusDetail,
  ScopusAuthorPreview,
  ScopusEntitlementStatusResponse,
  SuperannuationOverridePayload,
  SupervisorAccessStatus,
  SupervisorCredentialIssuance,
  SupervisorCvCompleteness,
  SupervisorDocument,
  SupervisorDocumentVersion,
  SupervisorSelfAccessStatus,
  SupervisorSelfProfile,
  SupervisorVaultCategory,
  ManagerDocumentReviewQueueItem,
} from '../types/anveshan';

const ANVESHAN_BASE = '/modules/anveshan';

function unwrap<T>(res: ApiResponse<T>, fallbackMsg = 'Empty response from server.'): T {
  if (res.data === undefined) {
    throw new Error(res.message || fallbackMsg);
  }
  return res.data;
}

export const anveshanService = {
  async listRoutingSubjects(activeOnly = true): Promise<PhdRoutingSubject[]> {
    const res = await apiClient.get<PhdRoutingSubject[]>(
      `${ANVESHAN_BASE}/routing/subjects?active_only=${activeOnly}`
    );
    return res.data || [];
  },

  async listResearchCentres(params?: {
    page?: number;
    page_size?: number;
    active_only?: boolean;
    search?: string;
    centre_type?: PhdResearchCentreType | '';
    campus?: string;
    without_supervisors_only?: boolean;
  }): Promise<PhdPaginatedResponse<PhdResearchCentre>> {
    const q = new URLSearchParams();
    if (params?.page) q.set('page', String(params.page));
    if (params?.page_size) q.set('page_size', String(params.page_size));
    if (params?.active_only !== undefined) q.set('active_only', String(params.active_only));
    if (params?.search) q.set('search', params.search);
    if (params?.centre_type) q.set('centre_type', params.centre_type);
    if (params?.campus) q.set('campus', params.campus);
    if (params?.without_supervisors_only !== undefined) {
      q.set('without_supervisors_only', String(params.without_supervisors_only));
    }
    const suffix = q.toString() ? `?${q.toString()}` : '';
    const res = await apiClient.get<PhdPaginatedResponse<PhdResearchCentre>>(
      `${ANVESHAN_BASE}/research-centres${suffix}`
    );
    return unwrap(res, 'Unable to load research centres.');
  },

  async getResearchCentre(centreId: string): Promise<PhdResearchCentreDetail> {
    const res = await apiClient.get<PhdResearchCentreDetail>(
      `${ANVESHAN_BASE}/research-centres/${centreId}`
    );
    return unwrap(res, 'Unable to load research centre profile.');
  },

  async createResearchCentre(payload: {
    centre_code?: string | null;
    name: string;
    centre_type: PhdResearchCentreType;
    city_or_campus?: string | null;
  }): Promise<PhdResearchCentre> {
    const res = await apiClient.post<PhdResearchCentre>(
      `${ANVESHAN_BASE}/research-centres`,
      payload
    );
    return unwrap(res, 'Unable to create research centre.');
  },

  async updateResearchCentre(
    centreId: string,
    payload: {
      centre_code?: string | null;
      name?: string;
      centre_type?: PhdResearchCentreType;
      city_or_campus?: string | null;
      is_active?: boolean;
    }
  ): Promise<PhdResearchCentre> {
    const res = await apiClient.patch<PhdResearchCentre>(
      `${ANVESHAN_BASE}/research-centres/${centreId}`,
      payload
    );
    return unwrap(res, 'Unable to update research centre.');
  },

  async setResearchCentreStatus(
    centreId: string,
    isActive: boolean
  ): Promise<PhdResearchCentre> {
    const res = await apiClient.patch<PhdResearchCentre>(
      `${ANVESHAN_BASE}/research-centres/${centreId}/status`,
      { is_active: isActive }
    );
    return unwrap(res, 'Unable to update research centre status.');
  },

  async deleteResearchCentre(
    centreId: string
  ): Promise<{ id: string; name: string; deleted: boolean; message: string }> {
    const res = await apiClient.delete<{ id: string; name: string; deleted: boolean; message: string }>(
      `${ANVESHAN_BASE}/research-centres/${centreId}`
    );
    return unwrap(res, 'Unable to delete research centre.');
  },

  async listSupervisors(params?: {
    page?: number;
    page_size?: number;
    active_only?: boolean;
    include_faculty_researchers?: boolean;
    subject_id?: string;
    research_centre_id?: string;
    campus?: string;
    search?: string;
  }): Promise<PhdPaginatedResponse<PhdSupervisor>> {
    const q = new URLSearchParams();
    if (params?.page) q.set('page', String(params.page));
    if (params?.page_size) q.set('page_size', String(params.page_size));
    if (params?.active_only !== undefined) q.set('active_only', String(params.active_only));
    if (params?.include_faculty_researchers) q.set('include_faculty_researchers', 'true');
    if (params?.subject_id) q.set('subject_id', params.subject_id);
    if (params?.research_centre_id) q.set('research_centre_id', params.research_centre_id);
    if (params?.campus) q.set('campus', params.campus);
    if (params?.search) q.set('search', params.search);
    const suffix = q.toString() ? `?${q.toString()}` : '';
    const res = await apiClient.get<PhdPaginatedResponse<PhdSupervisor>>(
      `${ANVESHAN_BASE}/supervisors${suffix}`
    );
    return unwrap(res, 'Unable to load supervisors.');
  },

  async getSupervisor(supervisorId: string): Promise<AnveshanSupervisorDetail> {
    const res = await apiClient.get<AnveshanSupervisorDetail>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}`
    );
    return unwrap(res, 'Unable to load supervisor profile.');
  },

  async createSupervisor(payload: {
    faculty_category?: 'SUPERVISOR' | 'FACULTY_RESEARCHER';
    full_name: string;
    designation?: string | null;
    employee_or_faculty_code?: string | null;
    date_of_birth?: string | null;
    date_of_superannuation?: string | null;
    superannuation_override_reason?: string | null;
    email?: string | null;
    phone?: string | null;
    subject_id?: string | null;
    subject_ids?: string[] | null;
    campus_or_college?: string | null;
    research_centre_id?: string | null;
    affiliation_name?: string | null;
    academic_qualifications?: string | null;
    research_expertise?: string | null;
    research_interests?: string | null;
    photo_url?: string | null;
  }): Promise<PhdSupervisor> {
    const res = await apiClient.post<PhdSupervisor>(`${ANVESHAN_BASE}/supervisors`, payload);
    return unwrap(res, 'Unable to create supervisor.');
  },

  async updateSupervisor(
    supervisorId: string,
    payload: {
      faculty_category?: 'SUPERVISOR' | 'FACULTY_RESEARCHER';
      full_name?: string;
      designation?: string | null;
      employee_or_faculty_code?: string | null;
      date_of_birth?: string | null;
      date_of_superannuation?: string | null;
      superannuation_override_reason?: string | null;
      clear_superannuation_override?: boolean;
      email?: string | null;
      phone?: string | null;
      subject_id?: string | null;
      subject_ids?: string[] | null;
      campus_or_college?: string | null;
      research_centre_id?: string | null;
      affiliation_name?: string | null;
      academic_qualifications?: string | null;
      research_expertise?: string | null;
      research_interests?: string | null;
      photo_url?: string | null;
      is_active?: boolean;
    }
  ): Promise<PhdSupervisor> {
    const res = await apiClient.patch<PhdSupervisor>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}`,
      payload
    );
    return unwrap(res, 'Unable to update supervisor.');
  },

  async listScholars(params?: {
    search?: string;
    subject_id?: string;
    research_centre_id?: string;
    campus?: string;
    supervisor_id?: string;
    research_status?: string;
    registration_year?: number;
    include_incomplete?: boolean;
    page?: number;
    page_size?: number;
  }): Promise<PaginatedResearchScholarsResponse> {
    const q = new URLSearchParams();
    if (params?.search) q.set('search', params.search);
    if (params?.subject_id) q.set('subject_id', params.subject_id);
    if (params?.research_centre_id) q.set('research_centre_id', params.research_centre_id);
    if (params?.campus) q.set('campus', params.campus);
    if (params?.supervisor_id) q.set('supervisor_id', params.supervisor_id);
    if (params?.research_status) q.set('research_status', params.research_status);
    if (params?.registration_year) q.set('registration_year', String(params.registration_year));
    if (params?.include_incomplete) q.set('include_incomplete', 'true');
    if (params?.page) q.set('page', String(params.page));
    if (params?.page_size) q.set('page_size', String(params.page_size));
    const suffix = q.toString() ? `?${q.toString()}` : '';
    const res = await apiClient.get<PaginatedResearchScholarsResponse>(
      `${ANVESHAN_BASE}/scholars${suffix}`
    );
    return unwrap(res, 'Unable to load research scholars.');
  },

  async getScholarDetail(scholarId: string): Promise<ResearchScholarDetail> {
    const res = await apiClient.get<ResearchScholarDetail>(
      `${ANVESHAN_BASE}/scholars/${scholarId}`
    );
    return unwrap(res, 'Unable to load research scholar profile.');
  },

  async updateScholar(
    scholarId: string,
    payload: ResearchScholarUpdatePayload
  ): Promise<ResearchScholarDetail> {
    const res = await apiClient.patch<ResearchScholarDetail>(
      `${ANVESHAN_BASE}/scholars/${scholarId}`,
      payload
    );
    return unwrap(res, 'Unable to update research scholar details.');
  },

  async assignScholarSupervisor(
    scholarId: string,
    payload: AssignScholarSupervisorPayload
  ): Promise<ResearchScholarDetail> {
    const res = await apiClient.post<ResearchScholarDetail>(
      `${ANVESHAN_BASE}/scholars/${scholarId}/assign-supervisor`,
      payload
    );
    return unwrap(res, 'Unable to update research supervisor assignment.');
  },

  async createScholar(payload: ResearchScholarCreatePayload): Promise<ResearchScholarDetail> {
    const res = await apiClient.post<ResearchScholarDetail>(`${ANVESHAN_BASE}/scholars`, payload);
    return unwrap(res, 'Unable to register research scholar.');
  },

  async endScholarSupervision(
    scholarId: string,
    payload: EndScholarSupervisionPayload
  ): Promise<ResearchScholarDetail> {
    const res = await apiClient.post<ResearchScholarDetail>(
      `${ANVESHAN_BASE}/scholars/${scholarId}/end-supervision`,
      payload
    );
    return unwrap(res, 'Unable to end scholar supervision.');
  },

  // Centralized Researcher Repository & Superannuation Governance
  async listResearchers(params?: {
    category?: 'ALL' | ResearcherCategory;
    search?: string;
    department?: string;
    designation?: string;
    research_centre_id?: string;
    research_area?: string;
    scopus_status?: string;
    visibility?: string;
    active_only?: boolean;
    include_incomplete?: boolean;
    page?: number;
    page_size?: number;
  }): Promise<PaginatedResearchersResponse> {
    const q = new URLSearchParams();
    if (params?.category && params.category !== 'ALL') q.set('category', params.category);
    if (params?.search) q.set('search', params.search);
    if (params?.department) q.set('department', params.department);
    if (params?.designation) q.set('designation', params.designation);
    if (params?.research_centre_id) q.set('research_centre_id', params.research_centre_id);
    if (params?.research_area) q.set('research_area', params.research_area);
    if (params?.scopus_status && params.scopus_status !== 'ALL') q.set('scopus_status', params.scopus_status);
    if (params?.visibility && params.visibility !== 'ALL') q.set('visibility', params.visibility);
    if (params?.active_only !== undefined) q.set('active_only', String(params.active_only));
    if (params?.include_incomplete) q.set('include_incomplete', 'true');
    if (params?.page) q.set('page', String(params.page));
    if (params?.page_size) q.set('page_size', String(params.page_size));
    const suffix = q.toString() ? `?${q.toString()}` : '';
    const res = await apiClient.get<PaginatedResearchersResponse>(
      `${ANVESHAN_BASE}/researchers${suffix}`
    );
    return unwrap(res, 'Unable to load Researcher Repository.');
  },

  async getResearcherAnalytics(): Promise<ResearcherRepositoryAnalytics> {
    const res = await apiClient.get<ResearcherRepositoryAnalytics>(
      `${ANVESHAN_BASE}/researchers/analytics`
    );
    return unwrap(res, 'Unable to load repository analytics.');
  },

  async getResearcherFullProfile(
    category: ResearcherCategory,
    entityId: string
  ): Promise<ResearcherProfileFull> {
    const res = await apiClient.get<ResearcherProfileFull>(
      `${ANVESHAN_BASE}/researchers/${category}/${entityId}`
    );
    return unwrap(res, 'Unable to load researcher profile.');
  },

  async overrideFacultySuperannuation(
    supervisorId: string,
    payload: SuperannuationOverridePayload
  ): Promise<ResearcherProfileFull> {
    const res = await apiClient.post<ResearcherProfileFull>(
      `${ANVESHAN_BASE}/researchers/faculty/${supervisorId}/superannuation-override`,
      payload
    );
    return unwrap(res, 'Unable to save superannuation override.');
  },

  async clearFacultySuperannuationOverride(supervisorId: string): Promise<ResearcherProfileFull> {
    const res = await apiClient.post<ResearcherProfileFull>(
      `${ANVESHAN_BASE}/researchers/faculty/${supervisorId}/superannuation-clear-override`,
      {}
    );
    return unwrap(res, 'Unable to clear superannuation override.');
  },

  // Scopus Integration & Analytics
  async lookupScopusAuthor(
    scopusAuthorId: string,
    target?: string | { scholarId?: string; supervisorId?: string }
  ): Promise<ScopusAuthorPreview> {
    const q = new URLSearchParams({ scopus_author_id: scopusAuthorId });
    if (typeof target === 'string' && target) {
      q.set('scholar_id', target);
    } else if (target && typeof target === 'object') {
      if (target.scholarId) q.set('scholar_id', target.scholarId);
      if (target.supervisorId) q.set('supervisor_id', target.supervisorId);
    }
    const res = await apiClient.get<ScopusAuthorPreview>(`${ANVESHAN_BASE}/scopus/lookup?${q.toString()}`);
    return unwrap(res, 'Unable to look up Scopus Author profile.');
  },

  async getScholarScopus(scholarId: string): Promise<ScholarScopusDetail> {
    const res = await apiClient.get<ScholarScopusDetail>(`${ANVESHAN_BASE}/scholars/${scholarId}/scopus`);
    return unwrap(res, 'Unable to load scholar Scopus profile.');
  },

  async linkScholarScopus(
    scholarId: string,
    payload: { scopus_author_id: string; verify_immediately?: boolean; is_public_enabled?: boolean; notes?: string }
  ): Promise<ScholarScopusDetail> {
    const res = await apiClient.post<ScholarScopusDetail>(
      `${ANVESHAN_BASE}/scholars/${scholarId}/scopus/link`,
      payload
    );
    return unwrap(res, 'Unable to link Scopus Author ID.');
  },

  async verifyScholarScopus(
    scholarId: string,
    payload: { approve: boolean; is_public_enabled?: boolean; notes?: string }
  ): Promise<ScholarScopusDetail> {
    const res = await apiClient.post<ScholarScopusDetail>(
      `${ANVESHAN_BASE}/scholars/${scholarId}/scopus/verify`,
      payload
    );
    return unwrap(res, 'Unable to verify Scopus Author ID.');
  },

  async unlinkScholarScopus(scholarId: string, reason?: string): Promise<ScholarScopusDetail> {
    const res = await apiClient.post<ScholarScopusDetail>(
      `${ANVESHAN_BASE}/scholars/${scholarId}/scopus/unlink`,
      { reason: reason || null }
    );
    return unwrap(res, 'Unable to unlink Scopus Author ID.');
  },

  async syncScholarScopus(scholarId: string): Promise<ScholarScopusDetail> {
    const res = await apiClient.post<ScholarScopusDetail>(
      `${ANVESHAN_BASE}/scholars/${scholarId}/scopus/sync`,
      {}
    );
    return unwrap(res, 'Unable to synchronize Scopus publications.');
  },

  async getSupervisorScopus(supervisorId: string): Promise<ScholarScopusDetail> {
    const res = await apiClient.get<ScholarScopusDetail>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}/scopus`
    );
    return unwrap(res, 'Unable to load supervisor Scopus profile.');
  },

  async linkSupervisorScopus(
    supervisorId: string,
    payload: { scopus_author_id: string; verify_immediately?: boolean; is_public_enabled?: boolean; notes?: string }
  ): Promise<ScholarScopusDetail> {
    const res = await apiClient.post<ScholarScopusDetail>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}/scopus/link`,
      payload
    );
    return unwrap(res, 'Unable to link Supervisor Scopus Author ID.');
  },

  async verifySupervisorScopus(
    supervisorId: string,
    payload: { approve: boolean; is_public_enabled?: boolean; notes?: string }
  ): Promise<ScholarScopusDetail> {
    const res = await apiClient.post<ScholarScopusDetail>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}/scopus/verify`,
      payload
    );
    return unwrap(res, 'Unable to verify Supervisor Scopus Author ID.');
  },

  async unlinkSupervisorScopus(supervisorId: string, reason?: string): Promise<ScholarScopusDetail> {
    const res = await apiClient.post<ScholarScopusDetail>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}/scopus/unlink`,
      { reason: reason || null }
    );
    return unwrap(res, 'Unable to unlink Supervisor Scopus Author ID.');
  },

  async syncSupervisorScopus(supervisorId: string): Promise<ScholarScopusDetail> {
    const res = await apiClient.post<ScholarScopusDetail>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}/scopus/sync`,
      {}
    );
    return unwrap(res, 'Unable to synchronize Supervisor Scopus publications.');
  },

  async getScopusAnalytics(): Promise<AnveshanScopusAnalytics> {
    const res = await apiClient.get<AnveshanScopusAnalytics>(`${ANVESHAN_BASE}/scopus/analytics`);
    return unwrap(res, 'Unable to load ANVESHAN research analytics.');
  },

  async checkScopusEntitlements(probeAuthorId?: string): Promise<ScopusEntitlementStatusResponse> {
    const q = probeAuthorId ? `?probe_author_id=${encodeURIComponent(probeAuthorId)}` : '';
    const res = await apiClient.get<ScopusEntitlementStatusResponse>(
      `${ANVESHAN_BASE}/scopus/entitlements${q}`
    );
    return unwrap(res, 'Unable to verify Scopus API entitlements.');
  },

  async triggerWeeklyScopusSync(): Promise<{ status: string; processed: number; succeeded?: number; failed?: number; rate_limited?: number }> {
    const res = await apiClient.post<{ status: string; processed: number; succeeded?: number; failed?: number; rate_limited?: number }>(
      `${ANVESHAN_BASE}/scopus/sync-weekly`,
      {}
    );
    return unwrap(res, 'Unable to run weekly Scopus sync.');
  },

  async listPublicResearchers(params?: {
    search?: string;
    subject?: string;
    research_centre_id?: string;
  }): Promise<PublicResearcherSummary[]> {
    const q = new URLSearchParams();
    if (params?.search) q.set('search', params.search);
    if (params?.subject) q.set('subject', params.subject);
    if (params?.research_centre_id) q.set('research_centre_id', params.research_centre_id);
    const suffix = q.toString() ? `?${q.toString()}` : '';
    const res = await apiClient.get<PublicResearcherSummary[]>(`${ANVESHAN_BASE}/public/researchers${suffix}`);
    return res.data || [];
  },

  async getPublicResearcherProfile(scholarId: string): Promise<PublicResearcherProfile> {
    const res = await apiClient.get<PublicResearcherProfile>(
      `${ANVESHAN_BASE}/public/researchers/${scholarId}`
    );
    return unwrap(res, 'Unable to load public researcher profile.');
  },

  // Manager Public Directory Visibility Controls
  async getSupervisorPublicGovernance(supervisorId: string): Promise<ManagerSupervisorGovernance> {
    const res = await apiClient.get<ManagerSupervisorGovernance>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}/public-governance`
    );
    return unwrap(res, 'Unable to load supervisor public governance.');
  },

  async getSupervisorPublicSettings(supervisorId: string): Promise<ManagerPublicSettings> {
    const res = await apiClient.get<ManagerPublicSettings>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}/public-settings`
    );
    return unwrap(res, 'Unable to load supervisor public settings.');
  },

  async updateSupervisorPublicSettings(
    supervisorId: string,
    payload: ManagerPublicSettingsUpdatePayload
  ): Promise<ManagerPublicSettings> {
    const res = await apiClient.patch<ManagerPublicSettings>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}/public-settings`,
      payload
    );
    return unwrap(res, 'Unable to update supervisor public visibility.');
  },

  async getScholarPublicSettings(scholarId: string): Promise<ManagerPublicSettings> {
    const res = await apiClient.get<ManagerPublicSettings>(
      `${ANVESHAN_BASE}/scholars/${scholarId}/public-settings`
    );
    return unwrap(res, 'Unable to load scholar public settings.');
  },

  async updateScholarPublicSettings(
    scholarId: string,
    payload: ManagerPublicSettingsUpdatePayload
  ): Promise<ManagerPublicSettings> {
    const res = await apiClient.patch<ManagerPublicSettings>(
      `${ANVESHAN_BASE}/scholars/${scholarId}/public-settings`,
      payload
    );
    return unwrap(res, 'Unable to update scholar public visibility.');
  },

  // Public ANVESHAN Repository & Directories (Privacy-Safe, No Auth Required)
  async getPublicRepository(params?: {
    search?: string;
    subject?: string;
    research_centre_id?: string;
    campus?: string;
    year?: number;
    scopus_verified_only?: boolean;
  }): Promise<PublicAnveshanRepository> {
    const q = new URLSearchParams();
    if (params?.search) q.set('search', params.search);
    if (params?.subject) q.set('subject', params.subject);
    if (params?.research_centre_id) q.set('research_centre_id', params.research_centre_id);
    if (params?.campus) q.set('campus', params.campus);
    if (params?.year) q.set('year', String(params.year));
    if (params?.scopus_verified_only) q.set('scopus_verified_only', 'true');
    const suffix = q.toString() ? `?${q.toString()}` : '';
    const res = await apiClient.get<PublicAnveshanRepository>(
      `${ANVESHAN_BASE}/public/repository${suffix}`
    );
    return unwrap(res, 'Unable to load ANVESHAN public repository.');
  },

  async listPublicCentres(): Promise<PublicResearchCentre[]> {
    const res = await apiClient.get<PublicResearchCentre[]>(`${ANVESHAN_BASE}/public/centres`);
    return res.data || [];
  },

  async listPublicSupervisors(params?: {
    search?: string;
    subject?: string;
    research_centre_id?: string;
    campus?: string;
    scopus_verified_only?: boolean;
  }): Promise<PublicSupervisorCard[]> {
    const q = new URLSearchParams();
    if (params?.search) q.set('search', params.search);
    if (params?.subject) q.set('subject', params.subject);
    if (params?.research_centre_id) q.set('research_centre_id', params.research_centre_id);
    if (params?.campus) q.set('campus', params.campus);
    if (params?.scopus_verified_only) q.set('scopus_verified_only', 'true');
    const suffix = q.toString() ? `?${q.toString()}` : '';
    const res = await apiClient.get<PublicSupervisorCard[]>(
      `${ANVESHAN_BASE}/public/supervisors${suffix}`
    );
    return res.data || [];
  },

  async getPublicSupervisorProfile(idOrSlug: string): Promise<PublicSupervisorProfile> {
    const res = await apiClient.get<PublicSupervisorProfile>(
      `${ANVESHAN_BASE}/public/supervisors/${encodeURIComponent(idOrSlug)}`
    );
    return unwrap(res, 'Public supervisor profile unavailable.');
  },

  async listPublicScholars(params?: {
    search?: string;
    subject?: string;
    research_centre_id?: string;
    research_status?: string;
    year?: number | string;
    scopus_verified_only?: boolean;
  }): Promise<PublicScholarCard[]> {
    const q = new URLSearchParams();
    if (params?.search) q.set('search', params.search);
    if (params?.subject) q.set('subject', params.subject);
    if (params?.research_centre_id) q.set('research_centre_id', params.research_centre_id);
    if (params?.research_status) q.set('research_status', params.research_status);
    if (params?.year) q.set('year', String(params.year));
    if (params?.scopus_verified_only) q.set('scopus_verified_only', 'true');
    const suffix = q.toString() ? `?${q.toString()}` : '';
    const res = await apiClient.get<PublicScholarCard[]>(
      `${ANVESHAN_BASE}/public/scholars${suffix}`
    );
    return res.data || [];
  },

  async getPublicScholarProfile(idOrSlug: string): Promise<PublicScholarProfile> {
    const res = await apiClient.get<PublicScholarProfile>(
      `${ANVESHAN_BASE}/public/scholars/${encodeURIComponent(idOrSlug)}`
    );
    return unwrap(res, 'Public research scholar profile unavailable.');
  },

  async listPublicFacultyResearchers(params?: {
    search?: string;
    subject?: string;
    research_centre_id?: string;
    campus?: string;
    scopus_verified_only?: boolean;
  }): Promise<PublicSupervisorCard[]> {
    const q = new URLSearchParams();
    if (params?.search) q.set('search', params.search);
    if (params?.subject) q.set('subject', params.subject);
    if (params?.research_centre_id) q.set('research_centre_id', params.research_centre_id);
    if (params?.campus) q.set('campus', params.campus);
    if (params?.scopus_verified_only) q.set('scopus_verified_only', 'true');
    const suffix = q.toString() ? `?${q.toString()}` : '';
    const res = await apiClient.get<PublicSupervisorCard[]>(
      `${ANVESHAN_BASE}/public/faculty-researchers${suffix}`
    );
    return res.data || [];
  },

  async getPublicFacultyResearcherProfile(idOrSlug: string): Promise<PublicSupervisorProfile> {
    const res = await apiClient.get<PublicSupervisorProfile>(
      `${ANVESHAN_BASE}/public/faculty-researchers/${encodeURIComponent(idOrSlug)}`
    );
    return unwrap(res, 'Public faculty researcher profile unavailable.');
  },

  // Phase 1: Supervisor Self-Service Access & Scoped Profile APIs
  async getSupervisorSelfServiceStatus(supervisorId: string): Promise<SupervisorAccessStatus> {
    const res = await apiClient.get<SupervisorAccessStatus>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}/self-service`
    );
    return unwrap(res, 'Unable to load Supervisor self-service status.');
  },

  async enableSupervisorSelfService(
    supervisorId: string,
    payload: { alternate_email?: string | null; notes?: string | null }
  ): Promise<SupervisorCredentialIssuance> {
    const res = await apiClient.post<SupervisorCredentialIssuance>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}/self-service/enable`,
      payload
    );
    return unwrap(res, 'Unable to enable Supervisor self-service access.');
  },

  async reissueSupervisorCredential(
    supervisorId: string,
    reason: string
  ): Promise<SupervisorCredentialIssuance> {
    const res = await apiClient.post<SupervisorCredentialIssuance>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}/self-service/reissue`,
      { reason }
    );
    return unwrap(res, 'Unable to reissue Supervisor credential.');
  },

  async suspendSupervisorSelfService(
    supervisorId: string,
    reason: string
  ): Promise<SupervisorAccessStatus> {
    const res = await apiClient.post<SupervisorAccessStatus>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}/self-service/suspend`,
      { reason }
    );
    return unwrap(res, 'Unable to suspend Supervisor self-service access.');
  },

  async restoreSupervisorSelfService(
    supervisorId: string,
    reason: string
  ): Promise<SupervisorAccessStatus> {
    const res = await apiClient.post<SupervisorAccessStatus>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}/self-service/restore`,
      { reason }
    );
    return unwrap(res, 'Unable to restore Supervisor self-service access.');
  },

  async revokeSupervisorSelfService(
    supervisorId: string,
    reason: string
  ): Promise<SupervisorAccessStatus> {
    const res = await apiClient.post<SupervisorAccessStatus>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}/self-service/revoke`,
      { reason }
    );
    return unwrap(res, 'Unable to revoke Supervisor self-service access.');
  },

  async getAuthenticatedSupervisorProfile(): Promise<SupervisorSelfProfile> {
    const res = await apiClient.get<SupervisorSelfProfile>(`${ANVESHAN_BASE}/supervisor/me`);
    return unwrap(res, 'Unable to load Supervisor profile.');
  },

  async getAuthenticatedSupervisorAccessStatus(): Promise<SupervisorSelfAccessStatus> {
    const res = await apiClient.get<SupervisorSelfAccessStatus>(
      `${ANVESHAN_BASE}/supervisor/me/access-status`
    );
    return unwrap(res, 'Unable to load Supervisor account status.');
  },

  // Phase 2: Supervisor Photo, Academic CV & Document Vault
  async getSupervisorPhotoStatus(): Promise<SupervisorDocument | null> {
    const res = await apiClient.get<SupervisorDocument | null>(
      `${ANVESHAN_BASE}/supervisor/me/photo/status`
    );
    return res.data ?? null;
  },

  async uploadSupervisorPhoto(file: File): Promise<SupervisorDocument> {
    const form = new FormData();
    form.append('file', file);
    const res = await apiClient.post<SupervisorDocument>(
      `${ANVESHAN_BASE}/supervisor/me/photo`,
      form
    );
    return unwrap(res, 'Unable to upload profile photograph.');
  },

  async setSupervisorPhotoVisibility(is_photo_public: boolean): Promise<SupervisorDocument> {
    const res = await apiClient.patch<SupervisorDocument>(
      `${ANVESHAN_BASE}/supervisor/me/photo/visibility`,
      { is_photo_public }
    );
    return unwrap(res, 'Unable to update photograph visibility.');
  },

  async getSupervisorCv(): Promise<SupervisorDocument | null> {
    const res = await apiClient.get<SupervisorDocument | null>(`${ANVESHAN_BASE}/supervisor/me/cv`);
    return res.data ?? null;
  },

  async uploadSupervisorCv(file: File, notes?: string): Promise<SupervisorDocument> {
    const form = new FormData();
    form.append('file', file);
    if (notes) form.append('notes', notes);
    const res = await apiClient.post<SupervisorDocument>(`${ANVESHAN_BASE}/supervisor/me/cv`, form);
    return unwrap(res, 'Unable to upload Academic CV.');
  },

  async getSupervisorCvCompleteness(): Promise<SupervisorCvCompleteness> {
    const res = await apiClient.get<SupervisorCvCompleteness>(
      `${ANVESHAN_BASE}/supervisor/me/cv/completeness`
    );
    return unwrap(res, 'Unable to load Academic CV completeness summary.');
  },

  async fetchSupervisorGeneratedCvBlob(download = false): Promise<Blob> {
    const token = authService.getToken();
    const url = `${config.apiBaseUrl}${ANVESHAN_BASE}/supervisor/me/cv/generated-preview${download ? '?download=true' : ''}`;
    const resp = await fetch(url, {
      method: 'GET',
      credentials: 'include',
      cache: 'no-store',
      headers: token ? { Authorization: `Bearer ${token}` } : undefined,
    });
    if (!resp.ok) {
      throw new Error(`Failed to generate Academic CV PDF (HTTP ${resp.status}).`);
    }
    return await resp.blob();
  },

  async publishSupervisorGeneratedCv(notes?: string): Promise<SupervisorDocument> {
    const res = await apiClient.post<SupervisorDocument>(
      `${ANVESHAN_BASE}/supervisor/me/cv/publish-generated`,
      notes ? { notes } : {}
    );
    return unwrap(res, 'Unable to publish generated Academic CV.');
  },

  async getEditorCvCompleteness(): Promise<SupervisorCvCompleteness> {
    const res = await apiClient.get<SupervisorCvCompleteness>(
      `${ANVESHAN_BASE}/public/profile-editor/cv-completeness`
    );
    return unwrap(res, 'Unable to load Academic CV completeness summary.');
  },

  async publishEditorGeneratedCv(
    csrfToken: string,
    notes?: string
  ): Promise<SupervisorFullEditorWorkspace> {
    const res = await apiClient.post<SupervisorFullEditorWorkspace>(
      `${ANVESHAN_BASE}/public/profile-editor/publish-generated-cv`,
      notes ? { notes } : {},
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to publish generated Academic CV.');
  },

  async fetchEditorGoogleScholarMetrics(
    csrfToken: string,
    googleScholarUrl: string
  ): Promise<GoogleScholarFetchPreview> {
    const res = await apiClient.post<GoogleScholarFetchPreview>(
      `${ANVESHAN_BASE}/public/profile-editor/google-scholar/fetch`,
      { google_scholar_url: googleScholarUrl },
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to retrieve Google Scholar metrics.');
  },

  async saveEditorGoogleScholarMetrics(
    csrfToken: string,
    payload: {
      google_scholar_url: string;
      h_index_all?: number | null;
      h_index_since_2021?: number | null;
      citations_all?: number | null;
      citations_since_2021?: number | null;
      i10_index_all?: number | null;
      i10_index_since_2021?: number | null;
      retrieval_method: 'AUTOMATICALLY_FETCHED' | 'SELF_REPORTED';
      confirmed_by_supervisor: boolean;
    }
  ): Promise<SupervisorFullEditorWorkspace> {
    const res = await apiClient.post<SupervisorFullEditorWorkspace>(
      `${ANVESHAN_BASE}/public/profile-editor/google-scholar/save`,
      payload,
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to save Google Scholar metrics snapshot.');
  },

  async setEditorCvVisibility(
    csrfToken: string,
    isPublicOptedIn: boolean
  ): Promise<SupervisorFullEditorWorkspace> {
    const res = await apiClient.patch<SupervisorFullEditorWorkspace>(
      `${ANVESHAN_BASE}/public/profile-editor/cv/visibility`,
      { is_public_opted_in: isPublicOptedIn },
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to update Academic CV public visibility.');
  },

  async submitSupervisorCvVersion(versionId: string): Promise<SupervisorDocumentVersion> {
    const res = await apiClient.post<SupervisorDocumentVersion>(
      `${ANVESHAN_BASE}/supervisor/me/cv/versions/${versionId}/submit`,
      {}
    );
    return unwrap(res, 'Unable to submit Academic CV for review.');
  },

  async setSupervisorCvVisibility(is_public_opted_in: boolean): Promise<SupervisorDocument> {
    const res = await apiClient.patch<SupervisorDocument>(
      `${ANVESHAN_BASE}/supervisor/me/cv/visibility`,
      { is_public_opted_in }
    );
    return unwrap(res, 'Unable to update Academic CV visibility.');
  },

  async listSupervisorVaultDocuments(
    category?: SupervisorVaultCategory
  ): Promise<SupervisorDocument[]> {
    const qs = category ? `?category=${encodeURIComponent(category)}` : '';
    const res = await apiClient.get<SupervisorDocument[]>(
      `${ANVESHAN_BASE}/supervisor/me/vault/documents${qs}`
    );
    return res.data ?? [];
  },

  async createSupervisorVaultDocument(
    category: SupervisorVaultCategory,
    title: string,
    description: string,
    file: File
  ): Promise<SupervisorDocument> {
    const form = new FormData();
    form.append('category', category);
    form.append('title', title);
    if (description.trim()) form.append('description', description.trim());
    form.append('file', file);
    const res = await apiClient.post<SupervisorDocument>(
      `${ANVESHAN_BASE}/supervisor/me/vault/documents`,
      form
    );
    return unwrap(res, 'Unable to upload vault document.');
  },

  async uploadSupervisorVaultReplacement(
    documentId: string,
    file: File,
    notes?: string
  ): Promise<SupervisorDocument> {
    const form = new FormData();
    form.append('file', file);
    if (notes) form.append('notes', notes);
    const res = await apiClient.post<SupervisorDocument>(
      `${ANVESHAN_BASE}/supervisor/me/vault/documents/${documentId}/versions`,
      form
    );
    return unwrap(res, 'Unable to upload replacement version.');
  },

  async submitSupervisorVaultVersion(
    documentId: string,
    versionId: string
  ): Promise<SupervisorDocumentVersion> {
    const res = await apiClient.post<SupervisorDocumentVersion>(
      `${ANVESHAN_BASE}/supervisor/me/vault/documents/${documentId}/versions/${versionId}/submit`,
      {}
    );
    return unwrap(res, 'Unable to submit vault document for review.');
  },

  async listDocumentReviewQueue(params?: {
    review_status?: string;
    document_kind?: string;
    category?: string;
    supervisor_id?: string;
  }): Promise<ManagerDocumentReviewQueueItem[]> {
    const q = new URLSearchParams();
    if (params?.review_status) q.set('review_status', params.review_status);
    if (params?.document_kind) q.set('document_kind', params.document_kind);
    if (params?.category) q.set('category', params.category);
    if (params?.supervisor_id) q.set('supervisor_id', params.supervisor_id);
    const qs = q.toString() ? `?${q.toString()}` : '';
    const res = await apiClient.get<ManagerDocumentReviewQueueItem[]>(
      `${ANVESHAN_BASE}/documents/review-queue${qs}`
    );
    return res.data ?? [];
  },

  async approveDocumentVersion(
    versionId: string,
    comment?: string
  ): Promise<ManagerDocumentReviewQueueItem> {
    const res = await apiClient.post<ManagerDocumentReviewQueueItem>(
      `${ANVESHAN_BASE}/documents/versions/${versionId}/approve`,
      { comment: comment?.trim() || null }
    );
    return unwrap(res, 'Unable to approve document version.');
  },

  async rejectDocumentVersion(
    versionId: string,
    reason: string
  ): Promise<ManagerDocumentReviewQueueItem> {
    const res = await apiClient.post<ManagerDocumentReviewQueueItem>(
      `${ANVESHAN_BASE}/documents/versions/${versionId}/reject`,
      { reason }
    );
    return unwrap(res, 'Unable to reject document version.');
  },

  async requestCorrectionsDocumentVersion(
    versionId: string,
    reason: string
  ): Promise<ManagerDocumentReviewQueueItem> {
    const res = await apiClient.post<ManagerDocumentReviewQueueItem>(
      `${ANVESHAN_BASE}/documents/versions/${versionId}/request-corrections`,
      { reason }
    );
    return unwrap(res, 'Unable to request document corrections.');
  },

  async archiveDocumentVersion(
    versionId: string,
    reason: string
  ): Promise<ManagerDocumentReviewQueueItem> {
    const res = await apiClient.post<ManagerDocumentReviewQueueItem>(
      `${ANVESHAN_BASE}/documents/versions/${versionId}/archive`,
      { reason }
    );
    return unwrap(res, 'Unable to archive approved document version.');
  },

  async getSupervisorProfileKeyStatus(
    supervisorId: string
  ): Promise<SupervisorProfileKeyStatus> {
    const res = await apiClient.get<SupervisorProfileKeyStatus>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}/profile-key`
    );
    return unwrap(res, 'Unable to load Supervisor profile Secret Key status.');
  },

  async generateSupervisorProfileKey(
    supervisorId: string
  ): Promise<SupervisorProfileKeyIssued> {
    const res = await apiClient.post<SupervisorProfileKeyIssued>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}/profile-key/generate`,
      {}
    );
    return unwrap(res, 'Unable to generate Supervisor profile Secret Key.');
  },

  async regenerateSupervisorProfileKey(
    supervisorId: string
  ): Promise<SupervisorProfileKeyIssued> {
    const res = await apiClient.post<SupervisorProfileKeyIssued>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}/profile-key/regenerate`,
      {}
    );
    return unwrap(res, 'Unable to regenerate Supervisor profile Secret Key.');
  },

  async revokeSupervisorProfileKey(
    supervisorId: string
  ): Promise<SupervisorProfileKeyStatus> {
    const res = await apiClient.post<SupervisorProfileKeyStatus>(
      `${ANVESHAN_BASE}/supervisors/${supervisorId}/profile-key/revoke`,
      {}
    );
    return unwrap(res, 'Unable to revoke Supervisor profile Secret Key.');
  },

  async verifyPublicSupervisorProfileKey(
    idOrSlug: string,
    payload: { employee_id: string; secret_key: string }
  ): Promise<PublicProfileVerifyResponse> {
    const res = await apiClient.post<PublicProfileVerifyResponse>(
      `${ANVESHAN_BASE}/public/supervisors/${encodeURIComponent(idOrSlug)}/verify-profile-key`,
      payload
    );
    return unwrap(res, 'Identity verification failed.');
  },

  async getPublicProfileEditorSession(
    csrfToken: string
  ): Promise<PublicProfileEditState> {
    const res = await apiClient.get<PublicProfileEditState>(
      `${ANVESHAN_BASE}/public/profile-editor/session`,
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Profile editing session unavailable.');
  },

  async updatePublicProfileDirect(
    csrfToken: string,
    payload: PublicProfileDirectUpdatePayload
  ): Promise<PublicProfileEditState> {
    const res = await apiClient.patch<PublicProfileEditState>(
      `${ANVESHAN_BASE}/public/profile-editor/profile`,
      payload,
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to save academic profile updates.');
  },

  async logoutPublicProfileEditorSession(csrfToken: string): Promise<void> {
    await apiClient.post<{ closed: boolean }>(
      `${ANVESHAN_BASE}/public/profile-editor/logout`,
      {},
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
  },

  async getFullProfileEditorWorkspace(
    csrfToken: string
  ): Promise<SupervisorFullEditorWorkspace> {
    const res = await apiClient.get<SupervisorFullEditorWorkspace>(
      `${ANVESHAN_BASE}/public/profile-editor/workspace`,
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to load supervisor profile editor workspace.');
  },

  async patchEditorSection<TPayload extends Record<string, unknown>>(
    csrfToken: string,
    sectionPath: 'basic' | 'research-areas' | 'identifiers' | 'achievements',
    payload: TPayload
  ): Promise<SupervisorFullEditorWorkspace> {
    const res = await apiClient.patch<SupervisorFullEditorWorkspace>(
      `${ANVESHAN_BASE}/public/profile-editor/${sectionPath}`,
      payload,
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to save profile section.');
  },

  async uploadEditorPhoto(
    csrfToken: string,
    file: File
  ): Promise<SupervisorFullEditorWorkspace> {
    const form = new FormData();
    form.append('file', file);
    const res = await apiClient.post<SupervisorFullEditorWorkspace>(
      `${ANVESHAN_BASE}/public/profile-editor/photo`,
      form,
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to upload profile photograph.');
  },

  async setEditorPhotoVisibility(
    csrfToken: string,
    isPhotoPublic: boolean
  ): Promise<SupervisorFullEditorWorkspace> {
    const res = await apiClient.patch<SupervisorFullEditorWorkspace>(
      `${ANVESHAN_BASE}/public/profile-editor/photo/visibility`,
      { is_photo_public: isPhotoPublic },
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to update photograph visibility.');
  },

  async uploadEditorCv(
    csrfToken: string,
    file: File
  ): Promise<SupervisorFullEditorWorkspace> {
    const form = new FormData();
    form.append('file', file);
    const res = await apiClient.post<SupervisorFullEditorWorkspace>(
      `${ANVESHAN_BASE}/public/profile-editor/cv`,
      form,
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to upload Academic CV.');
  },

  async createEditorRecord<TPayload extends Record<string, unknown>>(
    csrfToken: string,
    resource:
      | 'publications'
      | 'projects'
      | 'patents'
      | 'copyrights'
      | 'consultancies'
      | 'historical-scholars'
      | 'awards'
      | 'fellowships'
      | 'memberships'
      | 'talks',
    payload: TPayload
  ): Promise<SupervisorFullEditorWorkspace> {
    const res = await apiClient.post<SupervisorFullEditorWorkspace>(
      `${ANVESHAN_BASE}/public/profile-editor/${resource}`,
      payload,
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, `Unable to add ${resource} record.`);
  },

  async updateEditorRecord<TPayload extends Record<string, unknown>>(
    csrfToken: string,
    resource:
      | 'publications'
      | 'projects'
      | 'patents'
      | 'copyrights'
      | 'consultancies'
      | 'historical-scholars'
      | 'awards'
      | 'fellowships'
      | 'memberships'
      | 'talks',
    recordId: string,
    payload: TPayload
  ): Promise<SupervisorFullEditorWorkspace> {
    const res = await apiClient.patch<SupervisorFullEditorWorkspace>(
      `${ANVESHAN_BASE}/public/profile-editor/${resource}/${recordId}`,
      payload,
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, `Unable to update ${resource} record.`);
  },

  async deleteEditorRecord(
    csrfToken: string,
    resource:
      | 'publications'
      | 'projects'
      | 'patents'
      | 'copyrights'
      | 'consultancies'
      | 'historical-scholars'
      | 'awards'
      | 'fellowships'
      | 'memberships'
      | 'talks',
    recordId: string
  ): Promise<SupervisorFullEditorWorkspace> {
    const res = await apiClient.delete<SupervisorFullEditorWorkspace>(
      `${ANVESHAN_BASE}/public/profile-editor/${resource}/${recordId}`,
      undefined,
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, `Unable to remove ${resource} record.`);
  },

  async searchEditorCanonicalScholars(
    csrfToken: string,
    q: string,
    limit = 20
  ): Promise<EditorCanonicalScholarSearchItem[]> {
    const params = new URLSearchParams();
    if (q.trim()) params.set('q', q.trim());
    params.set('limit', String(limit));
    const res = await apiClient.get<EditorCanonicalScholarSearchItem[]>(
      `${ANVESHAN_BASE}/public/profile-editor/scholars/search?${params.toString()}`,
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return res.data ?? [];
  },

  async linkEditorCanonicalScholar(
    csrfToken: string,
    payload: {
      scholar_key: string;
      supervision_role: SupervisionRole;
      assigned_from?: string | null;
      change_reason?: string | null;
    }
  ): Promise<SupervisorFullEditorWorkspace> {
    const res = await apiClient.post<SupervisorFullEditorWorkspace>(
      `${ANVESHAN_BASE}/public/profile-editor/scholar-links`,
      payload,
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to link research scholar.');
  },

  async updateEditorCanonicalScholarCompletion(
    csrfToken: string,
    supervisionId: string,
    payload: {
      completion_status: 'ONGOING' | 'COMPLETE';
      completion_year?: number | null;
    }
  ): Promise<SupervisorFullEditorWorkspace> {
    const res = await apiClient.patch<SupervisorFullEditorWorkspace>(
      `${ANVESHAN_BASE}/public/profile-editor/scholar-links/${supervisionId}`,
      payload,
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to update scholar completion status.');
  },

  async unlinkEditorCanonicalScholar(
    csrfToken: string,
    supervisionId: string
  ): Promise<SupervisorFullEditorWorkspace> {
    const res = await apiClient.delete<SupervisorFullEditorWorkspace>(
      `${ANVESHAN_BASE}/public/profile-editor/scholar-links/${supervisionId}`,
      undefined,
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to unlink research scholar.');
  },

  // -------------------------------------------------------------------------
  // Stage C: Authenticated Supervisor Scholar Reviews Management
  // -------------------------------------------------------------------------

  async listEligibleReviewScholars(): Promise<EligibleReviewScholar[]> {
    const res = await apiClient.get<EligibleReviewScholar[]>(
      `${ANVESHAN_BASE}/supervisor/me/scholar-reviews/eligible-scholars`
    );
    return unwrap(res, 'Unable to load eligible supervised scholars.');
  },

  async listSupervisorScholarReviews(): Promise<SupervisorScholarReview[]> {
    const res = await apiClient.get<SupervisorScholarReview[]>(
      `${ANVESHAN_BASE}/supervisor/me/scholar-reviews`
    );
    return unwrap(res, 'Unable to load scholar reviews.');
  },

  async createSupervisorScholarReview(
    payload: SupervisorScholarReviewCreateInput
  ): Promise<SupervisorScholarReview> {
    const res = await apiClient.post<SupervisorScholarReview>(
      `${ANVESHAN_BASE}/supervisor/me/scholar-reviews`,
      payload
    );
    return unwrap(res, 'Unable to create scholar review.');
  },

  async updateSupervisorScholarReview(
    reviewId: string,
    payload: SupervisorScholarReviewUpdateInput
  ): Promise<SupervisorScholarReview> {
    const res = await apiClient.patch<SupervisorScholarReview>(
      `${ANVESHAN_BASE}/supervisor/me/scholar-reviews/${reviewId}`,
      payload
    );
    return unwrap(res, 'Unable to update scholar review.');
  },

  async deleteSupervisorScholarReview(reviewId: string): Promise<void> {
    const res = await apiClient.delete<null>(
      `${ANVESHAN_BASE}/supervisor/me/scholar-reviews/${reviewId}`
    );
    if (res && res.success === false) {
      throw new Error(res.message || 'Unable to delete scholar review.');
    }
  },

  async requestScholarReviewConsent(reviewId: string): Promise<SupervisorScholarReview> {
    const res = await apiClient.post<SupervisorScholarReview>(
      `${ANVESHAN_BASE}/supervisor/me/scholar-reviews/${reviewId}/request-consent`,
      {}
    );
    return unwrap(res, 'Unable to send consent request.');
  },

  async publishSupervisorScholarReview(reviewId: string): Promise<SupervisorScholarReview> {
    const res = await apiClient.post<SupervisorScholarReview>(
      `${ANVESHAN_BASE}/supervisor/me/scholar-reviews/${reviewId}/publish`,
      {}
    );
    return unwrap(res, 'Unable to publish scholar review.');
  },

  async unpublishSupervisorScholarReview(reviewId: string): Promise<SupervisorScholarReview> {
    const res = await apiClient.post<SupervisorScholarReview>(
      `${ANVESHAN_BASE}/supervisor/me/scholar-reviews/${reviewId}/unpublish`,
      {}
    );
    return unwrap(res, 'Unable to unpublish scholar review.');
  },

  // -------------------------------------------------------------------------
  // Stage D: Authenticated Scholar Review Consent Management
  // -------------------------------------------------------------------------

  async listScholarReviewConsents(): Promise<ScholarConsentRequestItem[]> {
    const res = await apiClient.get<ScholarConsentRequestItem[]>(
      `${ANVESHAN_BASE}/scholar/review-consents`
    );
    return unwrap(res, 'Unable to load scholar review consent requests.');
  },

  async approveScholarReviewConsent(
    reviewId: string,
    notes?: string
  ): Promise<ScholarConsentRequestItem> {
    const res = await apiClient.post<ScholarConsentRequestItem>(
      `${ANVESHAN_BASE}/scholar/review-consents/${reviewId}/approve`,
      notes ? { notes } : {}
    );
    return unwrap(res, 'Unable to approve scholar review consent.');
  },

  async declineScholarReviewConsent(
    reviewId: string,
    notes?: string
  ): Promise<ScholarConsentRequestItem> {
    const res = await apiClient.post<ScholarConsentRequestItem>(
      `${ANVESHAN_BASE}/scholar/review-consents/${reviewId}/decline`,
      notes ? { notes } : {}
    );
    return unwrap(res, 'Unable to decline scholar review consent.');
  },

  async withdrawScholarReviewConsent(
    reviewId: string,
    notes?: string
  ): Promise<ScholarConsentRequestItem> {
    const res = await apiClient.post<ScholarConsentRequestItem>(
      `${ANVESHAN_BASE}/scholar/review-consents/${reviewId}/withdraw`,
      notes ? { notes } : {}
    );
    return unwrap(res, 'Unable to withdraw scholar review consent.');
  },

  // -------------------------------------------------------------------------
  // Stage E: Public Read-Only Supervisor Scholar Reviews
  // -------------------------------------------------------------------------

  async listPublicSupervisorReviews(idOrSlug: string): Promise<PublicScholarReview[]> {
    const res = await apiClient.get<PublicScholarReview[]>(
      `${ANVESHAN_BASE}/public/supervisors/${encodeURIComponent(idOrSlug)}/reviews`
    );
    return unwrap(res, 'Unable to load public scholar reviews.');
  },

  // -------------------------------------------------------------------------
  // Profile-Editor Scoped Scholar Reviews (edit_session cookie + CSRF)
  // -------------------------------------------------------------------------

  async listEditorEligibleReviewScholars(csrfToken: string): Promise<EligibleReviewScholar[]> {
    const res = await apiClient.get<EligibleReviewScholar[]>(
      `${ANVESHAN_BASE}/public/profile-editor/scholar-reviews/eligible-scholars`,
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to load eligible supervised scholars.');
  },

  async listEditorScholarReviews(csrfToken: string): Promise<SupervisorScholarReview[]> {
    const res = await apiClient.get<SupervisorScholarReview[]>(
      `${ANVESHAN_BASE}/public/profile-editor/scholar-reviews`,
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to load scholar reviews.');
  },

  async createEditorScholarReview(
    csrfToken: string,
    payload: SupervisorScholarReviewCreateInput
  ): Promise<SupervisorScholarReview> {
    const res = await apiClient.post<SupervisorScholarReview>(
      `${ANVESHAN_BASE}/public/profile-editor/scholar-reviews`,
      payload,
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to create scholar review.');
  },

  async updateEditorScholarReview(
    csrfToken: string,
    reviewId: string,
    payload: SupervisorScholarReviewUpdateInput
  ): Promise<SupervisorScholarReview> {
    const res = await apiClient.patch<SupervisorScholarReview>(
      `${ANVESHAN_BASE}/public/profile-editor/scholar-reviews/${reviewId}`,
      payload,
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to update scholar review.');
  },

  async deleteEditorScholarReview(csrfToken: string, reviewId: string): Promise<void> {
    const res = await apiClient.delete<null>(
      `${ANVESHAN_BASE}/public/profile-editor/scholar-reviews/${reviewId}`,
      undefined,
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    if (res && res.success === false) {
      throw new Error(res.message || 'Unable to delete scholar review.');
    }
  },

  async requestEditorScholarReviewConsent(
    csrfToken: string,
    reviewId: string
  ): Promise<SupervisorScholarReview> {
    const res = await apiClient.post<SupervisorScholarReview>(
      `${ANVESHAN_BASE}/public/profile-editor/scholar-reviews/${reviewId}/request-consent`,
      {},
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to send consent request.');
  },

  async publishEditorScholarReview(
    csrfToken: string,
    reviewId: string
  ): Promise<SupervisorScholarReview> {
    const res = await apiClient.post<SupervisorScholarReview>(
      `${ANVESHAN_BASE}/public/profile-editor/scholar-reviews/${reviewId}/publish`,
      {},
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to publish scholar review.');
  },

  async unpublishEditorScholarReview(
    csrfToken: string,
    reviewId: string
  ): Promise<SupervisorScholarReview> {
    const res = await apiClient.post<SupervisorScholarReview>(
      `${ANVESHAN_BASE}/public/profile-editor/scholar-reviews/${reviewId}/unpublish`,
      {},
      { 'X-Anveshan-Edit-Csrf': csrfToken }
    );
    return unwrap(res, 'Unable to unpublish scholar review.');
  },

  async downloadBulkImportTemplate(
    entityType: BulkImportEntityType,
    format: 'xlsx' | 'json'
  ): Promise<Blob> {
    const token = authService.getToken();
    const url = `${config.apiBaseUrl}${ANVESHAN_BASE}/bulk-import/templates/${entityType}?format=${format}`;
    const resp = await fetch(url, {
      method: 'GET',
      credentials: 'include',
      cache: 'no-store',
      headers: token ? { Authorization: `Bearer ${token}` } : undefined,
    });
    if (!resp.ok) {
      throw new Error(`Failed to download ${format.toUpperCase()} template (HTTP ${resp.status}).`);
    }
    return await resp.blob();
  },

  async previewBulkImport(
    entityType: BulkImportEntityType,
    file: File
  ): Promise<BulkImportPreviewResponse> {
    const form = new FormData();
    form.append('entity_type', entityType);
    form.append('file', file);
    const res = await apiClient.post<BulkImportPreviewResponse>(
      `${ANVESHAN_BASE}/bulk-import/preview`,
      form
    );
    return unwrap(res, 'Unable to preview bulk import file.');
  },

  async confirmBulkImport(
    batchId: string,
    approveWarnings: boolean
  ): Promise<BulkImportExecutionResponse> {
    const res = await apiClient.post<BulkImportExecutionResponse>(
      `${ANVESHAN_BASE}/bulk-import/batches/${batchId}/confirm`,
      { approve_warnings: approveWarnings }
    );
    return unwrap(res, 'Unable to execute bulk import.');
  },

  async listBulkImportBatches(params?: {
    entity_type?: BulkImportEntityType | '';
    page?: number;
    page_size?: number;
  }): Promise<BulkImportBatchListResponse> {
    const qs = new URLSearchParams();
    if (params?.entity_type) qs.set('entity_type', params.entity_type);
    if (params?.page) qs.set('page', String(params.page));
    if (params?.page_size) qs.set('page_size', String(params.page_size));
    const query = qs.toString() ? `?${qs.toString()}` : '';
    const res = await apiClient.get<BulkImportBatchListResponse>(
      `${ANVESHAN_BASE}/bulk-import/batches${query}`
    );
    return unwrap(res, 'Unable to load bulk import history.');
  },

  async getBulkImportBatchDetail(batchId: string): Promise<BulkImportBatchDetail> {
    const res = await apiClient.get<BulkImportBatchDetail>(
      `${ANVESHAN_BASE}/bulk-import/batches/${batchId}`
    );
    return unwrap(res, 'Unable to load bulk import batch details.');
  },

  async downloadBulkImportErrorReport(batchId: string): Promise<Blob> {
    const token = authService.getToken();
    const url = `${config.apiBaseUrl}${ANVESHAN_BASE}/bulk-import/batches/${batchId}/error-report`;
    const resp = await fetch(url, {
      method: 'GET',
      credentials: 'include',
      cache: 'no-store',
      headers: token ? { Authorization: `Bearer ${token}` } : undefined,
    });
    if (!resp.ok) {
      throw new Error(`Failed to download error report (HTTP ${resp.status}).`);
    }
    return await resp.blob();
  },
};
