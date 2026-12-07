import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { PublicNavbar } from '../../../components/common/PublicNavbar';
import { AuthProvider } from '../../../context/AuthContext';
import { authService } from '../../../services/authService';
import { PublicVisibilitySettingsSection } from '../components/PublicVisibilitySettingsSection';
import { AnveshanPublicRepositoryPage } from '../pages/AnveshanPublicRepositoryPage';
import { AnveshanPublicScholarProfilePage } from '../pages/AnveshanPublicScholarProfilePage';
import { AnveshanPublicScholarsPage } from '../pages/AnveshanPublicScholarsPage';
import { AnveshanPublicSupervisorProfilePage } from '../pages/AnveshanPublicSupervisorProfilePage';
import { AnveshanPublicSupervisorsPage } from '../pages/AnveshanPublicSupervisorsPage';
import { anveshanService } from '../services/anveshanService';
import {
  ManagerPublicSettings,
  PublicAnveshanRepository,
  PublicScholarCard,
  PublicScholarProfile,
  PublicSupervisorCard,
  PublicSupervisorProfile,
} from '../types/publicRepository';

const sampleSupervisorCard: PublicSupervisorCard = {
  id: 'sup-1111',
  slug: 'prof-arvind-mishra-sup1111',
  full_name: 'Prof. Arvind Mishra',
  photo_url: null,
  designation: 'Professor',
  department_or_subject: 'Computer Science & Engineering',
  campus_or_college: 'CSJMU Main Campus',
  research_centre_id: 'rc-1',
  research_centre_name: 'University Centre for AI Research',
  academic_qualifications: 'Ph.D. (IIT Kanpur)',
  research_interests: 'Graph Neural Networks, Scientometrics',
  public_achievements: 'DST Research Recognition 2025',
  scopus_verified: true,
  verified_scopus_id: '57194700845',
  scopus_profile_url: 'https://www.scopus.com/authid/detail.uri?authorId=57194700845',
  total_publications: 14,
  total_citations: 120,
  h_index: 6,
  public_scholars_count: 1,
  attribution: 'Source: Scopus (Elsevier)',
};

const sampleSupervisorProfile: PublicSupervisorProfile = {
  ...sampleSupervisorCard,
  public_bio: 'Principal Investigator for Knowledge Systems at CSJMU.',
  orcid: '0000-0001-2345-6789',
  scopus_subject_areas: ['Computer Science'],
  last_scopus_sync_at: '2026-12-01T10:00:00Z',
  publications: [
    {
      id: 'pub-1',
      source: 'SCOPUS',
      title: 'Graph Archives in Indian Universities',
      source_title: 'Journal of Scientometrics',
      year: 2025,
      doi: '10.1000/j.sciento.2025.01',
      cited_by_count: 18,
      authors_display: 'Mishra A., Verma A.',
      attribution: 'Source: Scopus (Elsevier)',
    },
    {
      id: 'pub-2',
      source: 'SAMIKSHA_CMS',
      title: 'SAMIKSHA University Monograph 2025',
      source_title: 'CSJMU Research Press',
      year: 2025,
      attribution: 'Source: SAMIKSHA Institutional Bulletin',
    },
  ],
  associated_scholars: [
    {
      id: 'sch-2222',
      slug: 'ananya-verma-sch2222',
      full_name: 'Ananya Verma',
      research_area: 'Graph Neural Networks for Scientific Literature',
      research_status: 'IN_PROGRESS',
      registration_year: 2024,
      is_current: true,
    },
  ],
};

const sampleScholarCard: PublicScholarCard = {
  id: 'sch-2222',
  slug: 'ananya-verma-sch2222',
  full_name: 'Ananya Verma',
  photo_url: null,
  department: 'Computer Science & Engineering',
  subject_name: 'Computer Science & Engineering',
  research_centre_id: 'rc-1',
  research_centre_name: 'University Centre for AI Research',
  campus_or_college: 'CSJMU Main Campus',
  supervisor_name: 'Prof. Arvind Mishra',
  supervisor_public_id: 'sup-1111',
  supervisor_public_slug: 'prof-arvind-mishra-sup1111',
  co_supervisor_name: 'Dr. Meera Kulkarni',
  research_area: 'Graph Neural Networks for Scientific Literature',
  registration_year: 2024,
  research_status: 'IN_PROGRESS',
  award_year: null,
  approved_achievements: 'Best Paper Award IEEE 2025',
  scopus_verified: true,
  verified_scopus_id: '57200011223',
  scopus_profile_url: 'https://www.scopus.com/authid/detail.uri?authorId=57200011223',
  total_publications: 4,
  total_citations: 22,
  h_index: 2,
  attribution: 'Source: Scopus (Elsevier)',
};

