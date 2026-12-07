import { describe, it, expect } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, within } from '@testing-library/react';
import { PublicPublicationsList } from '../components/AnveshanPublicCards';
import { PublicAssociatedPublication } from '../types/publicRepository';

const makePub = (
  id: number,
  source: 'SCOPUS' | 'MANUAL' | 'SAMIKSHA_CMS',
  title: string,
  year = 2025,
  category = 'JOURNAL'
): PublicAssociatedPublication => ({
  id: `${source}-${id}`,
  title,
  source,
  year,
  category,
  authors_display: 'Dr. Test Author',
  source_title: 'Test Journal',
  cited_by_count: source === 'SCOPUS' ? 5 : null,
  doi: null,
  external_url: null,
  attribution: null,
  research_centres: [],
});

const SAMPLE_PUBS: PublicAssociatedPublication[] = [
  makePub(1, 'SCOPUS', 'Scopus Paper Alpha', 2025, 'JOURNAL'),
  makePub(2, 'SCOPUS', 'Scopus Paper Beta', 2024, 'CONFERENCE_PAPER'),
  makePub(3, 'MANUAL', 'Self-Reported Paper Gamma', 2025, 'JOURNAL'),
  makePub(4, 'MANUAL', 'Self-Reported Book Delta', 2023, 'BOOK'),
];

describe('PublicPublicationsList — Source Filter Tabs', () => {
  it('renders tabs in order: Scopus Verified, Self-Reported, All Sources with Scopus Verified active by default', () => {
    render(<PublicPublicationsList publications={SAMPLE_PUBS} />);

    const group = screen.getByRole('group', { name: 'Filter publications by source' });
    const buttons = within(group).getAllByRole('button');
    expect(buttons.map((b) => b.textContent?.trim())).toEqual([
      'Scopus Verified (2)',
      'Self-Reported (2)',
      'All Sources (4)',
    ]);

    // Scopus Verified is default selected
    expect(buttons[0]).toHaveAttribute('aria-pressed', 'true');
    expect(buttons[1]).toHaveAttribute('aria-pressed', 'false');
    expect(buttons[2]).toHaveAttribute('aria-pressed', 'false');

    // Only Scopus publications are visible initially
    expect(screen.getByText('Scopus Paper Alpha')).toBeInTheDocument();
    expect(screen.getByText('Scopus Paper Beta')).toBeInTheDocument();
    expect(screen.queryByText('Self-Reported Paper Gamma')).not.toBeInTheDocument();
    expect(screen.queryByText('Self-Reported Book Delta')).not.toBeInTheDocument();
  });

  it('switches between Scopus Verified, Self-Reported, and All Sources and preserves selection across interactions', () => {
    const { rerender } = render(<PublicPublicationsList publications={SAMPLE_PUBS} />);

    const group = screen.getByRole('group', { name: 'Filter publications by source' });
    const [scopusBtn, selfBtn, allBtn] = within(group).getAllByRole('button');

    // Switch to Self-Reported
    fireEvent.click(selfBtn);
    expect(selfBtn).toHaveAttribute('aria-pressed', 'true');
    expect(scopusBtn).toHaveAttribute('aria-pressed', 'false');
    expect(screen.getByText('Self-Reported Paper Gamma')).toBeInTheDocument();
    expect(screen.getByText('Self-Reported Book Delta')).toBeInTheDocument();
    expect(screen.queryByText('Scopus Paper Alpha')).not.toBeInTheDocument();

    // Changing search or category tab preserves selected source tab
    const searchInput = screen.getByLabelText('Filter publications list');
    fireEvent.change(searchInput, { target: { value: 'Gamma' } });
    expect(selfBtn).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByText('Self-Reported Paper Gamma')).toBeInTheDocument();
    fireEvent.change(searchInput, { target: { value: '' } });

    // Re-render preserves selected source tab
    rerender(<PublicPublicationsList publications={[...SAMPLE_PUBS]} />);
    expect(within(screen.getByRole('group', { name: 'Filter publications by source' })).getAllByRole('button')[1]).toHaveAttribute('aria-pressed', 'true');

    // Switch to All Sources
    fireEvent.click(allBtn);
    expect(allBtn).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByText('Scopus Paper Alpha')).toBeInTheDocument();
    expect(screen.getByText('Self-Reported Paper Gamma')).toBeInTheDocument();

    // Switch back to Scopus Verified
    fireEvent.click(scopusBtn);
    expect(scopusBtn).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByText('Scopus Paper Alpha')).toBeInTheDocument();
    expect(screen.queryByText('Self-Reported Paper Gamma')).not.toBeInTheDocument();
  });

  it('falls back to showing all publications when no Scopus publications exist', () => {
    const nonScopusPubs: PublicAssociatedPublication[] = [
      makePub(1, 'MANUAL', 'Only Self-Reported Paper', 2025, 'JOURNAL'),
      makePub(2, 'SAMIKSHA_CMS', 'Only SAMIKSHA Paper', 2024, 'JOURNAL'),
    ];
    render(<PublicPublicationsList publications={nonScopusPubs} />);

    expect(screen.getByText('Only Self-Reported Paper')).toBeInTheDocument();
    expect(screen.getByText('Only SAMIKSHA Paper')).toBeInTheDocument();
  });
});
