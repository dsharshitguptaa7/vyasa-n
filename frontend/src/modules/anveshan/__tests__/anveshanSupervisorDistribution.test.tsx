import React, { useState } from 'react';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { AnveshanDirectoryAnalytics } from '../components/AnveshanDirectoryAnalytics';
import { PhdResearchCentre, PhdSupervisor } from '../types/anveshan';

function makeCentre(
  idx: number,
  overrides: Partial<PhdResearchCentre> = {}
): PhdResearchCentre {
  return {
    id: `rc-${idx}`,
    centre_code: `RC-${String(idx).padStart(3, '0')}`,
    name: `Research Centre ${String(idx).padStart(3, '0')}`,
    centre_type: 'AFFILIATED_COLLEGE_CENTRE',
    city_or_campus: idx % 2 === 0 ? 'Kanpur' : 'Lucknow',
    is_active: true,
    supervisor_count: 0,
    active_supervisor_count: 0,
    candidate_count: 0,
    created_by_user_id: 'u1',
    created_at: '2026-09-01T10:00:00Z',
    updated_at: '2026-09-01T10:00:00Z',
    ...overrides,
  };
}

function makeSupervisor(idx: number, centreId: string): PhdSupervisor {
  return {
    id: `sup-${idx}`,
    full_name: `Prof. Supervisor ${idx}`,
    research_centre_id: centreId,
    is_active: true,
    created_by_user_id: 'u1',
    created_at: '2026-09-01T10:00:00Z',
    updated_at: '2026-09-01T10:00:00Z',
  } as PhdSupervisor;
}

