import { apiClient } from './apiClient';
import { ApiResponse } from '../types/api';
import {
  PublicEnquiryCreatePayload,
  PublicEnquiryReceipt,
  PublicWebsiteContact,
} from '../types/contactUs';

function requireData<T>(res: ApiResponse<T>): T {
  if (res.data === undefined) {
    throw new Error(res.message || 'Operation returned empty response');
  }
  return res.data;
}

export const contactUsService = {
  async getPublicContacts(): Promise<PublicWebsiteContact[]> {
    const res = await apiClient.get<PublicWebsiteContact[]>('/public/contact-us');
    return requireData(res);
  },

  async submitEnquiry(payload: PublicEnquiryCreatePayload): Promise<PublicEnquiryReceipt> {
    const res = await apiClient.post<PublicEnquiryReceipt>(
      '/public/contact-us/enquiries',
      payload
    );
    return requireData(res);
  },
};
