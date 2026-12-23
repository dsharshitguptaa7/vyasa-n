export type BulkImportEntityType =
  | 'RESEARCH_CENTRE'
  | 'SUPERVISOR'
  | 'RESEARCH_SCHOLAR';

export type BulkRowValidationStatus =
  | 'VALID'
  | 'WARNING'
  | 'INVALID'
  | 'DUPLICATE'
  | 'REVIEW_REQUIRED';

export type BulkRowResultStatus =
  | 'PENDING'
  | 'CREATED'
  | 'REUSED'
  | 'SKIPPED'
  | 'FAILED';

export interface BulkImportRowPreview {
  row_number: number;
  entity_name: string | null;
  primary_identifier: string | null;
  validation_status: BulkRowValidationStatus;
  result_status: BulkRowResultStatus;
  proposed_action: string;
  errors: string[];
  warnings: string[];
  duplicate_match: Record<string, unknown> | null;
  subject_names?: string[];
  primary_subject_name?: string | null;
  subject_count?: number;
  subject_mode?: string | null;
  created_entity_id: string | null;
  canonical_researcher_id: string | null;
}

export interface BulkImportPreviewResponse {
  batch_id: string;
  batch_number: string;
  entity_type: BulkImportEntityType;
  uploaded_filename: string;
  file_format: 'XLSX' | 'JSON';
  status: string;
  total_rows: number;
  valid_rows: number;
  warning_rows: number;
  invalid_rows: number;
  duplicate_rows: number;
  review_required_rows: number;
  to_create_count: number;
  to_reuse_count: number;
  created_at: string;
  rows: BulkImportRowPreview[];
}

export interface BulkImportExecutionResponse {
  batch_id: string;
  batch_number: string;
  entity_type: BulkImportEntityType;
  uploaded_filename: string;
  status: string;
  total_rows: number;
  successful_rows: number;
  failed_rows: number;
  skipped_rows: number;
  created_count: number;
  reused_count: number;
  approve_warnings: boolean;
  executed_at: string | null;
  rows: BulkImportRowPreview[];
}

export interface BulkImportBatchSummary {
  id: string;
  batch_number: string;
  entity_type: BulkImportEntityType;
  uploaded_filename: string;
  file_format: 'XLSX' | 'JSON';
  uploaded_by_user_id: string | null;
  uploaded_by_name: string;
  status: string;
  total_rows: number;
  valid_rows: number;
  warning_rows: number;
  invalid_rows: number;
  duplicate_rows: number;
  review_required_rows: number;
  successful_rows: number;
  failed_rows: number;
  skipped_rows: number;
  created_count: number;
  reused_count: number;
  approve_warnings: boolean;
  created_at: string;
  executed_at: string | null;
}

export interface BulkImportBatchDetail extends BulkImportBatchSummary {
  rows: BulkImportRowPreview[];
}

export interface BulkImportBatchListResponse {
  items: BulkImportBatchSummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}