const sampleScholarProfile: PublicScholarProfile = {
  ...sampleScholarCard,
  public_bio: 'Doctoral researcher focusing on citation network graphs.',
  orcid: null,
  scopus_subject_areas: ['Artificial Intelligence'],
  last_scopus_sync_at: '2026-12-01T10:00:00Z',
  publications: [sampleSupervisorProfile.publications[0]],
};

const sampleRepository: PublicAnveshanRepository = {
  overview: {
    title: 'SHODHSETU — Research & Knowledge Creation',
    subtitle: 'Public institutional repository under Rig Veda pillar.',
    public_supervisors_count: 1,
    public_scholars_count: 1,
    active_centres_count: 1,
    verified_scopus_profiles_count: 2,
    published_samiksha_count: 1,
    verified_scopus_publications_count: 1,
    highlights_count: 2,
  },
  supervisors: [sampleSupervisorCard],
  scholars: [sampleScholarCard],
  research_centres: [
    {
      id: 'rc-1',
      name: 'University Centre for AI Research',
      centre_code: 'UCAI-01',
      centre_type: 'UNIVERSITY_SCHOOL',
      city_or_campus: 'CSJMU Main Campus',
      public_supervisors_count: 1,
      public_scholars_count: 1,
    },
  ],
  publications: sampleSupervisorProfile.publications,
  scopus_profiles: [
    {
      scholar_id: 'sup-1111',
      directory_role: 'SUPERVISOR',
      full_name: 'Prof. Arvind Mishra',
      designation: 'Professor',
      research_status: 'ACTIVE',
      department: 'Computer Science & Engineering',
      subject_name: 'Computer Science & Engineering',
      research_centre_name: 'University Centre for AI Research',
      scopus_author_id: '57194700845',
      scopus_profile_url: 'https://www.scopus.com/authid/detail.uri?authorId=57194700845',
      total_publications: 14,
      total_citations: 120,
      h_index: 6,
      attribution: 'Source: Scopus (Elsevier)',
    },
  ],
  highlights: [
    {
      id: 'spot-1',
      kind: 'SPOTLIGHT',
      title: 'CSJMU AI Research Excellence Spotlight',
      summary: 'Featured institutional research recognition under SAMIKSHA.',
      source_label: 'SAMIKSHA Researcher Spotlight',
    },
    {
      id: 'sup-ach-sup-1111',
      kind: 'SUPERVISOR_ACHIEVEMENT',
      title: 'Prof. Arvind Mishra — Research Recognition',
      summary: 'DST Research Recognition 2025',
      researcher_name: 'Prof. Arvind Mishra',
      researcher_url: '/anveshan/supervisors/prof-arvind-mishra-sup1111',
      source_label: 'University Centre for AI Research',
    },
  ],
  available_subjects: ['Computer Science & Engineering'],
  available_campuses: ['CSJMU Main Campus'],
  available_years: [2024],
};

