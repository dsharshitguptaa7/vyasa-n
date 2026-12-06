import React from 'react';
import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { AnveshanScopusCitationAnalytics } from '../components/AnveshanScopusCitationAnalytics';
import { AnveshanPublicScholarProfilePage } from '../pages/AnveshanPublicScholarProfilePage';
import { AnveshanPublicSupervisorProfilePage } from '../pages/AnveshanPublicSupervisorProfilePage';
import { anveshanService } from '../services/anveshanService';

afterEach(() => {
  vi.restoreAllMocks();
});

describe('AnveshanScopusCitationAnalytics & Unified Profile Integration', () => {
  it('renders full Impact Summary, Annual Trend, Publication vs Citation, Cumulative Growth, and Scopus-only Top Cited Papers', () => {
    render(
      <AnveshanScopusCitationAnalytics
        scopusVerified={true}
        verifiedScopusId="57200077777"
        scopusProfileUrl="https://www.scopus.com/authid/detail.uri?authorId=57200077777"
        totalPublications={12}
        totalCitations={140}
        hIndex={7}
        annualCitationsAvailable={true}
        citationsEntitlementStatus="AVAILABLE"
        trends={[
          { year: 2024, publications: 4, citations: 55 },
          { year: 2023, publications: 3, citations: 35 },
        ]}
        metricSnapshots={[
          { snapshot_date: '2025-12-01', total_publications: 8, total_citations: 85, h_index: 5 },
          { snapshot_date: '2026-06-01', total_publications: 12, total_citations: 140, h_index: 7 },
        ]}
        publications={[
          {
            id: 'p1',
            source: 'SCOPUS',
            title: 'Scopus Paper Alpha',
            source_title: 'IEEE Access',
            year: 2023,
            cited_by_count: 60,
          },
          {
            id: 'p2',
            source: 'MANUAL',
            title: 'Manual Paper Should Not Appear In Scopus Top Cited',
            source_title: 'Local Proceedings',
            year: 2024,
            cited_by_count: 999,
          },
        ]}
        attribution="Source: Scopus (Elsevier)"
        lastSyncedAt="2026-06-01T10:00:00Z"
      />
    );

    expect(screen.getByTestId('scopus-impact-summary')).toBeInTheDocument();
    expect(screen.getByTestId('scopus-total-citations')).toHaveTextContent('140');
    expect(screen.getByTestId('scopus-total-publications')).toHaveTextContent('12');
    expect(screen.getByTestId('scopus-h-index')).toHaveTextContent('7');
    expect(screen.getByTestId('citation-trend-chart')).toBeInTheDocument();
    expect(screen.getByTestId('publication-vs-citation-chart')).toBeInTheDocument();
    expect(screen.getByTestId('cumulative-citation-growth')).toBeInTheDocument();
    expect(screen.getByTestId('publication-citation-analysis')).toBeInTheDocument();
    expect(screen.getByText('Scopus Paper Alpha')).toBeInTheDocument();
    expect(
      screen.queryByText('Manual Paper Should Not Appear In Scopus Top Cited')
    ).not.toBeInTheDocument();
  });

  it('preserves cumulative totals, snapshots, pub-year output, and top cited papers when annual citations are entitlement-restricted', () => {
    render(
      <AnveshanScopusCitationAnalytics
        scopusVerified={true}
        verifiedScopusId="57200077777"
        totalPublications={5}
        totalCitations={45}
        hIndex={null}
        metricsEntitlementStatus="ENTITLEMENT_RESTRICTED"
        citationsEntitlementStatus="ENTITLEMENT_RESTRICTED"
        annualCitationsAvailable={false}
        trends={[
          { year: 2023, publications: 2, citations: null },
          { year: 2024, publications: 3, citations: null },
        ]}
        metricSnapshots={[
          { snapshot_date: '2026-01-15', total_publications: 2, total_citations: 30, h_index: null },
          { snapshot_date: '2026-06-01', total_publications: 5, total_citations: 45, h_index: null },
        ]}
        publications={[
          {
            id: 'p1',
            source: 'SCOPUS',
            title: 'Quantum Annealing in Academic Grids',
            year: 2023,
            cited_by_count: 30,
          },
        ]}
        attribution="Source: Scopus (Elsevier)"
      />
    );

    expect(screen.getByTestId('scopus-total-citations')).toHaveTextContent('45');
    expect(screen.getByTestId('scopus-total-publications')).toHaveTextContent('5');
    expect(screen.getByTestId('scopus-h-index')).toHaveTextContent('Unavailable');
    expect(screen.getByText('Annual citation data unavailable')).toBeInTheDocument();
    expect(screen.queryByTestId('citation-trend-chart')).not.toBeInTheDocument();
    expect(screen.getByTestId('publication-year-chart')).toBeInTheDocument();
    expect(screen.getByTestId('cumulative-citation-growth')).toBeInTheDocument();
    expect(screen.getByText('Quantum Annealing in Academic Grids')).toBeInTheDocument();
  });

  it('renders unified citation analytics on Supervisor profile even when annual citations are restricted', async () => {
    vi.spyOn(anveshanService, 'getPublicSupervisorProfile').mockResolvedValue({
      id: 'sup-1',
      slug: 'dr-vikramaditya-sen',
      full_name: 'Dr. Vikramaditya Sen',
      designation: 'Professor',
      scopus_verified: true,
      verified_scopus_id: '57200077777',
      total_publications: 2,
      total_citations: 45,
      h_index: 2,
      public_scholars_count: 0,
      attribution: 'Source: Scopus (Elsevier)',
      scopus_subject_areas: [],
      publications: [
        {
          id: 'p1',
          source: 'SCOPUS',
          title: 'Quantum Annealing in Academic Grids',
          year: 2023,
          cited_by_count: 30,
        },
      ],
      associated_scholars: [],
      yearly_trends: [{ year: 2023, publications: 1, citations: null }],
      citations_entitlement_status: 'ENTITLEMENT_RESTRICTED',
      annual_citations_available: false,
      metric_snapshots: [],
    });

    render(
      <MemoryRouter initialEntries={['/anveshan/supervisors/dr-vikramaditya-sen?section=trends']}>
        <Routes>
          <Route
            path="/anveshan/supervisors/:supervisorIdOrSlug"
            element={<AnveshanPublicSupervisorProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByTestId('scopus-citation-analytics')).toBeInTheDocument();
    expect(screen.getByTestId('scopus-total-citations')).toHaveTextContent('45');
    expect(screen.getByText('Annual citation data unavailable')).toBeInTheDocument();
    expect(screen.getByText('Quantum Annealing in Academic Grids')).toBeInTheDocument();
  });

  it('renders clear unlinked state on Research Scholar profile when Scopus is not verified', async () => {
    vi.spyOn(anveshanService, 'getPublicScholarProfile').mockResolvedValue({
      id: 'sch-1',
      slug: 'aarav-sharma',
      full_name: 'Aarav Sharma',
      research_status: 'ACTIVE',
      scopus_verified: false,
      scopus_subject_areas: [],
      publications: [],
      yearly_trends: [],
    });

    render(
      <MemoryRouter initialEntries={['/anveshan/scholars/aarav-sharma?section=trends']}>
        <Routes>
          <Route
            path="/anveshan/scholars/:scholarIdOrSlug"
            element={<AnveshanPublicScholarProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByText('Yearly citation trends unavailable')).toBeInTheDocument();
  });
});
