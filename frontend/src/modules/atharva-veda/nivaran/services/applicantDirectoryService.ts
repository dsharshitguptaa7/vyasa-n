import { apiClient } from '../../../../services/apiClient';
import {
  ApplicantDirectoryDetailResponse,
  PaginatedApplicantDirectoryResponse,
} from '../types/applicantDirectory';

const BASE_PREFIX = '/modules/atharva-veda/nivaran';

export const applicantDirectoryService = {
  async listApplicants(params?: {
    search?: string;
    status?: string;
    page?: number;
    pageSize?: number;
  }): Promise<PaginatedApplicantDirectoryResponse> {
    const query = new URLSearchParams();
    if (params?.search && params.search.trim()) {
      query.append('search', params.search.trim());
    }
    if (params?.status && params.status !== 'ALL') {
      query.append('status', params.status);
    }
    query.append('page', String(params?.page ?? 1));
    query.append('page_size', String(params?.pageSize ?? 15));

    const res = await apiClient.get<PaginatedApplicantDirectoryResponse>(
      `${BASE_PREFIX}/applicants?${query.toString()}`
    );
    return res.data!;
  },

  async getApplicantDetail(userId: string): Promise<ApplicantDirectoryDetailResponse> {
    const res = await apiClient.get<ApplicantDirectoryDetailResponse>(
      `${BASE_PREFIX}/applicants/${encodeURIComponent(userId)}`
    );
    return res.data!;
  },
};
