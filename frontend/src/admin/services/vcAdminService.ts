import { apiClient } from '../../services/apiClient';
import {
  CreateVcAccountPayload,
  ResetVcCredentialsPayload,
  VcAccount,
  VcAccountListResponse,
  VcAccountProvisionResponse,
} from '../types/vc';

export const vcAdminService = {
  async listAccounts(): Promise<VcAccountListResponse> {
    const res = await apiClient.get<VcAccountListResponse>('/admin/vc/accounts');
    return res.data!;
  },

  async createAccount(payload: CreateVcAccountPayload): Promise<VcAccountProvisionResponse> {
    const res = await apiClient.post<VcAccountProvisionResponse>('/admin/vc/accounts', payload);
    return res.data!;
  },

  async disableAccount(userId: string, reason?: string): Promise<VcAccount> {
    const res = await apiClient.patch<VcAccount>(`/admin/vc/accounts/${userId}/disable`, {
      reason: reason?.trim() || undefined,
    });
    return res.data!;
  },

  async reactivateAccount(userId: string, reason?: string): Promise<VcAccount> {
    const res = await apiClient.patch<VcAccount>(`/admin/vc/accounts/${userId}/reactivate`, {
      reason: reason?.trim() || undefined,
    });
    return res.data!;
  },

  async resetCredentials(
    userId: string,
    payload: ResetVcCredentialsPayload
  ): Promise<VcAccountProvisionResponse> {
    const res = await apiClient.post<VcAccountProvisionResponse>(
      `/admin/vc/accounts/${userId}/reset-credentials`,
      payload
    );
    return res.data!;
  },
};
