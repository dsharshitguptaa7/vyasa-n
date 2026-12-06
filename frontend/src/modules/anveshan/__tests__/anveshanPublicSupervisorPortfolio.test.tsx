import React from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AnveshanPublicSupervisorProfilePage } from '../pages/AnveshanPublicSupervisorProfilePage';
import { anveshanService } from '../services/anveshanService';
import type { PublicSupervisorProfile } from '../types/publicRepository';

const FULL_PROFILE: PublicSupervisorProfile = {
  id: 'sup-1',
  slug: 'dr-anju-dixit-3446b5eb',
  faculty_category: 'SUPERVISOR',
  full_name: 'Dr. Anju Dixit',
  photo_url: null,
  designation: 'Professor',
  department_or_subject: 'Computer Science',
  campus_or_college: 'Main Campus',
  research_centre_name: 'CSJMU School of Engineering',
  academic_qualifications: 'Ph.D. (CSE), M.Tech',
  research_interests: 'Machine Learning, NLP',
  research_expertise: 'Artificial Intelligence',
  public_achievements: 'Best Researcher Award 2024',
  public_bio: 'Professor specializing in AI and NLP systems.',
  primary_research_area: 'Natural Language Processing',
  research_areas: ['NLP', 'Computer Vision'],
  research_keywords: ['Transformers', 'Indic AI'],
  orcid: '0000-0002-1825-0097',
  wos_researcher_id: 'AAB-1234-2020',
  google_scholar_url: 'https://scholar.google.com/citations?user=test',
  scopus_verified: true,
  verified_scopus_id: '57200011223',
  scopus_profile_url: 'https://www.scopus.com/authid/detail.uri?authorId=57200011223',
  total_publications: 24,
  total_citations: 410,
  h_index: 11,
  public_scholars_count: 2,
  attribution: 'Metrics sourced from Elsevier Scopus.',
  scopus_subject_areas: ['Computer Science'],
  last_scopus_sync_at: '2026-12-01T10:00:00Z',
  publications: [
    ...Array.from({ length: 11 }, (_, idx) => ({
      id: `pub-j-${idx}`,
      source: 'SCOPUS' as const,
      title: `Journal Paper ${idx + 1}`,
      source_title: 'IEEE Access',
      year: 2025 - (idx % 3),
      doi: `10.1000/j-${idx + 1}`,
      category: 'JOURNAL',
      authors_display: 'A. Dixit',
      cited_by_count: 10 + idx,
    })),
    {
      id: 'pub-book-1',
      source: 'MANUAL',
      title: 'Deep Learning Textbook',
      source_title: 'Springer',
      year: 2024,
      doi: '10.1000/book-1',
      category: 'BOOK',
      authors_display: 'A. Dixit',
    },
  ],
  associated_scholars: [
    {
      id: 'sch-1',
      slug: 'rahul-verma',
      full_name: 'Rahul Verma',
      research_area: 'LLM Safety',
      research_status: 'IN_PROGRESS',
      registration_year: 2024,
      is_current: true,
    },
  ],
  projects: [
    {
      id: 'proj-1',
      title: 'DST Indic NLP Grant',
      role: 'PRINCIPAL_INVESTIGATOR',
      funding_agency: 'DST India',
      sanctioned_amount: '2500000',
      currency: 'INR',
      status: 'ONGOING',
      duration: '3 Years',
    },
  ],
  patents: [
    {
      id: 'pat-1',
      title: 'Smart OCR Pipeline',
      patent_number: 'IN-2025-001',
      inventors: 'A. Dixit',
      current_status: 'Granted',
      country: 'India',
    },
  ],
  copyrights: [],
  consultancies: [],
  awards: [
    {
      id: 'aw-1',
      award_name: 'Young Scientist Award',
      awarding_organization: 'INSA',
      award_year: 2023,
    },
  ],
  fellowships: [],
  memberships: [],
  historical_scholars: [],
  has_public_cv: true,
  public_cv_updated_at: '2026-12-02T10:00:00Z',
};

