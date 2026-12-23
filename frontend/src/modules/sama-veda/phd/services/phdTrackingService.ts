import { config } from '../../../../config';
import { apiClient, ApiError } from '../../../../services/apiClient';
import { authService } from '../../../../services/authService';
import { ApiResponse } from '../../../../types/api';
import {
  PhdCandidateDetail,
  PhdCandidateSummary,
  PhdCommitteeOutcome,
  PhdCommitteeReviewItem,
  PhdDeanRecordItem,
  PhdDirectivePriority,
  PhdDirectiveStatus,
  PhdDocumentCategory,
  PhdDocumentItem,
  PhdEvaluationRecommendation,
  PhdEvaluationReportStatus,
  PhdExpertSlotItem,
  PhdInstructionThread,
  PhdPaginatedResponse,
  PhdPendencyDashboard,
  PhdResearchCentre,
  PhdResearchCentreDetail,
  PhdResearchCentreType,
  PhdResearchMode,
  PhdRoutingSubject,
  PhdStageHistoryEntry,
  PhdStep1ApprovalDecision,
  PhdSupervisor,
  PhdVcEofficeRecordItem,
  PhdVcEofficeStatus,
  PhdVivaScheduleItem,
  PhdWorkflowStage,
} from '../types/phdTracking';

const PHD_BASE = '/modules/sama-veda/phd';

function unwrap<T>(res: ApiResponse<T>, fallbackMsg = 'Empty response from server.'): T {
  if (res.data === undefined) {
    throw new Error(res.message || fallbackMsg);
  }
  return res.data;
}

export interface CandidateCreatePayload {
  registration_number: string;
  enrollment_number?: string | null;
  candidate_name: string;
  candidate_email: string;
  candidate_phone?: string | null;
  subject_id: string;
  research_centre_id?: string | null;
  research_centre_name_snapshot?: string | null;
  supervisor_id?: string | null;
  supervisor_name_snapshot?: string | null;
  supervisor_email_snapshot?: string | null;
  supervisor_designation_snapshot?: string | null;
  co_supervisor_name?: string | null;
  admission_batch: string;
  admission_date?: string | null;
  research_mode: PhdResearchMode;
  thesis_title?: string | null;
}

export interface CandidateUpdatePayload {
  expected_version: number;
  edit_reason?: string | null;
  candidate_email?: string | null;
  candidate_phone?: string | null;
  candidate_name?: string | null;
  registration_number?: string | null;
  enrollment_number?: string | null;
  admission_batch?: string | null;
  admission_date?: string | null;
  research_mode?: PhdResearchMode | null;
  research_centre_id?: string | null;
  research_centre_name_snapshot?: string | null;
  supervisor_id?: string | null;
  supervisor_name_snapshot?: string | null;
  supervisor_email_snapshot?: string | null;
  supervisor_designation_snapshot?: string | null;
  co_supervisor_name?: string | null;
  thesis_title?: string | null;
  subject_id?: string | null;
}

