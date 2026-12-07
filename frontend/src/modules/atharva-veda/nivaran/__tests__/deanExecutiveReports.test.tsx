import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { DeanExecutiveReportsPage } from '../pages/DeanExecutiveReportsPage';
import { executiveReportService } from '../services/executiveReportService';
import {
  CentralExecutiveReportDetailResponse,
  CentralExecutiveReportListResponse,
  ReportPlatformDiscoveryResponse,
} from '../types/executiveReport';

vi.mock('../services/executiveReportService', () => ({
  executiveReportService: {
    getPlatformDiscovery: vi.fn(),
    generateReport: vi.fn(),
    listReports: vi.fn(),
    getReportDetail: vi.fn(),
    fetchReportPdfBlob: vi.fn(),
    downloadReportPdf: vi.fn(),
  },
}));

const mockDiscovery: ReportPlatformDiscoveryResponse = {
  ecosystem_report_types: [
    {
      key: 'ECOSYSTEM_CONSOLIDATED',
      label: 'Complete VYASA Ecosystem Dossier',
      description: 'Consolidated cross-pillar summary',
      requires_section: false,
    },
  ],
  ecosystem_components: [
    {
      key: 'executive_summary',
      label: 'Ecosystem Executive Overview & Cross-Pillar Matrix',
      description: 'Overview matrix',
      default_selected: true,
    },
    {
      key: 'methodology',
      label: 'Methodology & Unit Boundaries',
      description: 'Required methodology',
      default_selected: true,
    },
  ],
  pillars: [
    {
      pillar_key: 'sama_veda_samiksha',
      pillar_name: 'Sama Veda — SAMIKSHA',
      sanskrit_name: 'समीक्षा',
      short_code: 'SMK',
      tagline: 'Research Output, Authors & Recognition',
      domain_focus: 'Publications & authors',
      is_operational: true,
      supports_sections: true,
      supports_date_filtering: true,
      date_filter_basis: 'Uses published_at/created_at IST.',
      report_types: [
        {
          key: 'RESEARCH_ECOSYSTEM',
          label: 'Complete SAMIKSHA Research Report',
          description: 'Research dossier',
          requires_section: false,
        },
        {
          key: 'SECTION',
          label: 'Department / Bulletin',
          description: 'Section report',
          requires_section: true,
        },
      ],
      section_types: [{ value: 'DEPARTMENT', label: 'Academic Department' }],
      sections: [
        {
          id: 'Computer Science',
          section_type: 'DEPARTMENT',
          section_type_label: 'Department',
          name: 'Computer Science',
          code_or_number: '12 Profiles',
          total_records: 8,
          active_records: 8,
          is_active: true,
        },
      ],
      filters: [
        {
          key: 'publication_status',
          label: 'Publication Lifecycle Status',
          field_type: 'select',
          default_value: 'published',
          options: [
            { value: 'published', label: 'Published Only' },
            { value: 'ALL', label: 'All Statuses' },
          ],
        },
      ],
      components: [
        {
          key: 'executive_summary',
          label: 'Research Executive Summary',
          description: 'KPIs',
          default_selected: true,
        },
        {
          key: 'methodology',
          label: 'Methodology & Data Limitations',
          description: 'Required',
          default_selected: true,
        },
      ],
      known_limitations: ['No citation counts stored.'],
    },
    {
      pillar_key: 'atharva_veda_nivaran',
      pillar_name: 'Atharva Veda — NIVARAN',
      sanskrit_name: 'निवारण',
      short_code: 'NVR',
      tagline: 'Grievance Redressal & Authority Performance',
      domain_focus: 'Grievances',
      is_operational: true,
      supports_sections: true,
      supports_date_filtering: true,
      date_filter_basis: 'Uses created_at/resolved_at IST.',
      report_types: [
        {
          key: 'OVERALL',
          label: 'Complete NIVARAN Grievance Ecosystem',
          description: 'Grievances',
          requires_section: false,
        },
      ],
      section_types: [{ value: 'SUBJECT_CLUSTER', label: 'Subject Cluster' }],
      sections: [
        {
          id: 'sc-1',
          section_type: 'SUBJECT_CLUSTER',
          section_type_label: 'Subject Cluster',
          name: 'Physical Sciences',
          code_or_number: 'Cluster 1',
          total_records: 14,
          active_records: 4,
          is_active: true,
        },
      ],
      filters: [
        {
          key: 'priority',
          label: 'Priority Tier',
          field_type: 'select',
          default_value: 'ALL',
          options: [
            { value: 'ALL', label: 'All Priority Levels' },
            { value: 'HIGH', label: 'High' },
          ],
        },
      ],
      components: [
        {
          key: 'executive_summary',
          label: 'Executive Summary',
          description: 'KPIs',
          default_selected: true,
        },
        {
          key: 'methodology',
          label: 'Methodology & Data Limitations',
          description: 'Required',
          default_selected: true,
        },
      ],
      known_limitations: ['No sla_deadline column.'],
    },
  ],
  planned_pillars: [
    {
      pillar_key: 'rig_veda',
      pillar_name: 'Rig Veda',
      status: 'planned',
      reason: 'Zero operational models.',
    },
  ],
  period_presets: [
    { key: 'LAST_30_DAYS', label: 'Last 30 Days', description: 'Last 30 days' },
    { key: 'CUSTOM', label: 'Custom Date Range', description: 'Custom range' },
  ],
  timezone: 'Asia/Kolkata',
};