describe('ANVESHAN 10-Section Public Supervisor Portfolio', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders compact header, metrics, 10 tabs, single active section, and publication filters/pagination', async () => {
    vi.spyOn(anveshanService, 'getPublicSupervisorProfile').mockResolvedValue(FULL_PROFILE);

    render(
      <MemoryRouter initialEntries={['/anveshan/supervisors/dr-anju-dixit-3446b5eb']}>
        <Routes>
          <Route
            path="/anveshan/supervisors/:supervisorIdOrSlug"
            element={<AnveshanPublicSupervisorProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByText('Professor specializing in AI and NLP systems.')).toBeInTheDocument();
    // Update Profile entry point is present for key-gated self-service updates
    expect(screen.getByTestId('public-update-profile-btn')).toBeInTheDocument();
    // Only ONE ANVESHAN navigation bar (no duplicate subnav)
    expect(screen.getAllByRole('navigation', { name: /ANVESHAN Institutional Navigation/i })).toHaveLength(1);
    expect(screen.queryByRole('navigation', { name: /ANVESHAN Sections/i })).not.toBeInTheDocument();
    // Generic hero banner does not repeat researcher's name
    expect(screen.getByRole('heading', { name: 'Academic Researcher Profile', level: 1 })).toBeInTheDocument();
    expect(screen.getByText('24')).toBeInTheDocument();
    expect(screen.getByText('410')).toBeInTheDocument();
    expect(screen.getByText('11')).toBeInTheDocument();

    // No native select dropdown for main profile navigation
    expect(screen.queryByRole('combobox')).not.toBeInTheDocument();
    expect(screen.getByTestId('main-profile-nav')).toBeInTheDocument();

    // Only Overview panel is mounted initially
    expect(screen.getByTestId('portfolio-section-overview')).toBeInTheDocument();
    expect(screen.queryByTestId('portfolio-section-publications')).not.toBeInTheDocument();
    expect(screen.queryByTestId('publications-subnav')).not.toBeInTheDocument();

    // Switch to Publications -> opens second-level category sub-navigation with counts
    fireEvent.click(screen.getByRole('tab', { name: /Publications\s+12/i }));
    expect(screen.getByTestId('portfolio-section-publications')).toBeInTheDocument();
    expect(screen.getByTestId('publications-subnav')).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: /All \(12\)/i })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: /Journal Articles \(11\)/i })).toBeInTheDocument();
    expect(screen.getByText('Journal Paper 1')).toBeInTheDocument();
    expect(screen.queryByText('Deep Learning Textbook')).not.toBeInTheDocument(); // Page 2

    // Filter by Books (1)
    fireEvent.click(screen.getByRole('tab', { name: /Books \(1\)/i }));
    expect(screen.getByText('Deep Learning Textbook')).toBeInTheDocument();
    expect(screen.queryByText('Journal Paper 1')).not.toBeInTheDocument();

    // Switch to Projects, IP, Supervision, Awards, CV
    fireEvent.click(screen.getByRole('tab', { name: /Projects & Grants/i }));
    expect(screen.getByText('DST Indic NLP Grant')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: /Patents & Consultancy/i }));
    expect(screen.getByText('Smart OCR Pipeline')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: /Ph\.D\. Supervision/i }));
    expect(screen.getByText('Rahul Verma')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: /Awards & Memberships/i }));
    expect(screen.getByText('Young Scientist Award')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: /CV & Documents/i }));
    expect(await screen.findByTestId('embedded-pdf-viewer')).toBeInTheDocument();
    expect(screen.getByText('Academic Curriculum Vitae')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Download PDF/i })).toHaveAttribute(
      'href',
      expect.stringContaining('/cv?download=true')
    );
  });

  it('renders all 10 section tabs including empty sections and displays empty states', async () => {
    vi.spyOn(anveshanService, 'getPublicSupervisorProfile').mockResolvedValue({
      ...FULL_PROFILE,
      publications: [],
      projects: [],
      patents: [],
      awards: [],
      associated_scholars: [],
      has_public_cv: false,
    });

    render(
      <MemoryRouter initialEntries={['/anveshan/supervisors/dr-anju-dixit-3446b5eb?section=projects']}>
        <Routes>
          <Route
            path="/anveshan/supervisors/:supervisorIdOrSlug"
            element={<AnveshanPublicSupervisorProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByTestId('portfolio-section-projects')).toBeInTheDocument();
    expect(screen.getByText('No public projects or grants')).toBeInTheDocument();

    const tabs = screen.getAllByRole('tab');
    expect(tabs).toHaveLength(11);
    expect(screen.getByRole('tab', { name: /CV & Documents/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: /CV & Documents/i }));
    expect(await screen.findByTestId('portfolio-section-cv')).toBeInTheDocument();
    expect(screen.getByText('No public CV available')).toBeInTheDocument();
  });

  it('renders uploaded public photo resolved against apiBaseUrl, falls back on error/private, and updates on replacement', async () => {
    const getSpy = vi
      .spyOn(anveshanService, 'getPublicSupervisorProfile')
      .mockResolvedValueOnce({
        ...FULL_PROFILE,
        full_name: 'Anju Dixit',
        photo_url: '/api/modules/anveshan/public/supervisors/sup-1/photo?v=1',
      })
      .mockResolvedValueOnce({
        ...FULL_PROFILE,
        full_name: 'Anju Dixit',
        photo_url: null,
      })
      .mockResolvedValueOnce({
        ...FULL_PROFILE,
        full_name: 'Anju Dixit',
        photo_url: '/api/modules/anveshan/public/supervisors/sup-1/photo?v=2',
      });

    const { unmount } = render(
      <MemoryRouter initialEntries={['/anveshan/supervisors/dr-anju-dixit-3446b5eb']}>
        <Routes>
          <Route
            path="/anveshan/supervisors/:supervisorIdOrSlug"
            element={<AnveshanPublicSupervisorProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    );

    const img1 = (await screen.findByAltText('Anju Dixit')) as HTMLImageElement;
    expect(img1.getAttribute('src')).toBe(
      'http://localhost:8000/api/modules/anveshan/public/supervisors/sup-1/photo?v=1'
    );

    // Broken image falls back to initials AD
    fireEvent.error(img1);
    expect(screen.queryByAltText('Anju Dixit')).not.toBeInTheDocument();
    expect(screen.getByText('AD')).toBeInTheDocument();
    unmount();

    // Private/missing photo shows initials AD
    const { unmount: unmount2 } = render(
      <MemoryRouter initialEntries={['/anveshan/supervisors/other-slug']}>
        <Routes>
          <Route
            path="/anveshan/supervisors/:supervisorIdOrSlug"
            element={<AnveshanPublicSupervisorProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    );
    await screen.findByText('AD');
    expect(screen.queryByAltText('Anju Dixit')).not.toBeInTheDocument();
    unmount2();

    // Replaced photo (?v=2) resets error and renders updated image
    render(
      <MemoryRouter initialEntries={['/anveshan/supervisors/dr-anju-dixit-3446b5eb']}>
        <Routes>
          <Route
            path="/anveshan/supervisors/:supervisorIdOrSlug"
            element={<AnveshanPublicSupervisorProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    );
    const img2 = (await screen.findByAltText('Anju Dixit')) as HTMLImageElement;
    expect(img2.getAttribute('src')).toBe(
      'http://localhost:8000/api/modules/anveshan/public/supervisors/sup-1/photo?v=2'
    );
    expect(getSpy).toHaveBeenCalledTimes(3);
  });

  it('handles minimal profile with missing academic info, zero publications, and no supervision gracefully', async () => {
    vi.spyOn(anveshanService, 'getPublicSupervisorProfile').mockResolvedValue({
      id: 'sup-min',
      slug: 'dr-minimal-profile',
      full_name: 'Dr. Minimal Profile',
      scopus_verified: false,
      scopus_subject_areas: [],
      public_scholars_count: 0,
      publications: [],
      associated_scholars: [],
    });

    render(
      <MemoryRouter initialEntries={['/anveshan/supervisors/dr-minimal-profile']}>
        <Routes>
          <Route
            path="/anveshan/supervisors/:supervisorIdOrSlug"
            element={<AnveshanPublicSupervisorProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByRole('heading', { name: 'Dr. Minimal Profile', level: 2 })).toBeInTheDocument();
    expect(screen.getByText('Verified University Record')).toBeInTheDocument();
    expect(screen.queryByText('Scopus Verified')).not.toBeInTheDocument();
    // All 11 sections remain reachable with clean empty states
    expect(screen.getAllByRole('tab')).toHaveLength(11);
    expect(screen.getByRole('tab', { name: /Publications/i })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: /Ph\.D\. Supervision/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: /Publications/i }));
    expect(await screen.findByTestId('portfolio-section-publications')).toBeInTheDocument();
    expect(screen.getByText('No public publications listed')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: /Ph\.D\. Supervision/i }));
    expect(await screen.findByTestId('portfolio-section-supervision')).toBeInTheDocument();
    expect(screen.getByText('No public supervision records')).toBeInTheDocument();
  });

  it('falls back to Overview on invalid section query parameter', async () => {
    vi.spyOn(anveshanService, 'getPublicSupervisorProfile').mockResolvedValue(FULL_PROFILE);

    render(
      <MemoryRouter initialEntries={['/anveshan/supervisors/dr-anju-dixit-3446b5eb?section=invalid_tab']}>
        <Routes>
          <Route
            path="/anveshan/supervisors/:supervisorIdOrSlug"
            element={<AnveshanPublicSupervisorProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByTestId('portfolio-section-overview')).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: /Overview/i })).toHaveAttribute('aria-selected', 'true');
  });

  it('displays Supervisor, Co-Supervisor, and Role not recorded badges across canonical and historical scholars', async () => {
    vi.spyOn(anveshanService, 'getPublicSupervisorProfile').mockResolvedValue({
      ...FULL_PROFILE,
      associated_scholars: [
        {
          id: 'sch-sup',
          slug: 'scholar-primary',
          full_name: 'Primary Supervised Scholar',
          research_area: 'NLP',
          research_status: 'ENROLLED',
          batch: '2025–2027',
          registration_year: 2024,
          is_current: true,
          supervision_role: 'SUPERVISOR',
        },
        {
          id: 'sch-cosup',
          slug: 'scholar-cosup',
          full_name: 'Co-Supervised Scholar',
          research_area: 'Quantum Computing',
          research_status: 'ENROLLED',
          batch: '2024–2026',
          registration_year: 2025,
          is_current: true,
          supervision_role: 'CO_SUPERVISOR',
        },
        {
          id: 'sch-legacy',
          slug: 'scholar-legacy',
          full_name: 'Legacy Unrecorded Scholar',
          research_area: 'Algebra',
          research_status: 'THESIS_SUBMITTED',
          batch: null,
          registration_year: 2020,
          is_current: true,
          supervision_role: null,
        },
      ],
      historical_scholars: [
        {
          id: 'hs-cosup',
          scholar_name: 'External Co-Supervised Scholar',
          department: 'CS',
          research_topic: 'Distributed ML',
          supervision_role: 'CO_SUPERVISOR',
          current_status: 'DEGREE_AWARDED',
        },
        {
          id: 'hs-missing',
          scholar_name: 'External Legacy Scholar',
          department: 'CS',
          research_topic: 'Compilers',
          supervision_role: '',
          current_status: 'CURRENTLY_ENROLLED',
        },
      ],
    });

    render(
      <MemoryRouter initialEntries={['/anveshan/supervisors/dr-anju-dixit-3446b5eb?section=supervision']}>
        <Routes>
          <Route
            path="/anveshan/supervisors/:supervisorIdOrSlug"
            element={<AnveshanPublicSupervisorProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByTestId('portfolio-section-supervision')).toBeInTheDocument();
    expect(screen.getByText('Primary Supervised Scholar')).toBeInTheDocument();
    expect(screen.getByText('Co-Supervised Scholar')).toBeInTheDocument();
    expect(screen.getByText('Legacy Unrecorded Scholar')).toBeInTheDocument();
    expect(screen.getByText('External Co-Supervised Scholar')).toBeInTheDocument();
    expect(screen.getByText('External Legacy Scholar')).toBeInTheDocument();

    expect(screen.getAllByText('Supervisor')).toHaveLength(1);
    expect(screen.getAllByText('Co-Supervisor')).toHaveLength(2);
    expect(screen.getAllByText('Role not recorded')).toHaveLength(2);

    expect(screen.getByText(/Batch: 2025–2027/)).toBeInTheDocument();
    expect(screen.getByText(/Batch: 2024–2026/)).toBeInTheDocument();
    expect(screen.queryByText(/Registered 2024/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Registered 2025/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Registered 2020/)).not.toBeInTheDocument();
  });
});
