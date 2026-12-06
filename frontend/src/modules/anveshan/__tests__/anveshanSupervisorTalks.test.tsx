import React from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { SupervisorFullProfileEditor } from '../components/SupervisorFullProfileEditor';
import { AnveshanPublicSupervisorProfilePage } from '../pages/AnveshanPublicSupervisorProfilePage';
import { anveshanService } from '../services/anveshanService';
import {
  PublicSupervisorProfile,
  SupervisorFullEditorWorkspace,
  SupervisorTalkItem,
} from '../types/publicRepository';
import {
  buildYouTubeEmbedUrl,
  extractYouTubeVideoId,
  isValidYouTubeUrl,
} from '../utils/youtube';

vi.mock('../services/anveshanService', async () => {
  const actual = await vi.importActual<typeof import('../services/anveshanService')>(
    '../services/anveshanService'
  );
  return {
    ...actual,
    anveshanService: {
      ...actual.anveshanService,
      createEditorRecord: vi.fn(),
      updateEditorRecord: vi.fn(),
      deleteEditorRecord: vi.fn(),
      getPublicSupervisorProfile: vi.fn(),
    },
  };
});

function makeWorkspace(talks: SupervisorTalkItem[] = []): SupervisorFullEditorWorkspace {
  return {
    supervisor_id: 'sup-1',
    full_name: 'Dr. Anju Dixit',
    employee_or_faculty_code: 'EMP-2048',
    designation: 'Professor',
    has_photo: false,
    is_photo_public: false,
    subjects: [],
    research_centres: [],
    research_areas: [],
    research_keywords: [],
    scopus_verification_status: 'UNLINKED',
    publications: [],
    projects: [],
    patents: [],
    copyrights: [],
    consultancies: [],
    scholars: [],
    awards: [],
    fellowships: [],
    memberships: [],
    talks,
    has_cv: false,
    cv_is_public_opted_in: false,
    cv_is_publicly_accessible: false,
    is_public_visible: true,
    is_qualifications_public: true,
    is_interests_public: true,
    is_achievements_public: true,
    is_identifiers_public: true,
    is_projects_public: true,
    is_ip_public: true,
    is_awards_public: true,
    is_historical_scholars_public: true,
  };
}

function makePublicProfile(talks: SupervisorTalkItem[] = []): PublicSupervisorProfile {
  return {
    id: 'sup-1',
    slug: 'anju-dixit',
    faculty_category: 'SUPERVISOR',
    full_name: 'Dr. Anju Dixit',
    designation: 'Professor',
    department_or_subject: 'Computer Science',
    campus_or_college: 'Main Campus',
    scopus_verified: false,
    public_scholars_count: 0,
    publications: [],
    associated_scholars: [],
    projects: [],
    patents: [],
    copyrights: [],
    consultancies: [],
    awards: [],
    fellowships: [],
    memberships: [],
    talks,
    has_public_cv: true,
    yearly_trends: [],
    annual_citations_available: false,
    metric_snapshots: [],
  };
}

