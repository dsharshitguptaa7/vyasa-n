import React from 'react';
import { describe, it, expect, vi, afterEach } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { AnveshanPublicRepositoryPage } from '../pages/AnveshanPublicRepositoryPage';
import { anveshanService } from '../services/anveshanService';
import type { PublicAnveshanRepository } from '../types/publicRepository';

const baseRepo: PublicAnveshanRepository = {
  overview: {
    title: 'SHODHSETU — Research & Knowledge Creation',
    subtitle: 'CSJMU Kanpur',
    public_supervisors_count: 1,
    public_faculty_researchers_count: 0,
    public_scholars_count: 1,
    active_centres_count: 1,
    verified_scopus_profiles_count: 2,
    published_samiksha_count: 0,
    verified_scopus_publications_count: 1,
    highlights_count: 0,
  },
  supervisors: [
    {
      id: 'sup-1',
      slug: 'dr-ananya-verma',
      full_name: 'Dr. Ananya Verma',
      designation: 'Professor',
      department_or_subject: 'Computer Science',
      research_centre_name: 'AI Centre',
      scopus_verified: true,
      verified_scopus_id: '57200011223',
      public_scholars_count: 1,
    },
  ],
  faculty_researchers: [],
  scholars: [
    {
      id: 'sch-1',
      slug: 'rohan-gupta',
      full_name: 'Rohan Gupta',
      subject_name: 'Computer Science',
      research_centre_name: 'AI Centre',
      research_area: 'Federated Learning',
      research_status: 'ACTIVE',
      scopus_verified: false,
    },
  ],
  research_centres: [
    {
      id: 'rc-1',
      name: 'AI Centre',
      centre_type: 'UNIVERSITY_CENTRE',
      city_or_campus: 'Main Campus',
      public_supervisors_count: 1,
      public_scholars_count: 1,
    },
  ],
  publications: [
    {
      id: 'pub-1',
      source: 'SCOPUS',
      title: 'Federated Learning in Healthcare',
      source_title: 'IEEE Access',
      year: 2024,
      doi: '10.1109/ACCESS.2024.1',
      external_url: 'https://www.scopus.com/record/display.uri?eid=2-s2.0-1',
      cited_by_count: 12,
      authors_display: 'Verma A., Gupta R.',
      attribution: 'Source: Scopus (Elsevier)',
    },
  ],
  scopus_profiles: [
    {
      scholar_id: 'res-only-1',
      full_name: 'Dr. Meera Nair',
      directory_role: 'SCHOLAR',
      subject_name: 'Physics',
      research_centre_name: 'Quantum Centre',
      research_status: 'ACTIVE',
      scopus_author_id: '57200055555',
      data_source: 'SCOPUS',
      attribution: 'Source: Scopus (Elsevier)',
    },
  ],
  highlights: [],
  available_subjects: ['Computer Science', 'Physics'],
  available_campuses: ['Main Campus'],
  available_years: [2024, 2023],
};

afterEach(() => {
  vi.restoreAllMocks();
});

describe('ANVESHAN Public Repository Inline Search', () => {
  it('renders inline search results directly below search box on Search click and preserves entity-specific View Profile routing', async () => {
    const repoSpy = vi
      .spyOn(anveshanService, 'getPublicRepository')
      .mockResolvedValue(baseRepo);

    render(
      <MemoryRouter>
        <AnveshanPublicRepositoryPage />
      </MemoryRouter>
    );

    const input = await screen.findByLabelText('Search SHODHSETU Repository');
    expect(screen.queryByTestId('inline-search-results')).not.toBeInTheDocument();

    fireEvent.change(input, { target: { value: 'Federated' } });
    fireEvent.click(screen.getByRole('button', { name: 'Search' }));

    const resultsPanel = await screen.findByTestId('inline-search-results');
    expect(resultsPanel).toBeInTheDocument();
    expect(input).toHaveValue('Federated');
    expect(repoSpy).toHaveBeenCalledWith(expect.objectContaining({ search: 'Federated' }));

    // Verify View Profile links route by entity type
    const links = screen.getAllByRole('link', { name: /View Profile/i });
    const hrefs = links.map((l) => l.getAttribute('href'));
    expect(hrefs).toContain('/anveshan/supervisors/dr-ananya-verma');
    expect(hrefs).toContain('/anveshan/scholars/rohan-gupta');
    expect(hrefs).toContain('/anveshan/researchers/res-only-1');

    // Publication link
    const pubLink = screen.getByRole('link', { name: /View Publication/i });
    expect(pubLink).toHaveAttribute(
      'href',
      'https://www.scopus.com/record/display.uri?eid=2-s2.0-1'
    );
  });

  it('supports Enter key submission, Advanced Filters, and empty/error states', async () => {
    const repoSpy = vi
      .spyOn(anveshanService, 'getPublicRepository')
      .mockResolvedValueOnce(baseRepo)
      .mockResolvedValueOnce({
        ...baseRepo,
        supervisors: [],
        scholars: [],
        publications: [],
        scopus_profiles: [],
      });

    render(
      <MemoryRouter>
        <AnveshanPublicRepositoryPage />
      </MemoryRouter>
    );

    const input = await screen.findByLabelText('Search SHODHSETU Repository');
    fireEvent.change(input, { target: { value: 'NonexistentQueryXYZ' } });
    fireEvent.submit(input.closest('form')!);

    expect(await screen.findByText('No matching public records found')).toBeInTheDocument();

    // Open Advanced Filters and verify Entity Type, Publication Year, Scopus Verification
    fireEvent.click(screen.getByRole('button', { name: 'Advanced Filters' }));
    expect(screen.getByLabelText('Entity Type')).toBeInTheDocument();
    expect(screen.getByLabelText('Publication Year')).toBeInTheDocument();
    expect(screen.getByLabelText('Scopus Verification')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Publication Year'), { target: { value: '2024' } });
    fireEvent.change(screen.getByLabelText('Scopus Verification'), { target: { value: 'VERIFIED' } });

    await waitFor(() => {
      expect(repoSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          year: 2024,
          scopus_verified_only: true,
        })
      );
    });
  });
});