describe('ANVESHAN Public Research Directory & Repository', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(authService, 'getToken').mockReturnValue(null);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('replaces "1. जल्दी आ रहा है" in PublicNavbar with "1. अन्वेषण" and routes to /anveshan', async () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <AuthProvider>
          <Routes>
            <Route path="/" element={<PublicNavbar currentTab="overview" />} />
            <Route path="/anveshan" element={<div data-testid="anveshan-landing-dest">ANVESHAN</div>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(screen.queryByText(/जल्दी आ रहा है/)).toBeNull();
    const anveshanBtn = screen.getAllByRole('button', { name: /1\. शोधसेतु/i })[0];
    expect(anveshanBtn).toBeInTheDocument();
    fireEvent.click(anveshanBtn);

    expect(await screen.findByTestId('anveshan-landing-dest')).toBeInTheDocument();
  });

  it('renders ANVESHAN Public Repository with all 7 sections and search controls', async () => {
    const spy = vi.spyOn(anveshanService, 'getPublicRepository').mockResolvedValue(sampleRepository);

    render(
      <MemoryRouter initialEntries={['/anveshan']}>
        <AnveshanPublicRepositoryPage />
      </MemoryRouter>
    );

    expect(await screen.findByText(/SHODHSETU — Research & Knowledge Creation/i)).toBeInTheDocument();
    expect(screen.getAllByText(/2\. Researchers Directory/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/3\. Research Scholars Directory/i)).toBeInTheDocument();
    expect(screen.getAllByText(/4\. Research Centres/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/5\. Publications Repository/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/6\. Scopus Research Profiles/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/7\. Research Highlights/i).length).toBeGreaterThan(0);

    expect(screen.getAllByText('Prof. Arvind Mishra').length).toBeGreaterThan(0);
    expect(screen.getByText('Ananya Verma')).toBeInTheDocument();
    // Scopus Verified is selected by default; switch to All Sources to verify SAMIKSHA monograph
    fireEvent.click(screen.getByRole('button', { name: /^All Sources \(/i }));
    expect(screen.getByText('SAMIKSHA University Monograph 2025')).toBeInTheDocument();
    expect(screen.getByText('CSJMU AI Research Excellence Spotlight')).toBeInTheDocument();

    // Search form re-queries backend cleanly
    fireEvent.change(screen.getByLabelText(/Search SHODHSETU Repository/i), {
      target: { value: 'Graph' },
    });
    fireEvent.submit(screen.getByRole('button', { name: /^Search$/i }).closest('form')!);
    await waitFor(() => {
      expect(spy).toHaveBeenCalledWith(expect.objectContaining({ search: 'Graph' }));
    });
  });

  it('renders Public Supervisor Directory & Profile distinguishing institutional and Scopus data', async () => {
    vi.spyOn(anveshanService, 'listPublicCentres').mockResolvedValue(sampleRepository.research_centres);
    vi.spyOn(anveshanService, 'listPublicSupervisors').mockResolvedValue([sampleSupervisorCard]);
    vi.spyOn(anveshanService, 'getPublicSupervisorProfile').mockResolvedValue(sampleSupervisorProfile);

    const { unmount } = render(
      <MemoryRouter initialEntries={['/anveshan/supervisors']}>
        <AnveshanPublicSupervisorsPage />
      </MemoryRouter>
    );
    expect(await screen.findByText('Prof. Arvind Mishra')).toBeInTheDocument();
    expect(screen.getByText(/Ph\.D\. \(IIT Kanpur\)/)).toBeInTheDocument();
    expect(screen.getByText('Source: Scopus (Elsevier)')).toBeInTheDocument();
    unmount();

    render(
      <MemoryRouter initialEntries={['/anveshan/supervisors/prof-arvind-mishra-sup1111']}>
        <Routes>
          <Route
            path="/anveshan/supervisors/:supervisorIdOrSlug"
            element={<AnveshanPublicSupervisorProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByText('Scopus Verified')).toBeInTheDocument();
    expect(
      screen.getByText('Publications and Citations: Scopus (Elsevier) • H-Index: Google Scholar'),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', { name: /Publications/i }));
    expect(screen.getByText('Graph Archives in Indian Universities')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', { name: /Ph\.D\. Supervision/i }));
    expect(screen.getByText('Ananya Verma')).toBeInTheDocument();
  });

  it('renders Public Research Scholars Directory & Profile and handles unavailable profile gracefully', async () => {
    vi.spyOn(anveshanService, 'listPublicCentres').mockResolvedValue(sampleRepository.research_centres);
    vi.spyOn(anveshanService, 'listPublicScholars').mockResolvedValue([sampleScholarCard]);
    vi.spyOn(anveshanService, 'getPublicScholarProfile')
      .mockResolvedValueOnce(sampleScholarProfile)
      .mockRejectedValueOnce(new Error('Public profile is not enabled'));

    const { unmount } = render(
      <MemoryRouter initialEntries={['/anveshan/scholars']}>
        <AnveshanPublicScholarsPage />
      </MemoryRouter>
    );
    expect(await screen.findByText('Ananya Verma')).toBeInTheDocument();
    expect(screen.getByText(/Dr\. Meera Kulkarni/)).toBeInTheDocument();
    unmount();

    const second = render(
      <MemoryRouter initialEntries={['/anveshan/scholars/ananya-verma-sch2222']}>
        <Routes>
          <Route
            path="/anveshan/scholars/:scholarIdOrSlug"
            element={<AnveshanPublicScholarProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    );
    expect(await screen.findByText('Best Paper Award IEEE 2025')).toBeInTheDocument();
    second.unmount();

    render(
      <MemoryRouter initialEntries={['/anveshan/scholars/private-scholar']}>
        <Routes>
          <Route
            path="/anveshan/scholars/:scholarIdOrSlug"
            element={<AnveshanPublicScholarProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    );
    expect(await screen.findByText(/Public scholar profile unavailable/i)).toBeInTheDocument();
  });

  it('manages default-private public visibility toggles in Manager view', async () => {
    const initialSettings: ManagerPublicSettings = {
      target_type: 'SCHOLAR',
      target_id: 'sch-1',
      target_name: 'Ananya Verma',
      public_slug: 'ananya-verma-sch1',
      is_public_visible: false,
      is_photo_public: false,
      is_qualifications_public: false,
      is_interests_public: false,
      is_co_supervisor_public: false,
      is_achievements_public: false,
    };
    const updatedSettings: ManagerPublicSettings = {
      ...initialSettings,
      is_public_visible: true,
      is_achievements_public: true,
    };

    vi.spyOn(anveshanService, 'getScholarPublicSettings').mockResolvedValue(initialSettings);
    const patchSpy = vi
      .spyOn(anveshanService, 'updateScholarPublicSettings')
      .mockResolvedValue(updatedSettings);
    const onUpdated = vi.fn();

    render(
      <PublicVisibilitySettingsSection
        targetType="SCHOLAR"
        targetId="sch-1"
        canManage={true}
        onUpdated={onUpdated}
      />
    );

    const visibleCheckbox = await screen.findByLabelText(
      /Enable public visibility in SHODHSETU Research Directory/i
    );
    expect(visibleCheckbox).not.toBeChecked();

    fireEvent.click(visibleCheckbox);
    fireEvent.click(screen.getByLabelText(/Show research achievements publicly/i));
    fireEvent.click(screen.getByRole('button', { name: /Save Public Visibility Settings/i }));

    await waitFor(() => {
      expect(patchSpy).toHaveBeenCalledWith(
        'sch-1',
        expect.objectContaining({
          is_public_visible: true,
          is_achievements_public: true,
        })
      );
      expect(onUpdated).toHaveBeenCalledWith(updatedSettings);
    });
  });

  it('renders Hindi central branding, collection switcher, and paginated publications', async () => {
    const manyPublications = Array.from({ length: 12 }, (_, idx) => ({
      id: `pub-${idx + 1}`,
      source: idx % 2 === 0 ? ('SCOPUS' as const) : ('SAMIKSHA_CMS' as const),
      title: `Repository Publication ${idx + 1}`,
      source_title: 'Journal of Knowledge Systems',
      year: 2025,
      authors_display: 'Mishra A.',
      attribution: idx % 2 === 0 ? 'Source: Scopus (Elsevier)' : 'Source: SAMIKSHA',
    }));

    vi.spyOn(anveshanService, 'getPublicRepository').mockResolvedValue({
      ...sampleRepository,
      publications: manyPublications,
    });

    render(
      <MemoryRouter initialEntries={['/anveshan']}>
        <AnveshanPublicRepositoryPage />
      </MemoryRouter>
    );

    expect(await screen.findByRole('heading', { name: 'शोधसेतु' })).toBeInTheDocument();
    expect(screen.getByText('केंद्रीय शोध एवं ज्ञान संग्रहालय')).toBeInTheDocument();

    // Publications are paginated at 10 per page across All Sources
    fireEvent.click(screen.getByRole('button', { name: /^All Sources \(/i }));
    expect(screen.getByText('Repository Publication 1')).toBeInTheDocument();
    expect(screen.queryByText('Repository Publication 11')).toBeNull();
    const nextBtn = screen.getByRole('button', { name: /Next/i });
    expect(nextBtn).not.toBeDisabled();
    expect(screen.getByTestId('pub-page-status')).toHaveTextContent('Page 1 of 2');
    fireEvent.click(nextBtn);
    expect(screen.getByTestId('pub-page-status')).toHaveTextContent('Page 2 of 2');
    expect(await screen.findByText('Repository Publication 11')).toBeInTheDocument();

    // Collection focus switcher isolates a section and restores all
    fireEvent.click(screen.getByRole('button', { name: /5\. Publications Repository/i }));
    expect(screen.queryByText(/3\. Research Scholars Directory/i)).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: /सम्पूर्ण संग्रह/i }));
    expect(screen.getByText(/3\. Research Scholars Directory/i)).toBeInTheDocument();
  });

  it('renders 10-section Manager Governance Workspace for FACULTY_RESEARCHER and saves section flags', async () => {
    const initialGov = {
      settings: {
        target_type: 'FACULTY_RESEARCHER' as const,
        target_id: 'sup-fac-1',
        target_name: 'Dr. Kavita Rao',
        public_slug: 'dr-kavita-rao',
        is_public_visible: false,
        is_photo_public: false,
        is_qualifications_public: false,
        is_interests_public: false,
        is_co_supervisor_public: false,
        is_achievements_public: false,
        is_identifiers_public: true,
        is_projects_public: false,
        is_ip_public: false,
        is_awards_public: false,
        is_historical_scholars_public: false,
      },
      faculty_category: 'FACULTY_RESEARCHER' as const,
      designation: 'Associate Professor',
      department_or_subject: 'Physics',
      research_centre_name: 'Quantum Centre',
      research_areas: [],
      research_keywords: [],
      scopus_verification_status: 'NOT_LINKED',
      is_scopus_public_enabled: false,
      publications_counts: { total_public: 0, scopus: 0, samiksha: 0, manual: 0 },
      supervision_counts: { total_canonical: 1, public_canonical: 0, historical: 1 },
      projects_count: 2,
      patents_count: 1,
      copyrights_count: 0,
      consultancies_count: 0,
      awards_count: 1,
      fellowships_count: 0,
      memberships_count: 0,
      historical_scholars_count: 1,
      documents: {
        has_cv_uploaded: false,
        cv_is_public_opted_in: false,
        cv_is_publicly_accessible: false,
        vault_total_count: 2,
        vault_approved_count: 1,
        vault_categories: ['HIGHEST_QUALIFICATION'],
      },
      public_preview: {
        id: 'sup-fac-1',
        slug: 'dr-kavita-rao',
        full_name: 'Dr. Kavita Rao',
        scopus_verified: false,
        public_scholars_count: 0,
        research_areas: [],
        research_keywords: [],
        scopus_subject_areas: [],
        publications: [],
        associated_scholars: [],
      },
    };

    const updatedSettings = {
      ...initialGov.settings,
      is_public_visible: true,
      is_projects_public: true,
    };

    vi.spyOn(anveshanService, 'getSupervisorPublicGovernance').mockResolvedValue(initialGov);
    const patchSpy = vi
      .spyOn(anveshanService, 'updateSupervisorPublicSettings')
      .mockResolvedValue(updatedSettings);

    render(
      <MemoryRouter>
        <PublicVisibilitySettingsSection
          targetType="FACULTY_RESEARCHER"
          targetId="sup-fac-1"
          canManage={true}
        />
      </MemoryRouter>
    );

    expect(await screen.findByTestId('manager-governance-workspace')).toBeInTheDocument();
    expect(screen.getAllByRole('tab')).toHaveLength(10);

    fireEvent.click(screen.getByLabelText(/Enable public visibility in SHODHSETU Research Directory/i));
    fireEvent.click(screen.getByRole('tab', { name: /Projects & Grants/i }));
    expect(await screen.findByTestId('governance-panel-projects')).toBeInTheDocument();
    fireEvent.click(screen.getByLabelText(/Show sponsored projects & grants publicly/i));

    const saveButtons = screen.getAllByRole('button', { name: /Save Public Visibility Settings/i });
    fireEvent.click(saveButtons[0]);

    await waitFor(() => {
      expect(patchSpy).toHaveBeenCalledWith(
        'sup-fac-1',
        expect.objectContaining({
          is_public_visible: true,
          is_projects_public: true,
        })
      );
    });
  });

  it('enforces Supervisor opt-in before Manager CV approval and supports Manager revocation', async () => {
    const govNotOptedIn = {
      settings: {
        target_type: 'SUPERVISOR' as const,
        target_id: 'sup-cv-mgr',
        target_name: 'Dr. Neha Kapoor',
        public_slug: 'dr-neha-kapoor',
        is_public_visible: true,
        is_photo_public: false,
        is_qualifications_public: false,
        is_interests_public: false,
        is_co_supervisor_public: false,
        is_achievements_public: false,
      },
      faculty_category: 'SUPERVISOR' as const,
      research_areas: [],
      research_keywords: [],
      scopus_verification_status: 'UNLINKED',
      is_scopus_public_enabled: false,
      publications_counts: {},
      supervision_counts: {},
      projects_count: 0,
      patents_count: 0,
      copyrights_count: 0,
      consultancies_count: 0,
      awards_count: 0,
      fellowships_count: 0,
      memberships_count: 0,
      historical_scholars_count: 0,
      documents: {
        has_cv_uploaded: true,
        cv_review_status: 'SUBMITTED',
        cv_latest_version_id: 'ver-1',
        cv_latest_version_number: 1,
        cv_latest_filename: 'neha_cv.pdf',
        cv_is_public_opted_in: false,
        cv_is_publicly_accessible: false,
        vault_total_count: 0,
        vault_approved_count: 0,
        vault_categories: [],
      },
      public_preview: {
        id: 'sup-cv-mgr',
        slug: 'dr-neha-kapoor',
        full_name: 'Dr. Neha Kapoor',
        scopus_verified: false,
        public_scholars_count: 0,
        research_areas: [],
        research_keywords: [],
        scopus_subject_areas: [],
        publications: [],
        associated_scholars: [],
      },
    };

    const govOptedIn = {
      ...govNotOptedIn,
      documents: {
        ...govNotOptedIn.documents,
        cv_is_public_opted_in: true,
      },
    };

    const govApproved = {
      ...govOptedIn,
      documents: {
        ...govOptedIn.documents,
        cv_review_status: 'APPROVED',
        cv_approved_version_id: 'ver-1',
        cv_approved_version_number: 1,
        cv_is_publicly_accessible: true,
      },
    };

    const govSpy = vi
      .spyOn(anveshanService, 'getSupervisorPublicGovernance')
      .mockResolvedValueOnce(govNotOptedIn)
      .mockResolvedValueOnce(govApproved);
    const approveSpy = vi
      .spyOn(anveshanService, 'approveDocumentVersion')
      .mockResolvedValue({} as any);
    const archiveSpy = vi
      .spyOn(anveshanService, 'archiveDocumentVersion')
      .mockResolvedValue({} as any);

    const { unmount } = render(
      <MemoryRouter>
        <PublicVisibilitySettingsSection
          targetType="SUPERVISOR"
          targetId="sup-cv-mgr"
          canManage={true}
        />
      </MemoryRouter>
    );

    expect(await screen.findByTestId('manager-governance-workspace')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', { name: /CV & Documents/i }));
    const approveBtnDisabled = await screen.findByRole('button', { name: /Approve Public CV/i });
    expect(approveBtnDisabled).toBeDisabled();
    unmount();

    govSpy.mockReset();
    govSpy.mockResolvedValueOnce(govOptedIn).mockResolvedValueOnce(govApproved);

    render(
      <MemoryRouter>
        <PublicVisibilitySettingsSection
          targetType="SUPERVISOR"
          targetId="sup-cv-mgr"
          canManage={true}
        />
      </MemoryRouter>
    );

    expect(await screen.findByTestId('manager-governance-workspace')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', { name: /CV & Documents/i }));
    const approveBtn = await screen.findByRole('button', { name: /Approve Public CV/i });
    expect(approveBtn).not.toBeDisabled();
    fireEvent.click(approveBtn);

    await waitFor(() => {
      expect(approveSpy).toHaveBeenCalledWith('ver-1', undefined);
    });

    const revokeBtn = await screen.findByRole('button', { name: /Revoke Public CV Approval/i });
    fireEvent.click(revokeBtn);
    await waitFor(() => {
      expect(archiveSpy).toHaveBeenCalledWith('ver-1', 'Public CV approval revoked by Manager.');
    });
  });
});