describe('Supervisor Distribution by Research Centre', () => {
  it('handles 301-centre scenario with compact summary, Top 5/10 toggle, and paginated directory', () => {
    // 301 centres: 15 have supervisors (counts 15 down to 1), 286 have 0 supervisors
    const centres: PhdResearchCentre[] = Array.from({ length: 301 }, (_, i) => {
      const idx = i + 1;
      const count = idx <= 15 ? 16 - idx : 0;
      return makeCentre(idx, {
        supervisor_count: count,
        active_supervisor_count: count,
        city_or_campus: idx % 3 === 0 ? 'Unnao' : idx % 2 === 0 ? 'Kanpur' : 'Lucknow',
      });
    });

    const supervisors: PhdSupervisor[] = [];
    let supCounter = 1;
    for (const c of centres) {
      for (let k = 0; k < (c.supervisor_count || 0); k++) {
        supervisors.push(makeSupervisor(supCounter++, c.id));
      }
    }

    const onSelect = vi.fn();
    const onClear = vi.fn();

    render(
      <AnveshanDirectoryAnalytics
        centres={centres}
        supervisors={supervisors}
        onSelectCentreFromChart={onSelect}
        onClearSelectedCentre={onClear}
        onFilterZeroSupervisorCentres={vi.fn()}
      />
    );

    // Summary strip derives exact counts from API data
    const summaryRegion = screen.getByRole('region', {
      name: 'Supervisor distribution summary',
    });
    expect(within(summaryRegion).getByText('301')).toBeInTheDocument();
    expect(within(summaryRegion).getByText('15')).toBeInTheDocument();
    expect(within(summaryRegion).getByText('120')).toBeInTheDocument();

    // Default Top 5 view renders only 5 bars (not 301)
    const topRegion = screen.getByRole('region', {
      name: 'Top 5 research centres by supervisor count',
    });
    const top5Buttons = within(topRegion).getAllByRole('button');
    expect(top5Buttons).toHaveLength(5);
    expect(top5Buttons[0]).toHaveTextContent('Research Centre 001');
    expect(top5Buttons[0]).toHaveTextContent('15');
    expect(top5Buttons[4]).toHaveTextContent('Research Centre 005');
    expect(top5Buttons[4]).toHaveTextContent('11');

    // Switch to Top 10
    fireEvent.click(screen.getByRole('button', { name: 'Top 10' }));
    const top10Region = screen.getByRole('region', {
      name: 'Top 10 research centres by supervisor count',
    });
    const top10Buttons = within(top10Region).getAllByRole('button');
    expect(top10Buttons).toHaveLength(10);
    expect(top10Buttons[9]).toHaveTextContent('Research Centre 010');
    expect(top10Buttons[9]).toHaveTextContent('6');

    // All Research Centres is collapsed by default
    const collapseBtn = screen.getByRole('button', { name: /All Research Centres \(301\)/i });
    expect(collapseBtn).toHaveAttribute('aria-expanded', 'false');

    // Open All Research Centres directory
    fireEvent.click(collapseBtn);
    expect(collapseBtn).toHaveAttribute('aria-expanded', 'true');
    expect(
      screen.getByText((_, el) => el?.tagName === 'SPAN' && el.textContent === '301 matching centres')
    ).toBeInTheDocument();
    expect(
      screen.getByText((_, el) => el?.tagName === 'SPAN' && el.textContent === 'Page 1 of 31')
    ).toBeInTheDocument();

    const dirRegion = screen.getByRole('region', {
      name: 'Filtered research centres directory',
    });
    expect(within(dirRegion).getAllByRole('button')).toHaveLength(10);

    // Navigate to Page 2
    fireEvent.click(screen.getByRole('button', { name: 'Next page' }));
    expect(
      screen.getByText((_, el) => el?.tagName === 'SPAN' && el.textContent === 'Page 2 of 31')
    ).toBeInTheDocument();
    expect(screen.getByText(/Showing 11–20 of 301/i)).toBeInTheDocument();

    // Navigate back to Page 1
    fireEvent.click(screen.getByRole('button', { name: 'Previous page' }));
    expect(
      screen.getByText((_, el) => el?.tagName === 'SPAN' && el.textContent === 'Page 1 of 31')
    ).toBeInTheDocument();
  });

  it('shows empty state in Top Research Centres when all centres have zero supervisors and preserves them in directory', () => {
    const centres = [
      makeCentre(1, { name: 'Alpha Zero', city_or_campus: 'Kanpur', supervisor_count: 0 }),
      makeCentre(2, { name: 'Beta Zero', city_or_campus: 'Lucknow', supervisor_count: 0 }),
    ];

    render(
      <AnveshanDirectoryAnalytics
        centres={centres}
        supervisors={[]}
        onSelectCentreFromChart={vi.fn()}
        onFilterZeroSupervisorCentres={vi.fn()}
      />
    );

    expect(screen.getByText('No centres with assigned supervisors')).toBeInTheDocument();

    // Open directory and verify zero-supervisor centres are preserved
    fireEvent.click(screen.getByRole('button', { name: /All Research Centres \(2\)/i }));
    const dirRegion = screen.getByRole('region', {
      name: 'Filtered research centres directory',
    });
    expect(within(dirRegion).getByText(/Alpha Zero/)).toBeInTheDocument();
    expect(within(dirRegion).getByText(/Beta Zero/)).toBeInTheDocument();
  });

  it('supports search by name/district, district filtering, assignment filters, and empty search results', () => {
    const centres = [
      makeCentre(1, { name: 'UIET Engineering', city_or_campus: 'Kanpur', supervisor_count: 4 }),
      makeCentre(2, { name: 'DAV College', city_or_campus: 'Kanpur', supervisor_count: 0 }),
      makeCentre(3, { name: 'Lucknow Science Centre', city_or_campus: 'Lucknow', supervisor_count: 2 }),
      makeCentre(4, { name: 'Unnao Arts Centre', city_or_campus: 'Unnao', supervisor_count: 0 }),
    ];

    render(
      <AnveshanDirectoryAnalytics
        centres={centres}
        supervisors={[]}
        onSelectCentreFromChart={vi.fn()}
        onFilterZeroSupervisorCentres={vi.fn()}
      />
    );

    fireEvent.click(screen.getByRole('button', { name: /All Research Centres \(4\)/i }));

    // Filter: With Supervisors
    fireEvent.click(screen.getByRole('button', { name: 'With Supervisors' }));
    expect(
      screen.getByText((_, el) => el?.tagName === 'SPAN' && el.textContent === '2 matching centres')
    ).toBeInTheDocument();

    // Filter: Without Supervisors
    fireEvent.click(screen.getByRole('button', { name: 'Without Supervisors' }));
    expect(
      screen.getByText((_, el) => el?.tagName === 'SPAN' && el.textContent === '2 matching centres')
    ).toBeInTheDocument();

    // Reset to All Centres, filter by District = Kanpur
    fireEvent.click(screen.getByRole('button', { name: 'All Centres' }));
    fireEvent.change(screen.getByLabelText('District / Campus'), {
      target: { value: 'Kanpur' },
    });
    expect(
      screen.getByText((_, el) => el?.tagName === 'SPAN' && el.textContent === '2 matching centres')
    ).toBeInTheDocument();

    // Search by centre name
    fireEvent.change(screen.getByLabelText('Search Centre or District'), {
      target: { value: 'UIET' },
    });
    expect(
      screen.getByText((_, el) => el?.tagName === 'SPAN' && el.textContent === '1 matching centre')
    ).toBeInTheDocument();

    // Empty search results
    fireEvent.change(screen.getByLabelText('Search Centre or District'), {
      target: { value: 'NonExistentCentreXYZ' },
    });
    expect(screen.getByText('No matching research centres')).toBeInTheDocument();

    // Reset filters restores all 4 centres
    fireEvent.click(screen.getByRole('button', { name: 'Reset Directory Filters' }));
    expect(
      screen.getByText((_, el) => el?.tagName === 'SPAN' && el.textContent === '4 matching centres')
    ).toBeInTheDocument();
  });

  it('preserves explicit centre selection across search/filter/page changes and supports Clear Selection', () => {
    const centres = Array.from({ length: 15 }, (_, i) =>
      makeCentre(i + 1, {
        name: `Centre ${i + 1}`,
        city_or_campus: i % 2 === 0 ? 'Kanpur' : 'Lucknow',
        supervisor_count: 15 - i,
      })
    );

    const Harness = () => {
      const [selectedId, setSelectedId] = useState<string>('');
      return (
        <AnveshanDirectoryAnalytics
          centres={centres}
          supervisors={[]}
          activeChartCentreId={selectedId}
          onSelectCentreFromChart={(c) => setSelectedId(c.id)}
          onClearSelectedCentre={() => setSelectedId('')}
          onFilterZeroSupervisorCentres={vi.fn()}
        />
      );
    };

    render(<Harness />);

    // Click Top 1 centre bar
    const topRegion = screen.getByRole('region', {
      name: 'Top 5 research centres by supervisor count',
    });
    fireEvent.click(within(topRegion).getAllByRole('button')[0]);

    const statusBar = screen.getByRole('status');
    expect(statusBar).toHaveTextContent('Selected: Centre 1');

    // Open directory and change search, district, filter, and page
    fireEvent.click(screen.getByRole('button', { name: /All Research Centres \(15\)/i }));
    fireEvent.click(screen.getByRole('button', { name: 'Next page' }));
    fireEvent.change(screen.getByLabelText('District / Campus'), {
      target: { value: 'Lucknow' },
    });
    fireEvent.change(screen.getByLabelText('Search Centre or District'), {
      target: { value: 'Centre 2' },
    });

    // Selection must still be preserved!
    expect(screen.getByRole('status')).toHaveTextContent('Selected: Centre 1');

    // Clear Selection clears it
    fireEvent.click(screen.getByRole('button', { name: 'Clear Selection' }));
    expect(screen.queryByRole('status')).not.toBeInTheDocument();
  });
});