describe('SHODHSETU Invited Talks & Lectures', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('validates all supported YouTube URL formats and rejects invalid ones', () => {
    const vid = 'dQw4w9WgXcQ';
    expect(extractYouTubeVideoId(`https://www.youtube.com/watch?v=${vid}&t=10`)).toBe(vid);
    expect(extractYouTubeVideoId(`https://youtu.be/${vid}?si=xyz`)).toBe(vid);
    expect(extractYouTubeVideoId(`https://www.youtube.com/embed/${vid}`)).toBe(vid);
    expect(extractYouTubeVideoId(`https://youtube.com/shorts/${vid}`)).toBe(vid);

    expect(isValidYouTubeUrl('')).toBe(true);
    expect(isValidYouTubeUrl('https://vimeo.com/123456')).toBe(false);
    expect(isValidYouTubeUrl('https://evil.example.com/embed/dQw4w9WgXcQ')).toBe(false);
    expect(buildYouTubeEmbedUrl(vid)).toBe(`https://www.youtube-nocookie.com/embed/${vid}?rel=0`);
  });

  it('supports Section 10 editor CRUD, mandatory confirmation checkbox, invalid YouTube rejection, and delete confirmation', async () => {
    const createdTalk: SupervisorTalkItem = {
      id: 'talk-1',
      entry_type: 'INVITED_TALK',
      title: 'Keynote on Quantum AI',
      event_date: '2025-04-10',
      youtube_url: 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
      youtube_video_id: 'dQw4w9WgXcQ',
      organizer: 'IIT Delhi',
      venue: 'AI Summit',
      description: 'Keynote address.',
    };
    const updatedTalk: SupervisorTalkItem = {
      ...createdTalk,
      entry_type: 'LECTURE',
      title: 'Special Lecture on Quantum AI',
    };

    vi.mocked(anveshanService.createEditorRecord).mockResolvedValueOnce(
      makeWorkspace([createdTalk])
    );
    vi.mocked(anveshanService.updateEditorRecord).mockResolvedValueOnce(
      makeWorkspace([updatedTalk])
    );
    vi.mocked(anveshanService.deleteEditorRecord).mockResolvedValueOnce(makeWorkspace([]));

    render(
      <SupervisorFullProfileEditor
        csrfToken="csrf-123"
        initialWorkspace={makeWorkspace([])}
        onSessionExpired={vi.fn()}
        onWorkspaceUpdated={vi.fn()}
      />
    );

    // Switch to Section 10
    fireEvent.click(screen.getByRole('tab', { name: /10\. Invited Talks & Lectures/i }));
    expect(screen.getByTestId('editor-talks-section')).toBeInTheDocument();

    // Fill required fields + invalid YouTube URL
    fireEvent.change(screen.getByLabelText(/Type \*/i), { target: { value: 'INVITED_TALK' } });
    fireEvent.change(screen.getByLabelText(/Date \*/i), { target: { value: '2025-04-10' } });
    fireEvent.change(screen.getByLabelText(/Title \/ Topic \*/i), {
      target: { value: 'Keynote on Quantum AI' },
    });
    fireEvent.change(screen.getByLabelText(/YouTube Video URL/i), {
      target: { value: 'https://vimeo.com/12345' },
    });

    expect(screen.getByRole('alert')).toHaveTextContent(/Enter a valid YouTube URL/i);
    const addBtn = screen.getByRole('button', { name: /Add Entry/i });
    expect(addBtn).toBeDisabled();

    // Fix YouTube URL, but checkbox is still unchecked -> disabled
    fireEvent.change(screen.getByLabelText(/YouTube Video URL/i), {
      target: { value: 'https://youtu.be/dQw4w9WgXcQ' },
    });
    expect(addBtn).toBeDisabled();
    expect(anveshanService.createEditorRecord).not.toHaveBeenCalled();

    // Check mandatory confirmation checkbox -> enabled & submits
    const confirmCb = screen.getByRole('checkbox', {
      name: /I confirm that the above Invited Talk \/ Lecture details are accurate/i,
    });
    fireEvent.click(confirmCb);
    expect(addBtn).toBeEnabled();
    fireEvent.click(addBtn);

    await waitFor(() => {
      expect(anveshanService.createEditorRecord).toHaveBeenCalledWith('csrf-123', 'talks', {
        entry_type: 'INVITED_TALK',
        title: 'Keynote on Quantum AI',
        event_date: '2025-04-10',
        youtube_url: 'https://youtu.be/dQw4w9WgXcQ',
        organizer: null,
        venue: null,
        description: null,
      });
    });

    expect(await screen.findByText('Keynote on Quantum AI')).toBeInTheDocument();

    // Edit entry
    fireEvent.click(screen.getByRole('button', { name: /Edit Entry/i }));
    fireEvent.change(screen.getByLabelText(/Type \*/i), { target: { value: 'LECTURE' } });
    fireEvent.change(screen.getByLabelText(/Title \/ Topic \*/i), {
      target: { value: 'Special Lecture on Quantum AI' },
    });
    fireEvent.click(confirmCb);
    fireEvent.click(screen.getByRole('button', { name: /Save Section/i }));

    await waitFor(() => {
      expect(anveshanService.updateEditorRecord).toHaveBeenCalledWith(
        'csrf-123',
        'talks',
        'talk-1',
        expect.objectContaining({
          entry_type: 'LECTURE',
          title: 'Special Lecture on Quantum AI',
        })
      );
    });
    expect(await screen.findByText('Special Lecture on Quantum AI')).toBeInTheDocument();

    // Delete entry with confirmation
    fireEvent.click(screen.getByRole('button', { name: /Remove Entry/i }));
    const dialog = screen.getByRole('dialog');
    expect(within(dialog).getByText(/Are you sure you want to remove/i)).toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole('button', { name: /^Remove$/i }));

    await waitFor(() => {
      expect(anveshanService.deleteEditorRecord).toHaveBeenCalledWith(
        'csrf-123',
        'talks',
        'talk-1'
      );
    });
  });

  it('renders Invited Talks & Lectures immediately above CV & Documents on public profile, filters, opens privacy-enhanced video modal, and handles empty & mobile states', async () => {
    const talks: SupervisorTalkItem[] = [
      {
        id: 't-older',
        entry_type: 'INVITED_TALK',
        title: 'Older Invited Talk',
        event_date: '2024-03-01',
        youtube_url: 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
        youtube_video_id: 'dQw4w9WgXcQ',
        organizer: 'IIT Madras',
        venue: 'Chennai',
      },
      {
        id: 't-newer',
        entry_type: 'LECTURE',
        title: 'Newer Academic Lecture',
        event_date: '2025-08-12',
        youtube_url: null,
        youtube_video_id: null,
        organizer: 'BHU',
      },
    ];
    vi.mocked(anveshanService.getPublicSupervisorProfile).mockResolvedValue(
      makePublicProfile(talks)
    );

    render(
      <MemoryRouter initialEntries={['/anveshan/supervisors/anju-dixit']}>
        <Routes>
          <Route
            path="/anveshan/supervisors/:supervisorIdOrSlug"
            element={<AnveshanPublicSupervisorProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    );

    const nav = await screen.findByTestId('main-profile-nav');
    const navButtons = within(nav).getAllByRole('tab');
    const labels = navButtons.map((b) => b.textContent || '');
    const talksIdx = labels.findIndex((l) => l.includes('Invited Talks & Lectures'));
    const cvIdx = labels.findIndex((l) => l.includes('CV & Documents'));
    expect(talksIdx).toBeGreaterThan(-1);
    expect(cvIdx).toBe(talksIdx + 1);

    // Click Invited Talks & Lectures
    fireEvent.click(navButtons[talksIdx]);
    const section = await screen.findByTestId('public-talks-section');
    expect(within(section).getByRole('heading', { name: /Invited Talks \(1\)/i })).toBeInTheDocument();
    expect(within(section).getByRole('heading', { name: /Lectures \(1\)/i })).toBeInTheDocument();
    expect(within(section).getByText('Academic Record (No Video Attached)')).toBeInTheDocument();

    // Filter to Invited Talks only
    fireEvent.click(within(section).getByRole('button', { name: /Invited Talks \(1\)/i }));
    expect(within(section).queryByRole('heading', { name: /Lectures \(1\)/i })).not.toBeInTheDocument();
    expect(within(section).getByText('Older Invited Talk')).toBeInTheDocument();

    // Open video playback modal
    fireEvent.click(within(section).getByRole('button', { name: /Play video: Older Invited Talk/i }));
    const modal = await screen.findByTestId('talk-video-modal');
    const iframe = within(modal).getByTitle('Older Invited Talk') as HTMLIFrameElement;
    expect(iframe.src).toBe('https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?rel=0');
    expect(iframe.getAttribute('loading')).toBe('lazy');
    expect(iframe.getAttribute('referrerpolicy')).toBe('strict-origin-when-cross-origin');
    expect(iframe.getAttribute('sandbox')).toContain('allow-scripts');
    expect(iframe.src).not.toContain('autoplay=1');
  });

  it('renders empty state when supervisor has no talks and adapts on mobile', async () => {
    const origMatchMedia = window.matchMedia;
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
      vi.mocked(anveshanService.getPublicSupervisorProfile).mockResolvedValue(
        makePublicProfile([])
      );

      render(
        <MemoryRouter initialEntries={['/anveshan/supervisors/anju-dixit?section=talks']}>
          <Routes>
            <Route
              path="/anveshan/supervisors/:supervisorIdOrSlug"
              element={<AnveshanPublicSupervisorProfilePage />}
            />
          </Routes>
        </MemoryRouter>
      );

      expect(await screen.findByText('No invited talks or lectures')).toBeInTheDocument();
    } finally {
      window.matchMedia = origMatchMedia;
    }
  });
});
