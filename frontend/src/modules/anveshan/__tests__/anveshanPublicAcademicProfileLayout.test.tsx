import React, { useState } from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Button } from '@vyasa/ui';
import { AcademicProfileIdentityCard } from '../components/AnveshanPublicCards';
import { AnveshanPublicAcademicProfileLayout } from '../components/AnveshanPublicAcademicProfileLayout';
import { AnveshanCitationTrendChart } from '../components/AnveshanCitationTrendChart';
import { AnveshanPublicScholarProfilePage } from '../pages/AnveshanPublicScholarProfilePage';
import { AnveshanPublicResearchersPage } from '../pages/AnveshanPublicResearchersPage';
import { anveshanService } from '../services/anveshanService';

describe('AnveshanPublicAcademicProfileLayout', () => {
  it('renders loading, error, and empty states consistently', () => {
    const { rerender } = render(
      <MemoryRouter>
        <AnveshanPublicAcademicProfileLayout
          activeNav="scholars"
          eyebrow="Public Research Scholar Portfolio"
          bannerTitle="Academic Scholar Profile"
          bannerDescription="Approved scholar profile."
          breadcrumbs={[{ label: 'ANVESHAN', to: '/anveshan' }]}
          loading={true}
          loadingMessage="Loading scholar..."
          hasProfile={false}
          emptyTitle="Unavailable"
          emptyDescription="Profile is private."
          sections={[]}
          activeSection="overview"
          onSelectSection={vi.fn()}
        >
          <div />
        </AnveshanPublicAcademicProfileLayout>
      </MemoryRouter>
    );
    expect(screen.getByText('Loading scholar...')).toBeInTheDocument();

    rerender(
      <MemoryRouter>
        <AnveshanPublicAcademicProfileLayout
          activeNav="scholars"
          eyebrow="Public Research Scholar Portfolio"
          bannerTitle="Academic Scholar Profile"
          bannerDescription="Approved scholar profile."
          breadcrumbs={[{ label: 'ANVESHAN', to: '/anveshan' }]}
          loading={false}
          errorMessage="Profile unavailable"
          hasProfile={false}
          emptyTitle="Unavailable"
          emptyDescription="Profile is private."
          sections={[]}
          activeSection="overview"
          onSelectSection={vi.fn()}
        >
          <div />
        </AnveshanPublicAcademicProfileLayout>
      </MemoryRouter>
    );
    expect(screen.getByRole('alert')).toHaveTextContent('Profile unavailable');
    expect(screen.getByText('Unavailable')).toBeInTheDocument();
  });

  it('renders shared identity, KPIs (distinguishing unavailable from 0), optional action, and tab switching', () => {
    const onUpdateClick = vi.fn();

    const Harness: React.FC = () => {
      const [sec, setSec] = useState<'overview' | 'publications'>('overview');
      return (
        <MemoryRouter>
          <AnveshanPublicAcademicProfileLayout
            activeNav="supervisors"
            eyebrow="Academic Researcher Portfolio"
            bannerTitle="Academic Researcher Profile"
            bannerDescription="Approved university portfolio."
            breadcrumbs={[{ label: 'ANVESHAN', to: '/anveshan' }]}
            loading={false}
            hasProfile={true}
            emptyTitle="Unavailable"
            emptyDescription="Unavailable"
            identity={{
              fullName: 'Prof. Anju Dixit',
              roleLine: 'Professor • Computer Science',
              affiliationLine: 'School of Engineering',
              scopusVerified: false,
              totalPublications: 0,
              totalCitations: null,
              hIndex: null,
              lastSyncedAt: null,
              headerAction: (
                <Button size="sm" variant="outline" onClick={onUpdateClick}>
                  Update Profile
                </Button>
              ),
            }}
            sections={[
              { id: 'overview', label: 'Overview' },
              { id: 'publications', label: 'Publications (0)' },
            ]}
            activeSection={sec}
            onSelectSection={setSec}
          >
            {sec === 'overview' ? <div>Overview Panel Content</div> : <div>Publications Panel Content</div>}
          </AnveshanPublicAcademicProfileLayout>
        </MemoryRouter>
      );
    };

    render(<Harness />);

    expect(screen.getByRole('heading', { name: 'Academic Researcher Profile', level: 1 })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Prof. Anju Dixit', level: 2 })).toBeInTheDocument();
    // 0 is rendered as 0, null citation/sync KPIs are rendered as —, null H-index as Unavailable
    expect(screen.getAllByText('0').length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText('Unavailable')).toBeInTheDocument();
    expect(screen.getAllByText('—').length).toBeGreaterThanOrEqual(2);

    fireEvent.click(screen.getByRole('button', { name: 'Update Profile' }));
    expect(onUpdateClick).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole('tab', { name: 'Publications (0)' }));
    expect(screen.getByText('Publications Panel Content')).toBeInTheDocument();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders collapsible mobile section drawer at <= 960px and closes on selection', () => {
    const originalMatchMedia = window.matchMedia;
    window.matchMedia = vi.fn().mockImplementation((query: string) => ({
      matches: query.includes('960px'),
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));

    try {
      const MobileHarness: React.FC = () => {
        const [sec, setSec] = useState<'overview' | 'publications'>('overview');
        return (
          <MemoryRouter>
            <AnveshanPublicAcademicProfileLayout
              profileType="scholar"
              activeNav="scholars"
              eyebrow="Public Research Scholar Portfolio"
              bannerTitle="Academic Scholar Profile"
              bannerDescription="Approved scholar profile."
              breadcrumbs={[{ label: 'ANVESHAN', to: '/anveshan' }]}
              loading={false}
              hasProfile={true}
              emptyTitle="Unavailable"
              emptyDescription="Unavailable"
              identity={{
                fullName: 'Aarav Sharma',
                scopusVerified: false,
                totalPublications: 2,
              }}
              sections={[
                { id: 'overview', label: 'Overview', icon: 'overview' },
                { id: 'publications', label: 'Publications', icon: 'publications', count: 2 },
              ]}
              activeSection={sec}
              onSelectSection={setSec}
            >
              {sec === 'overview' ? <div>Mobile Overview</div> : <div>Mobile Publications</div>}
            </AnveshanPublicAcademicProfileLayout>
          </MemoryRouter>
        );
      };

      render(<MobileHarness />);

      const toggle = screen.getByTestId('mobile-section-drawer-toggle');
      expect(toggle).toHaveAttribute('aria-expanded', 'false');
      expect(screen.queryByRole('tab', { name: /Publications/i })).not.toBeInTheDocument();

      fireEvent.click(toggle);
      expect(toggle).toHaveAttribute('aria-expanded', 'true');
      fireEvent.click(screen.getByRole('tab', { name: /Publications/i }));

      expect(screen.getByText('Mobile Publications')).toBeInTheDocument();
      expect(screen.getByTestId('mobile-section-drawer-toggle')).toHaveAttribute('aria-expanded', 'false');
    } finally {
      window.matchMedia = originalMatchMedia;
    }
  });

  it('renders all 7 Scholar sidebar sections and supports direct ?section= URLs', async () => {
    vi.spyOn(anveshanService, 'getPublicScholarProfile').mockResolvedValue({
      id: 'sch-1',
      slug: 'aarav-sharma',
      full_name: 'Aarav Sharma',
      research_status: 'ENROLLED',
      scopus_verified: false,
      scopus_subject_areas: [],
      publications: [],
    });

    render(
      <MemoryRouter initialEntries={['/anveshan/scholars/aarav-sharma?section=cv']}>
        <Routes>
          <Route
            path="/anveshan/scholars/:scholarIdOrSlug"
            element={<AnveshanPublicScholarProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByTestId('portfolio-section-cv')).toBeInTheDocument();
    expect(screen.getByText('No public CV or documents available')).toBeInTheDocument();
    expect(screen.getAllByRole('tab')).toHaveLength(8);
  });

  it('resolves dual-role faculty on /anveshan/researchers/:id to canonical Supervisor portfolio and citation trends', async () => {
    vi.spyOn(anveshanService, 'getPublicResearcherProfile').mockResolvedValue({
      scholar_id: 'sup-dual-1',
      full_name: 'Dr. Kavita Rao',
      directory_role: 'SUPERVISOR',
      supervisor_id: 'sup-dual-1',
      designation: 'Professor',
      research_status: 'SUPERVISOR',
      scopus_author_id: '57200088888',
      scopus_profile_url: 'https://www.scopus.com/authid/detail.uri?authorId=57200088888',
      total_publications: 10,
      total_citations: 120,
      h_index: 6,
      attribution: 'Data retrieved from Scopus',
      publications: [],
      yearly_trends: [{ year: 2024, publications: 2, citations: 35 }],
    });

    const supSpy = vi.spyOn(anveshanService, 'getPublicSupervisorProfile').mockResolvedValue({
      id: 'sup-dual-1',
      slug: 'dr-kavita-rao',
      full_name: 'Dr. Kavita Rao',
      photo_url: '/uploads/kavita.jpg',
      designation: 'Professor',
      department_or_subject: 'Physics',
      research_centre_name: 'Quantum Centre',
      academic_qualifications: 'Ph.D. (IIT Delhi)',
      scopus_verified: true,
      verified_scopus_id: '57200088888',
      total_publications: 10,
      total_citations: 120,
      h_index: 6,
      public_scholars_count: 1,
      attribution: 'Data retrieved from Scopus',
      scopus_subject_areas: [],
      publications: [],
      associated_scholars: [],
      yearly_trends: [
        { year: 2024, publications: 2, citations: 35 },
        { year: 2023, publications: 1, citations: 18 },
      ],
      citations_entitlement_status: 'AVAILABLE',
      annual_citations_available: true,
    });

    render(
      <MemoryRouter initialEntries={['/anveshan/researchers/sup-dual-1?section=trends']}>
        <Routes>
          <Route
            path="/anveshan/researchers/:scholarId"
            element={<AnveshanPublicResearchersPage />}
          />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByTestId('citation-trend-chart')).toBeInTheDocument();
    expect(supSpy).toHaveBeenCalledWith('sup-dual-1');
    expect(screen.getAllByRole('tab')).toHaveLength(11);
    expect(screen.getByText('Source: Data retrieved from Scopus')).toBeInTheDocument();
    expect(screen.getAllByText('18').length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText('35').length).toBeGreaterThanOrEqual(2);
  });

  it('renders unavailable state in AnveshanCitationTrendChart when annual citation data is unavailable', () => {
    render(
      <AnveshanCitationTrendChart
        trends={[{ year: 2024, publications: 3, citations: null }]}
        scopusVerified={true}
        annualCitationsAvailable={false}
        citationsEntitlementStatus="ENTITLEMENT_RESTRICTED"
      />
    );

    expect(screen.getByText('Annual citation data unavailable')).toBeInTheDocument();
    expect(screen.queryByTestId('citation-trend-chart')).not.toBeInTheDocument();
  });

  it('renders all 6 Researcher Scopus sidebar sections and supports direct ?section= URLs', async () => {
    vi.spyOn(anveshanService, 'getPublicResearcherProfile').mockResolvedValue({
      scholar_id: 'res-1',
      full_name: 'Dr. Meera Iyer',
      directory_role: 'SUPERVISOR',
      research_status: 'ACTIVE',
      scopus_author_id: '57200099999',
      scopus_profile_url: 'https://www.scopus.com/authid/detail.uri?authorId=57200099999',
      total_publications: 5,
      total_citations: 42,
      h_index: 3,
      attribution: 'Data retrieved from Scopus',
      publications: [],
      yearly_trends: [],
    });

    render(
      <MemoryRouter initialEntries={['/anveshan/researchers/res-1?section=trends']}>
        <Routes>
          <Route
            path="/anveshan/researchers/:scholarId"
            element={<AnveshanPublicResearchersPage />}
          />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByTestId('portfolio-section-trends')).toBeInTheDocument();
    expect(screen.getByText('Annual citation data unavailable')).toBeInTheDocument();
    expect(screen.getAllByRole('tab')).toHaveLength(6);
  });

  it('renders all 5 Research Metrics cards (Total Publications, Scopus Indexed Publications, Total Citations, H-Index, Last Synced)', () => {
    render(
      <MemoryRouter>
        <AcademicProfileIdentityCard
          fullName="Dr. Asha Verma"
          scopusVerified={true}
          verifiedScopusId="57194700845"
          totalPublications={3}
          scopusIndexedPublications={3}
          totalAllPublications={5}
          totalCitations={120}
          hIndex={null}
          lastSyncedAt="2026-12-01T10:00:00Z"
        />
      </MemoryRouter>
    );

    expect(screen.getByText('Total Publications')).toBeInTheDocument();
    expect(screen.getByText('5')).toBeInTheDocument();
    expect(screen.getByText('Scopus Indexed Publications')).toBeInTheDocument();
    expect(screen.getByText('3')).toBeInTheDocument();
    expect(screen.getByText('Total Citations')).toBeInTheDocument();
    expect(screen.getByText('120')).toBeInTheDocument();
    expect(screen.getByText('H-Index')).toBeInTheDocument();
    expect(screen.getByText('Unavailable')).toBeInTheDocument();
    expect(screen.getByText('Last Synced')).toBeInTheDocument();
  });
});