export const phdTrackingService = {
  async getPendencyDashboard(overdueThresholdDays = 15): Promise<PhdPendencyDashboard> {
    const res = await apiClient.get<PhdPendencyDashboard>(
      `${PHD_BASE}/dashboard/pendency?overdue_threshold_days=${overdueThresholdDays}`
    );
    return unwrap(res, 'Unable to load pendency dashboard.');
  },

  async listRoutingSubjects(activeOnly = true): Promise<PhdRoutingSubject[]> {
    const res = await apiClient.get<PhdRoutingSubject[]>(
      `${PHD_BASE}/routing/subjects?active_only=${activeOnly}`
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
      `${PHD_BASE}/research-centres${suffix}`
    );
    return unwrap(res, 'Unable to load research centres.');
  },

  async getResearchCentre(centreId: string): Promise<PhdResearchCentreDetail> {
    const res = await apiClient.get<PhdResearchCentreDetail>(
      `${PHD_BASE}/research-centres/${centreId}`
    );
    return unwrap(res, 'Unable to load research centre profile.');
  },

  async createResearchCentre(payload: {
    centre_code?: string | null;
    name: string;
    centre_type: PhdResearchCentreType;
    city_or_campus?: string | null;
  }): Promise<PhdResearchCentre> {
    const res = await apiClient.post<PhdResearchCentre>(`${PHD_BASE}/research-centres`, payload);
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
      `${PHD_BASE}/research-centres/${centreId}`,
      payload
    );
    return unwrap(res, 'Unable to update research centre.');
  },

  async listSupervisors(params?: {
    page?: number;
    page_size?: number;
    active_only?: boolean;
    subject_id?: string;
    research_centre_id?: string;
    campus?: string;
    search?: string;
  }): Promise<PhdPaginatedResponse<PhdSupervisor>> {
    const q = new URLSearchParams();
    if (params?.page) q.set('page', String(params.page));
    if (params?.page_size) q.set('page_size', String(params.page_size));
    if (params?.active_only !== undefined) q.set('active_only', String(params.active_only));
    if (params?.subject_id) q.set('subject_id', params.subject_id);
    if (params?.research_centre_id) q.set('research_centre_id', params.research_centre_id);
    if (params?.campus) q.set('campus', params.campus);
    if (params?.search) q.set('search', params.search);
    const suffix = q.toString() ? `?${q.toString()}` : '';
    const res = await apiClient.get<PhdPaginatedResponse<PhdSupervisor>>(
      `${PHD_BASE}/supervisors${suffix}`
    );
    return unwrap(res, 'Unable to load supervisors.');
  },

  async getSupervisor(supervisorId: string): Promise<PhdSupervisor> {
    const res = await apiClient.get<PhdSupervisor>(`${PHD_BASE}/supervisors/${supervisorId}`);
    return unwrap(res, 'Unable to load supervisor profile.');
  },

  async createSupervisor(payload: {
    full_name: string;
    designation?: string | null;
    employee_or_faculty_code?: string | null;
    date_of_birth?: string | null;
    date_of_superannuation?: string | null;
    email?: string | null;
    phone?: string | null;
    subject_id?: string | null;
    subject_ids?: string[] | null;
    campus_or_college?: string | null;
    research_centre_id?: string | null;
    affiliation_name?: string | null;
  }): Promise<PhdSupervisor> {
    const res = await apiClient.post<PhdSupervisor>(`${PHD_BASE}/supervisors`, payload);
    return unwrap(res, 'Unable to create supervisor.');
  },

  async updateSupervisor(
    supervisorId: string,
    payload: {
      full_name?: string;
      designation?: string | null;
      employee_or_faculty_code?: string | null;
      date_of_birth?: string | null;
      date_of_superannuation?: string | null;
      email?: string | null;
      phone?: string | null;
      subject_id?: string | null;
      subject_ids?: string[] | null;
      campus_or_college?: string | null;
      research_centre_id?: string | null;
      affiliation_name?: string | null;
      is_active?: boolean;
    }
  ): Promise<PhdSupervisor> {
    const res = await apiClient.patch<PhdSupervisor>(
      `${PHD_BASE}/supervisors/${supervisorId}`,
      payload
    );
    return unwrap(res, 'Unable to update supervisor.');
  },

  async listCandidates(params?: {
    page?: number;
    page_size?: number;
    search?: string;
    workflow_stage?: PhdWorkflowStage | '';
    subject_id?: string;
    admission_batch?: string;
  }): Promise<PhdPaginatedResponse<PhdCandidateSummary>> {
    const q = new URLSearchParams();
    if (params?.page) q.set('page', String(params.page));
    if (params?.page_size) q.set('page_size', String(params.page_size));
    if (params?.search) q.set('search', params.search);
    if (params?.workflow_stage) q.set('workflow_stage', params.workflow_stage);
    if (params?.subject_id) q.set('subject_id', params.subject_id);
    if (params?.admission_batch) q.set('admission_batch', params.admission_batch);
    const suffix = q.toString() ? `?${q.toString()}` : '';
    const res = await apiClient.get<PhdPaginatedResponse<PhdCandidateSummary>>(
      `${PHD_BASE}/candidates${suffix}`
    );
    return unwrap(res, 'Unable to load candidate register.');
  },

  async createCandidate(payload: CandidateCreatePayload): Promise<PhdCandidateDetail> {
    const res = await apiClient.post<PhdCandidateDetail>(`${PHD_BASE}/candidates`, payload);
    return unwrap(res, 'Unable to create candidate record.');
  },

  async getCandidateDetail(candidateId: string): Promise<PhdCandidateDetail> {
    const res = await apiClient.get<PhdCandidateDetail>(`${PHD_BASE}/candidates/${candidateId}`);
    return unwrap(res, 'Unable to load candidate dossier.');
  },

  async updateCandidateMetadata(
    candidateId: string,
    payload: CandidateUpdatePayload
  ): Promise<PhdCandidateDetail> {
    const res = await apiClient.patch<PhdCandidateDetail>(
      `${PHD_BASE}/candidates/${candidateId}`,
      payload
    );
    return unwrap(res, 'Unable to update candidate metadata.');
  },

  async uploadDocument(
    candidateId: string,
    payload: {
      category: PhdDocumentCategory;
      document_group_key: string;
      title: string;
      file: File;
    }
  ): Promise<PhdDocumentItem> {
    const formData = new FormData();
    formData.append('category', payload.category);
    formData.append('document_group_key', payload.document_group_key);
    formData.append('title', payload.title);
    formData.append('file', payload.file);
    const res = await apiClient.postFormData<PhdDocumentItem>(
      `${PHD_BASE}/candidates/${candidateId}/documents`,
      formData
    );
    return unwrap(res, 'Unable to upload document.');
  },

  async downloadDocument(candidateId: string, doc: PhdDocumentItem): Promise<void> {
    const token = authService.getToken();
    const res = await fetch(
      `${config.apiBaseUrl}${PHD_BASE}/candidates/${candidateId}/documents/${doc.id}/download`,
      {
        method: 'GET',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      }
    );
    if (!res.ok) {
      throw new ApiError('Unable to download document.', res.status);
    }
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = doc.original_filename || `${doc.title}.bin`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  },

  async recordManualStageUpdate(
    candidateId: string,
    payload: {
      expected_version: number;
      target_stage: PhdWorkflowStage;
      activity_date?: string | null;
      reference_number?: string | null;
      supporting_document_id?: string | null;
      remarks: string;
    }
  ): Promise<PhdCandidateDetail> {
    const res = await apiClient.post<PhdCandidateDetail>(
      `${PHD_BASE}/candidates/${candidateId}/timeline/events`,
      payload
    );
    return unwrap(res, 'Unable to record manual stage update.');
  },

  async recordCommitteeReview(
    candidateId: string,
    payload: {
      committee_name: string;
      meeting_date: string;
      committee_members_json?: Array<Record<string, unknown>>;
      review_outcome: PhdCommitteeOutcome;
      remarks: string;
      supporting_document_id?: string | null;
      update_workflow_stage?: PhdWorkflowStage | null;
    }
  ): Promise<PhdCommitteeReviewItem> {
    const res = await apiClient.post<PhdCommitteeReviewItem>(
      `${PHD_BASE}/candidates/${candidateId}/timeline/committee-reviews`,
      payload
    );
    return unwrap(res, 'Unable to record committee review.');
  },

  async recordDeanScrutiny(
    candidateId: string,
    payload: {
      decision: PhdStep1ApprovalDecision;
      activity_date?: string | null;
      submission_remarks?: string | null;
      decision_remarks?: string | null;
      committee_review_id?: string | null;
    }
  ): Promise<PhdDeanRecordItem> {
    const res = await apiClient.post<PhdDeanRecordItem>(
      `${PHD_BASE}/candidates/${candidateId}/timeline/dean-records`,
      payload
    );
    return unwrap(res, 'Unable to record Dean scrutiny entry.');
  },

  async recordVcEoffice(
    candidateId: string,
    payload: {
      eoffice_file_number: string;
      sent_to_vc_date: string;
      initiation_remarks?: string | null;
      vc_status: PhdVcEofficeStatus;
      vc_decision_date?: string | null;
      decision_remarks?: string | null;
      proof_document_id?: string | null;
      step1_approval_id?: string | null;
    }
  ): Promise<PhdVcEofficeRecordItem> {
    const res = await apiClient.post<PhdVcEofficeRecordItem>(
      `${PHD_BASE}/candidates/${candidateId}/timeline/vc-eoffice`,
      payload
    );
    return unwrap(res, 'Unable to record VC e-Office entry.');
  },

  async updateVcEofficeOutcome(
    candidateId: string,
    roundId: string,
    payload: {
      vc_status: PhdVcEofficeStatus;
      vc_decision_date: string;
      decision_remarks?: string | null;
      proof_document_id?: string | null;
    }
  ): Promise<PhdVcEofficeRecordItem> {
    const res = await apiClient.patch<PhdVcEofficeRecordItem>(
      `${PHD_BASE}/candidates/${candidateId}/timeline/vc-eoffice/${roundId}`,
      payload
    );
    return unwrap(res, 'Unable to update VC e-Office outcome.');
  },

  async recordThesisDispatch(
    candidateId: string,
    payload: {
      thesis_sent_date: string;
      thesis_dispatch_reference?: string | null;
      thesis_dispatch_remarks?: string | null;
      thesis_dispatch_document_id?: string | null;
    }
  ): Promise<PhdCandidateDetail> {
    const res = await apiClient.post<PhdCandidateDetail>(
      `${PHD_BASE}/candidates/${candidateId}/dispatch`,
      payload
    );
    return unwrap(res, 'Unable to record thesis dispatch.');
  },

  async assignOrReplaceExpert(
    candidateId: string,
    payload: {
      slot_number: 1 | 2 | 3;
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
      replacement_reason?: string | null;
    }
  ): Promise<PhdExpertSlotItem[]> {
    const res = await apiClient.post<PhdExpertSlotItem[]>(
      `${PHD_BASE}/candidates/${candidateId}/experts`,
      payload
    );
    return res.data || [];
  },

  async updateExpertReport(
    candidateId: string,
    assignmentId: string,
    payload: {
      report_status: PhdEvaluationReportStatus;
      report_received_date?: string | null;
      recommendation?: PhdEvaluationRecommendation | null;
      remarks?: string | null;
      correction_reason?: string | null;
      report_document_id?: string | null;
      late_report_received_date?: string | null;
      late_report_document_id?: string | null;
      late_report_remarks?: string | null;
    }
  ): Promise<PhdExpertSlotItem[]> {
    const res = await apiClient.patch<PhdExpertSlotItem[]>(
      `${PHD_BASE}/candidates/${candidateId}/experts/${assignmentId}/report`,
      payload
    );
    return res.data || [];
  },

  async recordVivaSchedule(
    candidateId: string,
    payload: {
      selected_expert_assignment_id: string;
      viva_date: string;
      viva_venue_or_mode?: string | null;
      remarks?: string | null;
      change_reason?: string | null;
      supporting_document_id?: string | null;
    }
  ): Promise<PhdVivaScheduleItem> {
    const res = await apiClient.post<PhdVivaScheduleItem>(
      `${PHD_BASE}/candidates/${candidateId}/viva`,
      payload
    );
    return unwrap(res, 'Unable to record VIVA schedule.');
  },

  async issueInstruction(
    candidateId: string,
    payload: {
      subject_title: string;
      priority: PhdDirectivePriority;
      body: string;
      attachment_document_id?: string | null;
    }
  ): Promise<PhdInstructionThread> {
    const res = await apiClient.post<PhdInstructionThread>(
      `${PHD_BASE}/candidates/${candidateId}/instructions`,
      payload
    );
    return unwrap(res, 'Unable to post Dean instruction.');
  },

  async replyToInstruction(
    instructionId: string,
    payload: {
      body: string;
      attachment_document_id?: string | null;
      status_update?: PhdDirectiveStatus | null;
    }
  ): Promise<PhdInstructionThread> {
    const res = await apiClient.post<PhdInstructionThread>(
      `${PHD_BASE}/instructions/${instructionId}/messages`,
      payload
    );
    return unwrap(res, 'Unable to post instruction response.');
  },

  async recordManagerNote(
    candidateId: string,
    payload: {
      remarks: string;
      activity_date?: string | null;
      reference_number?: string | null;
      supporting_document_id?: string | null;
    }
  ): Promise<PhdStageHistoryEntry> {
    const res = await apiClient.post<PhdStageHistoryEntry>(
      `${PHD_BASE}/candidates/${candidateId}/notes`,
      payload
    );
    return unwrap(res, 'Unable to record process note.');
  },
};
