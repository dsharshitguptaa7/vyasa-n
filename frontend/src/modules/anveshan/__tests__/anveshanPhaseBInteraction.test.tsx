import React, { useState } from 'react';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { Modal } from '@vyasa/ui';
import { AnveshanDirectoryAnalytics } from '../components/AnveshanDirectoryAnalytics';
import { AnveshanPublicSubNav } from '../components/AnveshanPublicCards';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { SupervisorFullProfileEditor } from '../components/SupervisorFullProfileEditor';
import { AnveshanPublicResearchersPage } from '../pages/AnveshanPublicResearchersPage';
import { AnveshanPublicSupervisorsPage } from '../pages/AnveshanPublicSupervisorsPage';
import { anveshanService } from '../services/anveshanService';
import type { PhdResearchCentre, PhdRoutingSubject, PhdSupervisor } from '../types/anveshan';
import type {
  PublicSupervisorCard,
  SupervisorFullEditorWorkspace,
} from '../types/publicRepository';

const baseWorkspace: SupervisorFullEditorWorkspace = {
  supervisor_id: 'sup-1',
  slug: 'dr-anju-dixit-sup1',
  full_name: 'Anju Dixit',
  employee_or_faculty_code: 'T3287A',
  designation: 'Professor',
  email: 'anjud2@gmail.com',
  phone: '7894561230',
  subject_id: 'subj-1',
  subject_name: 'Physics',
  research_centre_id: 'rc-1',
  research_centre_name: 'JANTA MAHAVIDYALAYA',
  has_photo: false,
  photo_preview_url: null,
  primary_research_area: 'Quantum Optics',
  research_areas: ['Photonics'],
  research_expertise: 'Laser physics',
  research_interests: 'Quantum sensing',
  research_keywords: ['Optics'],
  public_bio: 'Professor of Physics.',
  orcid: '0000-0001-2345-6789',
  scopus_author_id: '7102624974',
  verified_scopus_id: '7102624974',
  scopus_verification_status: 'VERIFIED',
  wos_researcher_id: null,
  google_scholar_url: null,
  research_achievements: 'Best Researcher 2024',
  professional_recognitions: null,
  has_cv: false,
  cv_filename: null,
  cv_size_bytes: null,
  cv_uploaded_at: null,
  is_cv_public: false,
  is_photo_public: true,
  is_public_profile_enabled: true,
  is_manager_approved: true,
  publications: [
    {
      id: 'pub-1',
      source: 'MANUAL',
      publication_type: 'JOURNAL',
      title: 'Quantum Interferometry Review',
      authors: 'Anju Dixit',
      venue_name: 'Physics Letters',
      publisher: 'Elsevier',
      publication_year: 2024,
      volume: '12',
      issue: '1',
      page_numbers: '10-20',
      doi: '10.1000/test',
      indexing: 'SCOPUS',
      issn_isbn: null,
      publication_url: null,
      is_editable: true,
    },
  ],
  projects: [],
  patents: [],
  copyrights: [],
  consultancies: [],
  scholars: [],
  awards: [],
  fellowships: [],
  memberships: [],
  subjects: [{ id: 'subj-1', name: 'Physics', code: 'PHY' }],
  research_centres: [{ id: 'rc-1', name: 'JANTA MAHAVIDYALAYA', city_or_campus: 'Ajeetmal' }],
  metrics: {
    total_publications: 1,
    total_citations: 15,
    h_index: 2,
    scopus_last_synced_at: null,
  },
  session_expires_at: new Date(Date.now() + 1800_000).toISOString(),
};

