export type ExecutiveScopeType = 'ECOSYSTEM' | 'PILLAR' | 'SECTION';
export type ExecutiveReportStatus = 'GENERATING' | 'COMPLETED' | 'FAILED';

export interface PeriodPresetOption {
  key: string;
  label: string;
  description: string;
}

export interface PillarReportTypeOption {
  key: string;
  label: string;
  description: string;
  requires_section: boolean;
}

export interface PillarFilterOptionItem {
  value: string;
  label: string;
}

export interface PillarSectionOption {
  id: string;
  section_type: string;
  section_type_label: string;
  name: string;
  code_or_number?: string | null;
  authority_name?: string | null;
  total_records: number;
  active_records: number;
  is_active: boolean;
  metadata?: Record<string, unknown>;
}

export interface PillarFilterDefinition {
  key: string;
  label: string;
  field_type: 'select' | 'boolean' | 'text';
  description?: string | null;
  default_value?: unknown;
  options: PillarFilterOptionItem[];
}

export interface PillarComponentOption {
  key: string;
  label: string;
  description: string;
  default_selected: boolean;
}

export interface PillarDescriptor {
  pillar_key: string;
  pillar_name: string;
  sanskrit_name?: string | null;
  short_code: string;
  tagline: string;
  domain_focus: string;
  is_operational: boolean;
  supports_sections: boolean;
  supports_date_filtering: boolean;
  date_filter_basis: string;
  report_types: PillarReportTypeOption[];
  section_types: PillarFilterOptionItem[];
  sections: PillarSectionOption[];
  filters: PillarFilterDefinition[];
  components: PillarComponentOption[];
  known_limitations: string[];
}

export interface PlannedPillarNotice {
  pillar_key: string;
  pillar_name: string;
  status: string;
  reason: string;
}

export interface ReportPlatformDiscoveryResponse {
  ecosystem_report_types: PillarReportTypeOption[];
  ecosystem_components: PillarComponentOption[];
  pillars: PillarDescriptor[];
  planned_pillars: PlannedPillarNotice[];
  period_presets: PeriodPresetOption[];
  timezone: string;
}

export interface CentralGenerateReportRequest {
  scope_type: ExecutiveScopeType;
  pillar_key?: string | null;
  report_type?: string | null;
  section_type?: string | null;
  section_id?: string | null;
  period_preset: string;
  start_date?: string | null;
  end_date?: string | null;
  filters?: Record<string, unknown>;
  selected_components: string[];
  title?: string | null;
}

export interface CentralExecutiveReportHistoryItem {
  id: string;
  report_code: string;
  title: string;
  scope_type: ExecutiveScopeType | string;
  pillar_key?: string | null;
  pillar_name?: string | null;
  report_type: string;
  section_type?: string | null;
  section_id?: string | null;
  section_name?: string | null;
  period_preset?: string | null;
  period_start?: string | null;
  period_end?: string | null;
  period_display: string;
  filters_snapshot: Record<string, unknown>;
  selected_components: string[];
  generated_by_name: string;
  status: ExecutiveReportStatus | string;
  error_details?: string | null;
  file_name?: string | null;
  file_size_bytes?: number | null;
  page_count?: number | null;
  content_hash?: string | null;
  created_at: string;
  created_at_display: string;
  completed_at?: string | null;
}

export interface CentralExecutiveReportDetailResponse extends CentralExecutiveReportHistoryItem {
  summary_metrics_snapshot?: Record<string, unknown> | null;
}

export interface CentralExecutiveReportListResponse {
  items: CentralExecutiveReportHistoryItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface CentralListReportsParams {
  page?: number;
  page_size?: number;
  search?: string;
  scope_type?: string;
  pillar_key?: string;
  report_type?: string;
  status?: string;
  start_date?: string;
  end_date?: string;
}