const mockHistory: CentralExecutiveReportListResponse = {
  items: [
    {
      id: 'rpt-smk-1',
      report_code: 'SMK/RPT/2026/000001',
      title: 'Sama Veda — SAMIKSHA Executive Report',
      scope_type: 'PILLAR',
      pillar_key: 'sama_veda_samiksha',
      pillar_name: 'Sama Veda — SAMIKSHA',
      report_type: 'RESEARCH_ECOSYSTEM',
      section_type: null,
      section_id: null,
      section_name: null,
      period_preset: 'LAST_30_DAYS',
      period_start: '2026-11-02T18:30:00Z',
      period_end: '2026-12-02T18:29:59Z',
      period_display: '03 Nov 2026 – 02 Dec 2026 (IST)',
      filters_snapshot: { publication_status: 'published' },
      selected_components: ['executive_summary', 'methodology'],
      generated_by_name: 'Prof. Namita Tiwari',
      status: 'COMPLETED',
      error_details: null,
      file_name: 'VYASA_Executive_Report_SMK-RPT-2026-000001.pdf',
      file_size_bytes: 28000,
      page_count: 6,
      content_hash: 'sha256hash',
      created_at: '2026-12-02T09:00:00Z',
      created_at_display: '02 Dec 2026, 14:30 IST',
      completed_at: '2026-12-02T09:00:01Z',
    },
  ],
  total: 1,
  page: 1,
  page_size: 10,
  total_pages: 1,
};

const mockGeneratedDetail: CentralExecutiveReportDetailResponse = {
  ...mockHistory.items[0],
  id: 'rpt-smk-2',
  report_code: 'SMK/RPT/2026/000002',
  summary_metrics_snapshot: {
    period_publications: 25,
    unique_researcher_profiles: 40,
  },
};

describe('Centralized Multi-Pillar Executive Reports UI', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(executiveReportService.getPlatformDiscovery).mockResolvedValue(mockDiscovery);
    vi.mocked(executiveReportService.listReports).mockResolvedValue(mockHistory);
    vi.mocked(executiveReportService.generateReport).mockResolvedValue(mockGeneratedDetail);
    vi.mocked(executiveReportService.getReportDetail).mockResolvedValue(mockGeneratedDetail);
    vi.mocked(executiveReportService.downloadReportPdf).mockResolvedValue();
  });

  it('discovers pillars dynamically and isolates pillar-specific filters', async () => {
    render(
      <MemoryRouter initialEntries={['/atharva-veda/dean/reports']}>
        <Routes>
          <Route path="/atharva-veda/dean/reports" element={<DeanExecutiveReportsPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Centralized Multi-Pillar Executive Reports')).toBeInTheDocument();
      expect(screen.getByText('SMK/RPT/2026/000001')).toBeInTheDocument();
    });

    // Switch to Individual VYASA Pillar -> defaults to SAMIKSHA
    fireEvent.click(screen.getByText('Individual VYASAᴺ Pillar'));
    expect(screen.getByLabelText('Publication Lifecycle Status')).toBeInTheDocument();
    expect(screen.queryByLabelText('Priority Tier')).not.toBeInTheDocument();

    // Switch to NIVARAN -> SAMIKSHA filters vanish, NIVARAN Priority Tier appears
    fireEvent.click(screen.getByRole('button', { name: /Atharva Veda — NIVARAN/i }));
    expect(screen.getByLabelText('Priority Tier')).toBeInTheDocument();
    expect(screen.queryByLabelText('Publication Lifecycle Status')).not.toBeInTheDocument();
  });

  it('generates a SAMIKSHA report, opens details, and triggers PDF download', async () => {
    render(
      <MemoryRouter initialEntries={['/atharva-veda/dean/reports']}>
        <Routes>
          <Route path="/atharva-veda/dean/reports" element={<DeanExecutiveReportsPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('SMK/RPT/2026/000001')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('Individual VYASAᴺ Pillar'));
    fireEvent.click(screen.getByText('Generate Executive Report PDF'));

    await waitFor(() => {
      expect(executiveReportService.generateReport).toHaveBeenCalledWith(
        expect.objectContaining({
          scope_type: 'PILLAR',
          pillar_key: 'sama_veda_samiksha',
          filters: expect.objectContaining({ publication_status: 'published' }),
        })
      );
      expect(screen.getByText(/Generated: SMK\/RPT\/2026\/000002/)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('Download'));
    expect(executiveReportService.downloadReportPdf).toHaveBeenCalledWith(
      'rpt-smk-1',
      'VYASA_Executive_Report_SMK-RPT-2026-000001.pdf'
    );
  });

  it('filters report history by pillar', async () => {
    render(
      <MemoryRouter initialEntries={['/atharva-veda/dean/reports']}>
        <Routes>
          <Route path="/atharva-veda/dean/reports" element={<DeanExecutiveReportsPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByLabelText('Filter archive by pillar')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText('Filter archive by pillar'), {
      target: { value: 'sama_veda_samiksha' },
    });

    await waitFor(() => {
      expect(executiveReportService.listReports).toHaveBeenLastCalledWith(
        expect.objectContaining({
          pillar_key: 'sama_veda_samiksha',
        })
      );
    });
  });
});
