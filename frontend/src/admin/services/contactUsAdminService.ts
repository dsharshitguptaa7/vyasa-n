import { apiClient } from '../../services/apiClient';
import { ApiResponse } from '../../types/api';
import {
  EnquiryStatus,
  WebsiteContact,
  WebsiteContactCreatePayload,
  WebsiteContactUpdatePayload,
  WebsiteEnquiry,
  WebsiteEnquiryListResponse,
} from '../../types/contactUs';

function requireData<T>(res: ApiResponse<T>): T {
  if (res.data === undefined) {
    throw new Error(res.message || 'Operation returned empty response');
  }
  return res.data;
}

export const contactUsAdminService = {
  async listContacts(search?: string): Promise<WebsiteContact[]> {
    const q = new URLSearchParams();
    if (search && search.trim()) {
      q.set('search', search.trim());
    }
    const qs = q.toString();
    const res = await apiClient.get<WebsiteContact[]>(
      `/admin/contact-us${qs ? `?${qs}` : ''}`
    );
    return requireData(res);
  },

  async createContact(payload: WebsiteContactCreatePayload): Promise<WebsiteContact> {
    const res = await apiClient.post<WebsiteContact>('/admin/contact-us', payload);
    return requireData(res);
  },

  async updateContact(
    contactId: string,
    payload: WebsiteContactUpdatePayload
  ): Promise<WebsiteContact> {
    const res = await apiClient.patch<WebsiteContact>(
      `/admin/contact-us/${encodeURIComponent(contactId)}`,
      payload
    );
    return requireData(res);
  },

  async deleteContact(contactId: string): Promise<void> {
    await apiClient.delete(`/admin/contact-us/${encodeURIComponent(contactId)}`);
  },

  async listEnquiries(params?: {
    skip?: number;
    limit?: number;
    search?: string;
    status?: EnquiryStatus | '';
    sort_order?: 'asc' | 'desc';
  }): Promise<WebsiteEnquiryListResponse> {
    const q = new URLSearchParams();
    if (params?.skip !== undefined) q.set('skip', String(params.skip));
    if (params?.limit !== undefined) q.set('limit', String(params.limit));
    if (params?.search && params.search.trim()) q.set('search', params.search.trim());
    if (params?.status) q.set('status', params.status);
    if (params?.sort_order) q.set('sort_order', params.sort_order);

    const qs = q.toString();
    const res = await apiClient.get<WebsiteEnquiryListResponse>(
      `/admin/contact-us/enquiries${qs ? `?${qs}` : ''}`
    );
    return requireData(res);
  },

  async getEnquiry(enquiryId: string): Promise<WebsiteEnquiry> {
    const res = await apiClient.get<WebsiteEnquiry>(
      `/admin/contact-us/enquiries/${encodeURIComponent(enquiryId)}`
    );
    return requireData(res);
  },

  async updateEnquiryStatus(
    enquiryId: string,
    status: EnquiryStatus
  ): Promise<WebsiteEnquiry> {
    const res = await apiClient.patch<WebsiteEnquiry>(
      `/admin/contact-us/enquiries/${encodeURIComponent(enquiryId)}`,
      { status }
    );
    return requireData(res);
  },

  async deleteEnquiry(enquiryId: string): Promise<void> {
    await apiClient.delete(`/admin/contact-us/enquiries/${encodeURIComponent(enquiryId)}`);
  },
};