describe('ANVESHAN Phase B — Interaction & Accessibility', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('B1: ConfirmDialog supports cancel, confirm, and loading lock', () => {
    const onConfirm = vi.fn();
    const onCancel = vi.fn();
    const { rerender } = render(
      <ConfirmDialog
        isOpen
        title="Remove Publication?"
        message="This record will be permanently removed."
        confirmLabel="Remove"
        variant="danger"
        onConfirm={onConfirm}
        onCancel={onCancel}
      />
    );

    expect(screen.getByRole('dialog')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(onCancel).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole('button', { name: 'Remove' }));
    expect(onConfirm).toHaveBeenCalledTimes(1);

    rerender(
      <ConfirmDialog
        isOpen
        title="Remove Publication?"
        message="This record will be permanently removed."
        confirmLabel="Remove"
        variant="danger"
        isLoading
        onConfirm={onConfirm}
        onCancel={onCancel}
      />
    );
    expect(screen.getByRole('button', { name: 'Cancel' })).toBeDisabled();
  });

  it('B1 + B4: SupervisorFullProfileEditor confirms record removal and guards unsaved changes on tab switch', async () => {
    const deleteSpy = vi
      .spyOn(anveshanService, 'deleteEditorRecord')
      .mockResolvedValue({ ...baseWorkspace, publications: [] });

    render(
      <SupervisorFullProfileEditor
        csrfToken="csrf-123"
        initialWorkspace={baseWorkspace}
        onSessionExpired={vi.fn()}
        onWorkspaceUpdated={vi.fn()}
      />
    );

    // B1: Publications removal requires confirmation
    fireEvent.click(screen.getByRole('tab', { name: /4\. Publications/i }));
    fireEvent.click(screen.getByRole('button', { name: 'Remove' }));
    expect(screen.getByText('Remove Publication?')).toBeInTheDocument();
    expect(deleteSpy).not.toHaveBeenCalled();

    fireEvent.click(screen.getAllByRole('button', { name: 'Remove' }).pop()!);
    await waitFor(() => {
      expect(deleteSpy).toHaveBeenCalledWith('csrf-123', 'publications', 'pub-1');
    });

    // B4: Unsaved changes guard on section switch
    fireEvent.click(screen.getByRole('tab', { name: /2\. Research Areas & Bio/i }));
    const primaryAreaInput = screen.getByLabelText(/Primary Research Area/i);
    fireEvent.change(primaryAreaInput, { target: { value: 'Quantum Computing' } });
    expect(screen.getByTestId('unsaved-changes-indicator')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: /3\. Identifiers & Links/i }));
    expect(screen.getByText('Unsaved Changes')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Discard & Switch/i }));
    expect(screen.getByRole('tab', { name: /3\. Identifiers & Links/i })).toHaveAttribute(
      'aria-selected',
      'true'
    );
    expect(screen.getByLabelText(/ORCID/i)).toBeInTheDocument();
    expect(screen.queryByTestId('unsaved-changes-indicator')).not.toBeInTheDocument();
  });

  it('B2: AnveshanDirectoryAnalytics uses semantic buttons and AnveshanPublicSubNav marks active page', () => {
    const onSelectCentre = vi.fn();
    const onFilterZero = vi.fn();
    const centres: PhdResearchCentre[] = [
      { id: 'rc-1', name: 'Centre Alpha', city_or_campus: 'Campus 1', code: 'CA', is_active: true },
      { id: 'rc-2', name: 'Centre Beta', city_or_campus: 'Campus 2', code: 'CB', is_active: true },
    ];
    const subjects: PhdRoutingSubject[] = [
      { id: 's-1', name: 'Physics', code: 'PHY', is_active: true },
    ];
    const supervisors: PhdSupervisor[] = [
      {
        id: 'sup-1',
        full_name: 'Dr. A',
        email: 'a@example.com',
        subject_id: 's-1',
        research_centre_id: 'rc-1',
        research_centre_name: 'Centre Alpha',
        subject_name: 'Physics',
        is_active: true,
        is_approved: true,
      } as PhdSupervisor,
    ];

    render(
      <MemoryRouter>
        <AnveshanPublicSubNav active="supervisors" />
        <AnveshanDirectoryAnalytics
          supervisors={supervisors}
          centres={centres}
          subjects={subjects}
          onSelectCentreFromChart={onSelectCentre}
          onFilterZeroSupervisorCentres={onFilterZero}
        />
      </MemoryRouter>
    );

    const activeNavLink = screen.getByRole('link', { name: /Public Supervisor Directory/i });
    expect(activeNavLink).toHaveAttribute('aria-current', 'page');

    const topCentreBtn = screen.getByRole('button', { name: /Filter by top research centre/i });
    const zeroCentreBtn = screen.getByRole('button', { name: /Filter centres without supervisors/i });
    fireEvent.click(topCentreBtn);
    fireEvent.click(zeroCentreBtn);
    expect(onSelectCentre).toHaveBeenCalledWith(centres[0]);
    expect(onFilterZero).toHaveBeenCalledTimes(1);
  });

  it('B3: Modal sets aria-labelledby, closes on Escape, and restores trigger focus', async () => {
    const ModalHarness = () => {
      const [open, setOpen] = useState(false);
      return (
        <div>
          <button type="button" onClick={() => setOpen(true)}>
            Open Test Modal
          </button>
          <Modal isOpen={open} onClose={() => setOpen(false)} title="Accessibility Modal">
            <button type="button">Inner Action</button>
          </Modal>
        </div>
      );
    };

    render(<ModalHarness />);
    const trigger = screen.getByRole('button', { name: 'Open Test Modal' });
    trigger.focus();
    fireEvent.click(trigger);

    const dialog = screen.getByRole('dialog');
    expect(dialog).toHaveAttribute('aria-labelledby');
    fireEvent.keyDown(document, { key: 'Escape' });

    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    });
    expect(document.activeElement).toBe(trigger);
  });

  it('B5: AnveshanPublicSupervisorsPage preserves unfiltered subject and campus facets', async () => {
    const cards: PublicSupervisorCard[] = [
      {
        id: 'sup-1',
        slug: 'sup-1',
        full_name: 'Dr. Physics',
        photo_url: null,
        designation: 'Professor',
        department_or_subject: 'Physics',
        campus_or_college: 'North Campus',
        research_centre_id: 'rc-1',
        research_centre_name: 'Centre A',
        academic_qualifications: 'Ph.D.',
        research_interests: 'Optics',
        public_achievements: null,
        scopus_verified: true,
        verified_scopus_id: '111',
        scopus_profile_url: null,
        total_publications: 5,
        total_citations: 20,
        h_index: 3,
        public_scholars_count: 1,
        attribution: 'Source: Scopus',
      },
      {
        id: 'sup-2',
        slug: 'sup-2',
        full_name: 'Dr. Chemistry',
        photo_url: null,
        designation: 'Associate Professor',
        department_or_subject: 'Chemistry',
        campus_or_college: 'South Campus',
        research_centre_id: 'rc-1',
        research_centre_name: 'Centre A',
        academic_qualifications: 'Ph.D.',
        research_interests: 'Catalysis',
        public_achievements: null,
        scopus_verified: false,
        verified_scopus_id: null,
        scopus_profile_url: null,
        total_publications: 2,
        total_citations: 5,
        h_index: 1,
        public_scholars_count: 0,
        attribution: null,
      },
    ];

    vi.spyOn(anveshanService, 'listPublicCentres').mockResolvedValue([]);
    vi.spyOn(anveshanService, 'listPublicSupervisors').mockImplementation(async (params) => {
      if (params?.subject === 'Physics') return [cards[0]];
      return cards;
    });

    render(
      <MemoryRouter>
        <AnveshanPublicSupervisorsPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Dr. Physics')).toBeInTheDocument();
      expect(screen.getByText('Dr. Chemistry')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText(/Department \/ Subject/i), {
      target: { value: 'Physics' },
    });

    await waitFor(() => {
      expect(screen.queryByText('Dr. Chemistry')).not.toBeInTheDocument();
    });

    // Chemistry & South Campus options remain available in the dropdowns
    expect(screen.getByRole('option', { name: 'Chemistry' })).toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'South Campus' })).toBeInTheDocument();
  });

  it('B6: AnveshanPublicResearchersPage renders subnav and debounces search', async () => {
    vi.useFakeTimers();
    const listSpy = vi.spyOn(anveshanService, 'listPublicResearchers').mockResolvedValue([]);

    render(
      <MemoryRouter>
        <AnveshanPublicResearchersPage />
      </MemoryRouter>
    );

    expect(
      screen.getByRole('link', { name: /Verified Scopus Profiles/i })
    ).toHaveAttribute('aria-current', 'page');

    await act(async () => {
      await Promise.resolve();
    });
    expect(listSpy).toHaveBeenCalledTimes(1);

    const searchBox = screen.getByLabelText(/Search Verified Researchers/i);
    fireEvent.change(searchBox, { target: { value: 'Quantum' } });

    // Not called immediately before 250ms
    expect(listSpy).toHaveBeenCalledTimes(1);

    await act(async () => {
      vi.advanceTimersByTime(260);
      await Promise.resolve();
    });

    expect(listSpy).toHaveBeenLastCalledWith({ search: 'Quantum' });
  });
});
