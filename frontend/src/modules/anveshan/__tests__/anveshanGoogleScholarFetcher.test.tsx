import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { GoogleScholarMetricsEditorPanel } from '../components/GoogleScholarMetricsEditorPanel';
import { AnveshanPublicResearchersPage } from '../pages/AnveshanPublicResearchersPage';
import { AnveshanPublicSupervisorProfilePage } from '../pages/AnveshanPublicSupervisorProfilePage';
import { anveshanService } from '../services/anveshanService';
import type {
  PublicResearcherProfile,
  PublicSupervisorProfile,
  SupervisorFullEditorWorkspace,
} from '../types/anveshan';

describe('SHODHSETU Google Scholar Metrics Fetcher', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('handles provider-unavailable manual fallback with explicit confirmation and SELF_REPORTED method', async () => {
    vi.spyOn(anveshanService, 'fetchEditorGoogleScholarMetrics').mockResolvedValue({
      status: 'PROVIDER_UNAVAILABLE',
      retrieval_method: 'SELF_REPORTED',
      manual_fallback_required: true,
      message: 'No licensed third-party provider API key is configured.',
      google_scholar_user_id: 'TESTUSER123',
      canonical_profile_url: 'https://scholar.google.com/citations?user=TESTUSER123',
      source: 'GOOGLE_SCHOLAR',
      fetched_at: '2026-12-06T12:00:00Z',
    });

    const updatedWs = {
      supervisor_id: 'sup-1',
      full_name: 'Prof. Test',
      google_scholar_url: 'https://scholar.google.com/citations?user=TESTUSER123',
      google_scholar_metrics: {
        id: 'snap-1',
        google_scholar_user_id: 'TESTUSER123',
        profile_url: 'https://scholar.google.com/citations?user=TESTUSER123',
        h_index_all: 17,
        h_index_since_2021: 12,
        citations_all: 810,
        citations_since_2021: 540,
        i10_index_all: 22,
        i10_index_since_2021: null,
        source: 'GOOGLE_SCHOLAR',
        retrieval_method: 'SELF_REPORTED',
        status: 'SUCCESS',
        fetched_at: '2026-12-06T12:05:00Z',
      },
    } as SupervisorFullEditorWorkspace;

    const saveSpy = vi
      .spyOn(anveshanService, 'saveEditorGoogleScholarMetrics')
      .mockResolvedValue(updatedWs);
    const onUpdated = vi.fn();

    render(
      <GoogleScholarMetricsEditorPanel
        csrfToken="csrf-123"
        gsUrl="https://scholar.google.com/citations?user=TESTUSER123"
        savedMetrics={null}
        latestAttempt={null}
        onWorkspaceUpdated={onUpdated}
      />,
    );

    fireEvent.click(screen.getByRole('button', { name: /Fetch Google Scholar Metrics/i }));

    await waitFor(() => {
      expect(screen.getByText(/Self-Reported Google Scholar Metrics/i)).toBeInTheDocument();
    });

    expect(screen.getByRole('link', { name: /Open Google Scholar Profile/i })).toHaveAttribute(
      'href',
      'https://scholar.google.com/citations?user=TESTUSER123',
    );

    fireEvent.change(screen.getByLabelText('H-index (All)'), { target: { value: '17' } });
    fireEvent.change(screen.getByLabelText('Total Citations (All)'), { target: { value: '810' } });

    // Without confirmation checkbox -> shows error and does not call save
    fireEvent.click(screen.getByRole('button', { name: /Confirm & Save Self-Reported Metrics/i }));
    expect(saveSpy).not.toHaveBeenCalled();
    expect(screen.getByRole('alert')).toHaveTextContent(/confirm/i);

    // Check confirmation box and save
    fireEvent.click(screen.getByRole('checkbox'));
    fireEvent.click(screen.getByRole('button', { name: /Confirm & Save Self-Reported Metrics/i }));

    await waitFor(() => {
      expect(saveSpy).toHaveBeenCalledWith(
        'csrf-123',
        expect.objectContaining({
          google_scholar_url: 'https://scholar.google.com/citations?user=TESTUSER123',
          h_index_all: 17,
          citations_all: 810,
          retrieval_method: 'SELF_REPORTED',
          confirmed_by_supervisor: true,
        }),
      );
      expect(onUpdated).toHaveBeenCalledWith(updatedWs);
    });
  });

  it('uses Google Scholar H-index (All) and updated attribution on Public Supervisor Profile (never Scopus H-index fallback)', async () => {
    const baseSupProfile: PublicSupervisorProfile = {
      id: 'sup-gs-1',
      slug: 'dr-gs-test',
      faculty_category: 'SUPERVISOR',
      full_name: 'Dr. Google Scholar Test',
      designation: 'Professor',
      department_or_subject: 'Computer Science',
      scopus_verified: true,
      verified_scopus_id: '57200112233',
      total_publications: 20,
      scopus_indexed_publications: 15,
      total_all_publications: 20,
      total_citations: 300,
      h_index: 11, // Scopus H-index must NOT be used on H-Index card
      last_scopus_sync_at: '2026-12-01T10:00:00Z',
      attribution: 'Source: Scopus (Elsevier)',
      public_scholars_count: 2,
      scopus_subject_areas: [],
      publications: [],
      associated_scholars: [],
      google_scholar_metrics: {
        google_scholar_user_id: 'GS123',
        profile_url: 'https://scholar.google.com/citations?user=GS123',
        h_index_all: 21,
        h_index_since_2021: 16,
        citations_all: 990,
        citations_since_2021: 600,
        i10_index_all: 25,
        i10_index_since_2021: 18,
        source: 'GOOGLE_SCHOLAR',
        retrieval_method: 'AUTOMATICALLY_FETCHED',
        fetched_at: '2026-12-06T12:00:00Z',
      },
    };

    vi.spyOn(anveshanService, 'getPublicSupervisorProfile').mockResolvedValueOnce(baseSupProfile);

    render(
      <MemoryRouter initialEntries={['/anveshan/supervisors/dr-gs-test']}>
        <Routes>
          <Route
            path="/anveshan/supervisors/:supervisorIdOrSlug"
            element={<AnveshanPublicSupervisorProfilePage />}
          />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText('Dr. Google Scholar Test')).toBeInTheDocument();
    const hIndexCard = screen.getByText('H-Index').closest('.anveshan-profile-metric-box');
    expect(hIndexCard).toHaveTextContent('21');
    expect(hIndexCard).not.toHaveTextContent('11');
    expect(screen.getByText('300')).toBeInTheDocument(); // Scopus citations unchanged
    expect(
      screen.getByText(/Publications and Citations: Scopus \(Elsevier\) • H-Index: Google Scholar/i),
    ).toBeInTheDocument();

    // When Google Scholar H-index is missing, card MUST show Unavailable even if Scopus h_index=11
    vi.spyOn(anveshanService, 'getPublicSupervisorProfile').mockResolvedValueOnce({
      ...baseSupProfile,
      google_scholar_metrics: null,
    });

    render(
      <MemoryRouter initialEntries={['/anveshan/supervisors/dr-gs-test']}>
        <Routes>
          <Route
            path="/anveshan/supervisors/:supervisorIdOrSlug"
            element={<AnveshanPublicSupervisorProfilePage />}
          />
        </Routes>
      </MemoryRouter>,
    );

    await waitFor(() => {
      const boxes = screen.getAllByText('Unavailable');
      expect(boxes.length).toBeGreaterThanOrEqual(1);
    });
  });

  it('uses Google Scholar H-index on Public Researcher Profile even when Scopus H-index is missing', async () => {
    const resProfile: PublicResearcherProfile = {
      scholar_id: 'res-gs-1',
      full_name: 'Dr. Researcher GS',
      directory_role: 'SCHOLAR',
      research_status: 'IN_PROGRESS',
      scopus_author_id: '57200999999',
      total_publications: 8,
      total_citations: 140,
      h_index: null,
      last_successful_sync_at: '2026-12-01T10:00:00Z',
      data_source: 'SCOPUS',
      attribution: 'Source: Scopus (Elsevier)',
      scopus_subject_areas: [],
      metrics_entitlement_status: 'ENTITLEMENT_RESTRICTED',
      citations_entitlement_status: 'AVAILABLE',
      publications: [],
      yearly_trends: [],
      google_scholar_metrics: {
        google_scholar_user_id: 'GS999',
        profile_url: 'https://scholar.google.com/citations?user=GS999',
        h_index_all: 19,
        h_index_since_2021: 14,
        citations_all: 420,
        citations_since_2021: 310,
        i10_index_all: 12,
        i10_index_since_2021: 9,
        source: 'GOOGLE_SCHOLAR',
        retrieval_method: 'SELF_REPORTED',
        fetched_at: '2026-12-06T12:00:00Z',
      },
    };

    vi.spyOn(anveshanService, 'getPublicResearcherProfile').mockResolvedValue(resProfile);

    render(
      <MemoryRouter initialEntries={['/anveshan/researchers/res-gs-1']}>
        <Routes>
          <Route path="/anveshan/researchers/:scholarId" element={<AnveshanPublicResearchersPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText('Dr. Researcher GS')).toBeInTheDocument();
    const hIndexCard = screen.getByText('H-Index').closest('.anveshan-profile-metric-box');
    expect(hIndexCard).toHaveTextContent('19');
    expect(
      screen.getByText(/Publications and Citations: Scopus \(Elsevier\) • H-Index: Google Scholar/i),
    ).toBeInTheDocument();
  });
});
