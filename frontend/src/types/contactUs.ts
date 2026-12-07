export type EnquiryStatus = 'NEW' | 'IN_PROGRESS' | 'RESOLVED';

export interface PublicWebsiteContact {
  id: string;
  name: string;
  designation: string;
  email: string;
  display_order: number;
}

export interface PublicEnquiryCreatePayload {
  name: string;
  email: string;
  subject: string;
  message: string;
  website?: string;
}

export interface PublicEnquiryReceipt {
  id: string;
  subject: string;
  submitted_at: string;
}

export interface WebsiteContact {
  id: string;
  name: string;
  designation: string;
  email: string;
  is_active: boolean;
  display_order: number;
  created_at: string;
  updated_at: string;
}

export interface WebsiteContactCreatePayload {
  name: string;
  designation: string;
  email: string;
  is_active: boolean;
  display_order: number;
}

export interface WebsiteContactUpdatePayload {
  name?: string;
  designation?: string;
  email?: string;
  is_active?: boolean;
  display_order?: number;
}

export interface WebsiteEnquiry {
  id: string;
  name: string;
  email: string;
  subject: string;
  message: string;
  status: EnquiryStatus;
  created_at: string;
  updated_at: string;
}

export interface WebsiteEnquiryListResponse {
  items: WebsiteEnquiry[];
  total: number;
  new_count: number;
  skip: number;
  limit: number;
}
