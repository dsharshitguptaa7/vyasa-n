export interface VcAccount {
  id: string;
  login_id: string | null;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  phone?: string | null;
  roles: string[];
  is_active: boolean;
  is_verified: boolean;
  must_change_password: boolean;
  token_version: number;
  suspended_at?: string | null;
  suspension_reason?: string | null;
  created_at: string;
  updated_at: string;
}

export interface VcAccountSummary {
  total: number;
  active: number;
  disabled: number;
}

export interface VcAccountListResponse {
  accounts: VcAccount[];
  summary: VcAccountSummary;
}

export interface CreateVcAccountPayload {
  full_name: string;
  email: string;
  login_id: string;
  phone?: string;
  initial_password?: string;
  require_password_change?: boolean;
}

export interface ResetVcCredentialsPayload {
  new_password?: string;
  new_login_id?: string;
  require_password_change?: boolean;
  reason?: string;
}

export interface VcAccountProvisionResponse {
  account: VcAccount;
  generated_temporary_password?: string | null;
  sessions_invalidated: boolean;
}
