import { config } from '../../../../config';
import { apiClient } from '../../../../services/apiClient';
import { authService } from '../../../../services/authService';
import {
  CentralExecutiveReportDetailResponse,
  CentralExecutiveReportListResponse,
  CentralGenerateReportRequest,
  CentralListReportsParams,
  ReportPlatformDiscoveryResponse,
} from '../types/executiveReport';

const CENTRAL_REPORTS_PREFIX = '/dean/reports';

export const executiveReportService = {
  async getPlatformDiscovery(): Promise<ReportPlatformDiscoveryResponse> {
    const res = await apiClient.get<ReportPlatformDiscoveryResponse>(
      `${CENTRAL_REPORTS_PREFIX}/pillars`
    );
    return res.data!;
  },

  async generateReport(
    payload: CentralGenerateReportRequest
  ): Promise<CentralExecutiveReportDetailResponse> {
    const res = await apiClient.post<CentralExecutiveReportDetailResponse>(
      `${CENTRAL_REPORTS_PREFIX}/generate`,
      payload
    );
    return res.data!;
  },

  async listReports(
    params?: CentralListReportsParams
  ): Promise<CentralExecutiveReportListResponse> {
    const query = new URLSearchParams();
    if (params) {
      if (params.page) query.set('page', String(params.page));
      if (params.page_size) query.set('page_size', String(params.page_size));
      if (params.search && params.search.trim()) query.set('search', params.search.trim());
      if (params.scope_type && params.scope_type !== 'ALL') {
        query.set('scope_type', params.scope_type);
      }
      if (params.pillar_key && params.pillar_key !== 'ALL') {
        query.set('pillar_key', params.pillar_key);
      }
      if (params.report_type && params.report_type !== 'ALL') {
        query.set('report_type', params.report_type);
      }
      if (params.status && params.status !== 'ALL') query.set('status', params.status);
      if (params.start_date) query.set('start_date', params.start_date);
      if (params.end_date) query.set('end_date', params.end_date);
    }
    const qs = query.toString() ? `?${query.toString()}` : '';
    const res = await apiClient.get<CentralExecutiveReportListResponse>(
      `${CENTRAL_REPORTS_PREFIX}${qs}`
    );
    return (
      res.data || {
        items: [],
        total: 0,
        page: 1,
        page_size: 15,
        total_pages: 1,
      }
    );
  },

  async getReportDetail(reportId: string): Promise<CentralExecutiveReportDetailResponse> {
    const res = await apiClient.get<CentralExecutiveReportDetailResponse>(
      `${CENTRAL_REPORTS_PREFIX}/${encodeURIComponent(reportId)}`
    );
    return res.data!;
  },

  async fetchReportPdfBlob(reportId: string, inline = false): Promise<Blob> {
    const url = `${config.apiBaseUrl}${CENTRAL_REPORTS_PREFIX}/${encodeURIComponent(reportId)}/download${
      inline ? '?inline=true' : ''
    }`;
    const token = authService.getToken();
    const response = await fetch(url, {
      method: 'GET',
      credentials: 'include',
      headers: {
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
    });

    if (!response.ok) {
      let message = `Failed to retrieve PDF (HTTP ${response.status})`;
      try {
        const json = await response.json();
        message = json?.message || json?.detail || message;
      } catch {
        // ignore non-json body
      }
      throw new Error(message);
    }

    return response.blob();
  },

  async downloadReportPdf(reportId: string, filename?: string | null): Promise<void> {
    const blob = await this.fetchReportPdfBlob(reportId, false);
    const objectUrl = window.URL.createObjectURL(blob);
    try {
      const link = document.createElement('a');
      link.href = objectUrl;
      link.download = filename || `VYASA_Executive_Report_${reportId}.pdf`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    } finally {
      window.URL.revokeObjectURL(objectUrl);
    }
  },
};
