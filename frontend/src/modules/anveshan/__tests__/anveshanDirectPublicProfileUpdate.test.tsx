import React, { useState } from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthContext, AuthContextValue } from '../../../context/AuthContext';
import { SupervisorProfileKeyPanel } from '../components/SupervisorProfileKeyPanel';
import { AnveshanPublicSupervisorProfilePage } from '../pages/AnveshanPublicSupervisorProfilePage';
import { AnveshanResearcherRepositoryPage } from '../pages/AnveshanResearcherRepositoryPage';
import { PublicProfileUpdateModal } from '../components/PublicProfileUpdateModal';
import { anveshanService } from '../services/anveshanService';

function buildAuth(overrides: Partial<AuthContextValue> = {}): AuthContextValue {
  return {
    user: {
      id: 'mgr-1',
      email: 'mgr@csjmu.ac.in',
      roles: ['authority'],
      first_name: 'Research',
      last_name: 'Manager',
    } as AuthContextValue['user'],
    token: 'tok',
    isAuthenticated: true,
    isLoading: false,
    isAdmin: false,
    isSuperAdmin: false,
    isViceChancellor: false,
    isAuthority: true,
    isApplicant: false,
    isManager: true,
    isAssistantDean: false,
    isAssociateDean: false,
    isDean: false,
    isSupervisor: false,
    authorityRole: 'MANAGER',
    authorityId: 'auth-mgr-1',
    authorityDesignation: 'Research Manager',
    persona: 'manager',
    displayName: 'Research Manager',
    login: vi.fn(),
    completeTwoFactorAuth: vi.fn(),
    logout: vi.fn(),
    refreshUser: vi.fn(),
    ...overrides,
  };
}

describe('ANVESHAN Direct Public Profile Update & Secret Key UI', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('supports Not Configured -> Generate -> Active -> Regenerate -> Revoked -> Generate New Key with confirmations', async () => {
    vi.spyOn(anveshanService, 'getSupervisorProfileKeyStatus').mockResolvedValue({
      supervisor_id: 'sup-1',
      full_name: 'Dr. Aarav Verma',
      employee_or_faculty_code: 'EMP-2048',
      is_configured: false,
      key_version: 0,
      is_locked: false,
    });
    vi.spyOn(anveshanService, 'generateSupervisorProfileKey')
      .mockResolvedValueOnce({
        secret_key: 'Ab3xK9pQ',
        one_time_notice: 'Shown only once.',
        status: {
          supervisor_id: 'sup-1',
          full_name: 'Dr. Aarav Verma',
          employee_or_faculty_code: 'EMP-2048',
          is_configured: true,
          key_version: 1,
          issued_at: new Date().toISOString(),
          is_locked: false,
        },
      })
      .mockResolvedValueOnce({
        secret_key: 'NewKey99',
        one_time_notice: 'Shown only once.',
        status: {
          supervisor_id: 'sup-1',
          full_name: 'Dr. Aarav Verma',
          employee_or_faculty_code: 'EMP-2048',
          is_configured: true,
          key_version: 4,
          issued_at: new Date().toISOString(),
          is_locked: false,
        },
      });
    vi.spyOn(anveshanService, 'regenerateSupervisorProfileKey').mockResolvedValue({
      secret_key: 'Zz9mN2xK',
      one_time_notice: 'Shown only once.',
      status: {
        supervisor_id: 'sup-1',
        full_name: 'Dr. Aarav Verma',
        employee_or_faculty_code: 'EMP-2048',
        is_configured: true,
        key_version: 2,
        issued_at: new Date().toISOString(),
        is_locked: false,
      },
    });
    vi.spyOn(anveshanService, 'revokeSupervisorProfileKey').mockResolvedValue({
      supervisor_id: 'sup-1',
      full_name: 'Dr. Aarav Verma',
      employee_or_faculty_code: 'EMP-2048',
      is_configured: false,
      key_version: 3,
      revoked_at: new Date().toISOString(),
      is_locked: false,
    });

    render(<SupervisorProfileKeyPanel supervisorId="sup-1" canManage={true} />);

    expect(await screen.findByTestId('secret-key-status-badge')).toHaveTextContent('Not Configured');
    fireEvent.click(screen.getByRole('button', { name: /Generate Secret Key/i }));

    expect(await screen.findByTestId('issued-secret-key-value')).toHaveTextContent('Ab3xK9pQ');
    expect(screen.getByTestId('secret-key-status-badge')).toHaveTextContent('Active');

    // Regenerate requires confirmation
    fireEvent.click(screen.getByRole('button', { name: /^Regenerate$/i }));
    expect(screen.getByTestId('secret-key-confirm-box')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Confirm Regenerate/i }));
    expect(await screen.findByTestId('issued-secret-key-value')).toHaveTextContent('Zz9mN2xK');

    // Revoke requires confirmation
    fireEvent.click(screen.getByRole('button', { name: /^Revoke$/i }));
    fireEvent.click(screen.getByRole('button', { name: /Confirm Revoke/i }));

    await waitFor(() => {
      expect(screen.queryByTestId('issued-secret-key-value')).not.toBeInTheDocument();
      expect(screen.getByTestId('secret-key-status-badge')).toHaveTextContent('Revoked');
    });

    // Revoked state shows Generate New Key
    const genNewBtn = screen.getByRole('button', { name: /Generate New Key/i });
    fireEvent.click(genNewBtn);
    expect(await screen.findByTestId('issued-secret-key-value')).toHaveTextContent('NewKey99');
  });

  it('shows Manage Secret Key only on Supervisor rows for Managers, passes correct ID, clears key on close, and excludes super_admin', async () => {
    vi.spyOn(anveshanService, 'listRoutingSubjects').mockResolvedValue([]);
    vi.spyOn(anveshanService, 'listResearchCentres').mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 200,
      total_pages: 0,
    });
    vi.spyOn(anveshanService, 'listSupervisors').mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 200,
      total_pages: 0,
    });
    vi.spyOn(anveshanService, 'getResearcherAnalytics').mockResolvedValue({
      total_researchers: 3,
      total_supervisors: 1,
      total_faculty_researchers: 1,
      total_scholars: 1,
      scopus_verified_count: 0,
      scopus_unverified_count: 3,
      retiring_within_1_year_count: 0,
      retiring_within_2_years_count: 0,
      by_department: [],
      by_research_centre: [],
    });
    vi.spyOn(anveshanService, 'listResearchers').mockResolvedValue({
      items: [
        {
          category: 'SUPERVISOR',
          entity_id: 'sup-row-42',
          full_name: 'Dr. Aarav Verma',
          designation: 'Professor',
          institutional_id: 'EMP-2048',
          department_or_subject: 'Computer Science',
          research_centre_name: 'Main Centre',
          scopus_verification_status: 'UNLINKED',
          is_active: true,
          has_public_profile: true,
          public_visibility_status: 'PUBLIC',
          missing_public_fields: [],
        },
        {
          category: 'FACULTY_RESEARCHER',
          entity_id: 'fac-row-99',
          full_name: 'Dr. Kavita Sen',
          designation: 'Associate Professor',
          institutional_id: 'FAC-201',
          department_or_subject: 'Computer Science',
          research_centre_name: 'Main Centre',
          scopus_verification_status: 'UNLINKED',
          is_active: true,
          has_public_profile: true,
          public_visibility_status: 'PUBLIC',
          missing_public_fields: [],
        },
      ],
      total: 2,
      page: 1,
      page_size: 20,
      total_pages: 1,
      summary: {
        total_all: 2,
        total_supervisors: 1,
        total_faculty_researchers: 1,
        total_scholars: 0,
      },
    });

    const statusSpy = vi
      .spyOn(anveshanService, 'getSupervisorProfileKeyStatus')
      .mockResolvedValue({
        supervisor_id: 'sup-row-42',
        full_name: 'Dr. Aarav Verma',
        employee_or_faculty_code: 'EMP-2048',
        is_configured: false,
        key_version: 0,
        is_locked: false,
      });

    vi.spyOn(anveshanService, 'generateSupervisorProfileKey').mockResolvedValue({
      secret_key: 'DirKey88',
      one_time_notice: 'Shown only once.',
      status: {
        supervisor_id: 'sup-row-42',
        full_name: 'Dr. Aarav Verma',
        employee_or_faculty_code: 'EMP-2048',
        is_configured: true,
        key_version: 1,
        issued_at: new Date().toISOString(),
        is_locked: false,
      },
    });

    // 1. Manager view
    const { unmount } = render(
      <AuthContext.Provider value={buildAuth()}>
        <MemoryRouter>
          <AnveshanResearcherRepositoryPage />
        </MemoryRouter>
      </AuthContext.Provider>
    );

    const manageKeyButtons = await screen.findAllByRole('button', {
      name: /Manage Secret Key/i,
    });
    // Only 1 button (for the SUPERVISOR row, NOT FACULTY_RESEARCHER)
    expect(manageKeyButtons).toHaveLength(1);

    fireEvent.click(manageKeyButtons[0]);
    expect(await screen.findByTestId('supervisor-secret-key-modal')).toBeInTheDocument();
    expect(statusSpy).toHaveBeenCalledWith('sup-row-42');

    // Generate key inside modal
    fireEvent.click(await screen.findByRole('button', { name: /Generate Secret Key/i }));
    expect(await screen.findByTestId('issued-secret-key-value')).toHaveTextContent('DirKey88');

    // Close and reopen -> plaintext key is gone
    fireEvent.click(screen.getByRole('button', { name: /Close Secret Key modal/i }));
    expect(screen.queryByTestId('supervisor-secret-key-modal')).not.toBeInTheDocument();

    statusSpy.mockResolvedValueOnce({
      supervisor_id: 'sup-row-42',
      full_name: 'Dr. Aarav Verma',
      employee_or_faculty_code: 'EMP-2048',
      is_configured: true,
      key_version: 1,
      issued_at: new Date().toISOString(),
      is_locked: false,
    });

    fireEvent.click(screen.getByRole('button', { name: /Manage Secret Key/i }));
    expect(await screen.findByTestId('supervisor-secret-key-modal')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByTestId('secret-key-status-badge')).toHaveTextContent('Active');
      expect(screen.queryByTestId('issued-secret-key-value')).not.toBeInTheDocument();
    });

    unmount();

    // 2. super_admin must NOT see Manage Secret Key
    render(
      <AuthContext.Provider
        value={buildAuth({ isSuperAdmin: true, isManager: true })}
      >
        <MemoryRouter>
          <AnveshanResearcherRepositoryPage />
        </MemoryRouter>
      </AuthContext.Provider>
    );

    await screen.findByText('Dr. Aarav Verma');
    expect(screen.queryByRole('button', { name: /Manage Secret Key/i })).not.toBeInTheDocument();
  });

  it('opens verification modal on Update Profile and unlocks 7-field form only after verification', async () => {
    const getProfileSpy = vi
      .spyOn(anveshanService, 'getPublicSupervisorProfile')
      .mockResolvedValue({
        id: 'sup-1',
        slug: 'dr-aarav-verma',
        faculty_category: 'SUPERVISOR',
        full_name: 'Dr. Aarav Verma',
        designation: 'Professor',
        department_or_subject: 'Computer Science',
        research_centre_name: 'CSJMU Main Research Centre',
        academic_qualifications: 'Ph.D. CS',
        research_interests: 'Graph Theory',
        research_expertise: 'Algorithms',
        public_bio: 'Initial bio.',
        scopus_verified: false,
        public_scholars_count: 0,
        scopus_subject_areas: [],
        publications: [],
        associated_scholars: [],
      });

    vi.spyOn(anveshanService, 'verifyPublicSupervisorProfileKey')
      .mockRejectedValueOnce(new Error('Invalid Employee ID or Secret Key.'))
      .mockResolvedValueOnce({
        verified: true,
        csrf_token: 'csrf-tok-123',
        expires_at: new Date(Date.now() + 15 * 60_000).toISOString(),
        edit_state: {
          supervisor_id: 'sup-1',
          full_name: 'Dr. Aarav Verma',
          designation: 'Professor',
          session_expires_at: new Date(Date.now() + 15 * 60_000).toISOString(),
          academic_qualifications: 'Ph.D. CS',
          research_expertise: 'Algorithms',
          research_interests: 'Graph Theory',
          public_bio: 'Initial bio.',
          research_achievements: 'Best Paper',
          subject_id: 'subj-1',
          research_centre_id: 'rc-1',
          subjects: [{ id: 'subj-1', name: 'Computer Science', code: 'CS' }],
          research_centres: [{ id: 'rc-1', name: 'CSJMU Main Research Centre' }],
        },
      });

    const baseWorkspace = {
      supervisor_id: 'sup-1',
      session_expires_at: new Date(Date.now() + 15 * 60_000).toISOString(),
      full_name: 'Dr. Aarav Verma',
      employee_or_faculty_code: 'EMP-2048',
      designation: 'Professor',
      email: 'aarav@csjmu.ac.in',
      phone: '9999999999',
      subject_id: 'subj-1',
      subject_name: 'Computer Science',
      research_centre_id: 'rc-1',
      research_centre_name: 'CSJMU Main Research Centre',
      has_photo: false,
      is_photo_public: false,
      subjects: [{ id: 'subj-1', name: 'Computer Science', code: 'CS' }],
      research_centres: [{ id: 'rc-1', name: 'CSJMU Main Research Centre' }],
      primary_research_area: 'AI',
      research_areas: ['NLP'],
      academic_qualifications: 'Ph.D. CS',
      research_expertise: 'Algorithms',
      research_interests: 'Graph Theory',
      research_keywords: ['LLMs'],
      public_bio: 'Initial bio.',
      orcid: null,
      scopus_author_id: null,
      verified_scopus_id: null,
      scopus_verification_status: 'UNLINKED',
      wos_researcher_id: null,
      google_scholar_url: null,
      publications: [],
      projects: [],
      patents: [],
      copyrights: [],
      consultancies: [],
      scholars: [],
      awards: [],
      fellowships: [],
      memberships: [],
      research_achievements: 'Best Paper',
      professional_recognitions: null,
      has_cv: false,
      cv_is_public_opted_in: false,
      cv_is_publicly_accessible: false,
      is_public_visible: true,
      is_qualifications_public: true,
      is_interests_public: true,
      is_achievements_public: false,
      is_identifiers_public: true,
      is_projects_public: false,
      is_ip_public: false,
      is_awards_public: false,
      is_historical_scholars_public: false,
    };

    vi.spyOn(anveshanService, 'getFullProfileEditorWorkspace').mockResolvedValue(baseWorkspace);
    const patchSpy = vi
      .spyOn(anveshanService, 'patchEditorSection')
      .mockResolvedValue({ ...baseWorkspace, public_bio: 'Updated bio.' });

    render(
      <AuthContext.Provider
        value={buildAuth({
          persona: 'supervisor',
          isManager: false,
          isAuthority: false,
          isSupervisor: true,
        })}
      >
        <MemoryRouter initialEntries={['/anveshan/supervisors/dr-aarav-verma']}>
          <Routes>
            <Route
              path="/anveshan/supervisors/:supervisorIdOrSlug"
              element={<AnveshanPublicSupervisorProfilePage />}
            />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );

    const updateBtn = await screen.findByTestId('public-update-profile-btn');
    fireEvent.click(updateBtn);

    // Editing form must NOT be exposed before verification
    expect(screen.queryByTestId('supervisor-full-profile-editor')).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Employee ID/i), { target: { value: 'EMP-2048' } });
    fireEvent.change(screen.getByLabelText(/8-Character Secret Key/i), {
      target: { value: 'BadKey12' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Verify & Continue/i }));

    expect(await screen.findByText(/Invalid Employee ID or Secret Key/i)).toBeInTheDocument();
    expect(screen.queryByTestId('supervisor-full-profile-editor')).not.toBeInTheDocument();

    // Retry with valid key
    fireEvent.change(screen.getByLabelText(/8-Character Secret Key/i), {
      target: { value: 'Ab3xK9pQ' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Verify & Continue/i }));

    expect(await screen.findByTestId('supervisor-full-profile-editor')).toBeInTheDocument();

    // Switch to Section 2: Research Areas & Bio
    fireEvent.click(screen.getByRole('tab', { name: /2\. Research Areas & Bio/i }));
    const bioInput = await screen.findByLabelText(/Academic Biography/i);
    fireEvent.change(bioInput, { target: { value: 'Updated bio.' } });
    expect(screen.getByTestId('unsaved-changes-indicator')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Save Section/i }));

    await waitFor(() => {
      expect(patchSpy).toHaveBeenCalledTimes(1);
      expect(getProfileSpy).toHaveBeenCalledTimes(2);
      expect(screen.getByText(/Research areas and academic biography saved/i)).toBeInTheDocument();
    });

    // Pressing Escape on @vyasa/ui Modal must invoke logoutPublicProfileEditorSession
    const logoutSpy = vi
      .spyOn(anveshanService, 'logoutPublicProfileEditorSession')
      .mockResolvedValue(undefined);
    fireEvent.keyDown(window, { key: 'Escape' });
    await waitFor(() => {
      expect(logoutSpy).toHaveBeenCalledWith('csrf-tok-123');
    });
  });

  it('sends flat X-Anveshan-Edit-Csrf header and credentials: include through actual apiClient fetch calls', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      headers: { get: () => 'application/json' },
      json: async () => ({ success: true, message: 'ok', data: { supervisor_id: 'sup-1' } }),
    });
    const origFetch = globalThis.fetch;
    globalThis.fetch = fetchMock as unknown as typeof fetch;

    try {
      await anveshanService.getFullProfileEditorWorkspace('csrf-secret-xyz');
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining('/modules/anveshan/public/profile-editor/workspace'),
        expect.objectContaining({
          method: 'GET',
          credentials: 'include',
          headers: expect.objectContaining({
            'X-Anveshan-Edit-Csrf': 'csrf-secret-xyz',
          }),
        })
      );
      const getCallHeaders = fetchMock.mock.calls[0][1].headers as Record<string, unknown>;
      expect(getCallHeaders).not.toHaveProperty('headers');

      await anveshanService.deleteEditorRecord('csrf-secret-xyz', 'awards', 'award-1');
      expect(fetchMock).toHaveBeenLastCalledWith(
        expect.stringContaining('/modules/anveshan/public/profile-editor/awards/award-1'),
        expect.objectContaining({
          method: 'DELETE',
          credentials: 'include',
          body: undefined,
          headers: expect.objectContaining({
            'X-Anveshan-Edit-Csrf': 'csrf-secret-xyz',
          }),
        })
      );
    } finally {
      globalThis.fetch = origFetch;
    }
  });

  it('preserves input focus across every character typed in Employee ID and Secret Key, Show/Hide toggle, error display, and reopen', async () => {
    const verifySpy = vi
      .spyOn(anveshanService, 'verifyPublicSupervisorProfileKey')
      .mockRejectedValueOnce({ statusCode: 401, message: 'Invalid Secret Key.' })
      .mockResolvedValueOnce({
        verified: true,
        supervisor_id: 'sup-focus-1',
        csrf_token: 'csrf-focus-1',
        expires_in_seconds: 900,
      });

    vi.spyOn(anveshanService, 'getFullProfileEditorWorkspace').mockResolvedValue({
      supervisor_id: 'sup-focus-1',
      full_name: 'Dr. Focus Test',
      faculty_category: 'SUPERVISOR',
      session_expires_at: new Date(Date.now() + 900_000).toISOString(),
      publications: [],
      projects: [],
      patents: [],
      copyrights: [],
      consultancies: [],
      awards: [],
      fellowships: [],
      memberships: [],
      historical_scholars: [],
      scholars: [],
      subjects: [],
      research_centres: [],
      research_areas: [],
      research_keywords: [],
    });

    const logoutSpy = vi
      .spyOn(anveshanService, 'logoutPublicProfileEditorSession')
      .mockResolvedValue(undefined);

    const Harness: React.FC = () => {
      const [open, setOpen] = useState(false);
      return (
        <>
          <button type="button" onClick={() => setOpen(true)}>
            Open Verify Modal
          </button>
          <PublicProfileUpdateModal
            idOrSlug="dr-focus-test"
            supervisorName="Dr. Focus Test"
            isOpen={open}
            onClose={() => setOpen(false)}
            onProfileUpdated={vi.fn()}
          />
        </>
      );
    };

    render(<Harness />);

    const triggerBtn = screen.getByRole('button', { name: /Open Verify Modal/i });
    triggerBtn.focus();
    fireEvent.click(triggerBtn);

    const empInput = (await screen.findByLabelText(/Employee ID/i)) as HTMLInputElement;
    const keyInput = screen.getByLabelText(/8-Character Secret Key/i) as HTMLInputElement;

    // Type full Employee ID character by character without refocusing
    empInput.focus();
    expect(document.activeElement).toBe(empInput);
    let typedEmp = '';
    for (const ch of 'EMP-1042') {
      typedEmp += ch;
      fireEvent.change(empInput, { target: { value: typedEmp } });
      await new Promise((r) => setTimeout(r, 5));
      expect(document.activeElement).toBe(empInput);
      expect(empInput.value).toBe(typedEmp);
    }

    // Type full 8-character Secret Key continuously without refocusing
    keyInput.focus();
    expect(document.activeElement).toBe(keyInput);
    let typedKey = '';
    for (const ch of 'AbCd1234') {
      typedKey += ch;
      fireEvent.change(keyInput, { target: { value: typedKey } });
      await new Promise((r) => setTimeout(r, 5));
      expect(document.activeElement).toBe(keyInput);
      expect(keyInput.value).toBe(typedKey);
    }

    // Toggle Show / Hide Secret Key preserves input element & value
    expect(keyInput.type).toBe('password');
    fireEvent.click(screen.getByRole('button', { name: 'Show' }));
    expect(keyInput.type).toBe('text');
    expect(keyInput.value).toBe('AbCd1234');
    fireEvent.click(screen.getByRole('button', { name: 'Hide' }));
    expect(keyInput.type).toBe('password');
    expect(keyInput.value).toBe('AbCd1234');

    // Submit with error -> shows alert and keeps Employee ID / Secret Key values intact
    fireEvent.click(screen.getByRole('button', { name: /Verify & Continue/i }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid Secret Key.');
    expect(empInput.value).toBe('EMP-1042');
    expect(keyInput.value).toBe('AbCd1234');

    // Refocus Employee ID after error and verify typing still keeps focus
    empInput.focus();
    fireEvent.change(empInput, { target: { value: 'EMP-1042X' } });
    await new Promise((r) => setTimeout(r, 5));
    expect(document.activeElement).toBe(empInput);

    // Submit valid credentials -> unlocks editor
    fireEvent.click(screen.getByRole('button', { name: /Verify & Continue/i }));
    expect(await screen.findByText(/Academic & Research Profile Editor — Dr\. Focus Test/i)).toBeInTheDocument();
    expect(verifySpy).toHaveBeenCalledTimes(2);

    // Close and reopen modal -> session logged out and inputs cleanly reset
    fireEvent.click(screen.getByRole('button', { name: /Close profile update modal/i }));
    await waitFor(() => {
      expect(logoutSpy).toHaveBeenCalledWith('csrf-focus-1');
    });

    fireEvent.click(screen.getByRole('button', { name: /Open Verify Modal/i }));
    const reopenedEmp = (await screen.findByLabelText(/Employee ID/i)) as HTMLInputElement;
    expect(reopenedEmp.value).toBe('');
  });

  it('enforces Always-Public Replace-Only CV UI with no private/public toggle in SupervisorFullProfileEditor', async () => {
    const { SupervisorFullProfileEditor } = await import(
      '../components/SupervisorFullProfileEditor'
    );
    const baseWs = {
      supervisor_id: 'sup-cv-1',
      full_name: 'Dr. Neha Kapoor',
      faculty_category: 'SUPERVISOR' as const,
      session_expires_at: new Date(Date.now() + 900_000).toISOString(),
      publications: [],
      projects: [],
      patents: [],
      copyrights: [],
      consultancies: [],
      awards: [],
      fellowships: [],
      memberships: [],
      historical_scholars: [],
      scholars: [],
      subjects: [],
      research_centres: [],
      research_areas: [],
      research_keywords: [],
      scopus_verification_status: 'UNLINKED',
      has_cv: true,
      cv_filename: 'neha_cv.pdf',
      cv_version_number: 1,
      cv_review_status: 'APPROVED',
      cv_is_public_opted_in: true,
      cv_has_approved_version: true,
      cv_is_publicly_accessible: true,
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

    render(
      <SupervisorFullProfileEditor
        csrfToken="csrf-cv-1"
        initialWorkspace={baseWs}
        onSessionExpired={vi.fn()}
        onProfileSaved={vi.fn()}
      />
    );

    fireEvent.click(screen.getByRole('tab', { name: /Achievements & CV/i }));
    const cvSection = await screen.findByTestId('editor-cv-section');
    expect(cvSection).toBeInTheDocument();
    expect(cvSection).toHaveTextContent(/Always Public/i);
    expect(cvSection).toHaveTextContent(/neha_cv\.pdf/i);
    expect(screen.getByRole('button', { name: /Replace CV/i })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Request Public Display/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Withdraw Public Opt-In/i })).not.toBeInTheDocument();
  });

  it('restores active editor session across page reload without re-entering Secret Key and clears on logout', async () => {
    window.sessionStorage.clear();

    const verifySpy = vi
      .spyOn(anveshanService, 'verifyPublicSupervisorProfileKey')
      .mockResolvedValue({
        verified: true,
        csrf_token: 'csrf-reload-persist-1',
        expires_at: null,
        edit_state: {
          supervisor_id: 'sup-reload-1',
          full_name: 'Dr. Reload Test',
          designation: 'Professor',
          session_expires_at: null,
          academic_qualifications: 'Ph.D.',
          research_expertise: 'Systems',
          research_interests: 'Distributed Systems',
          public_bio: 'Bio',
          research_achievements: 'Award',
          subject_id: null,
          subject_name: null,
          research_centre_id: null,
          research_centre_name: null,
          subjects: [],
          research_centres: [],
        },
      });

    const wsSpy = vi.spyOn(anveshanService, 'getFullProfileEditorWorkspace').mockResolvedValue({
      supervisor_id: 'sup-reload-1',
      full_name: 'Dr. Reload Test',
      faculty_category: 'SUPERVISOR',
      session_expires_at: null,
      publications: [],
      projects: [],
      patents: [],
      copyrights: [],
      consultancies: [],
      awards: [],
      fellowships: [],
      memberships: [],
      historical_scholars: [],
      scholars: [],
      subjects: [],
      research_centres: [],
      research_areas: [],
      research_keywords: [],
      has_photo: false,
      is_photo_public: false,
      has_cv: false,
      cv_is_public_opted_in: false,
      cv_has_approved_version: false,
      cv_is_publicly_accessible: false,
      is_public_visible: true,
      is_qualifications_public: false,
      is_interests_public: false,
      is_achievements_public: false,
      is_identifiers_public: true,
      is_projects_public: false,
      is_ip_public: false,
      is_awards_public: false,
      is_historical_scholars_public: false,
    });

    const logoutSpy = vi
      .spyOn(anveshanService, 'logoutPublicProfileEditorSession')
      .mockResolvedValue(undefined);

    const firstRender = render(
      <PublicProfileUpdateModal
        idOrSlug="dr-reload-test"
        supervisorName="Dr. Reload Test"
        isOpen={true}
        onClose={vi.fn()}
        onProfileUpdated={vi.fn()}
      />
    );

    fireEvent.change(await screen.findByLabelText(/Employee ID/i), {
      target: { value: 'EMP-9001' },
    });
    fireEvent.change(screen.getByLabelText(/8-Character Secret Key/i), {
      target: { value: 'Key12345' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Verify & Continue/i }));

    expect(
      await screen.findByText(/Editing session active until you log out or your Secret Key is revoked or regenerated/i)
    ).toBeInTheDocument();
    expect(verifySpy).toHaveBeenCalledTimes(1);

    // Simulate page reload by unmounting and remounting PublicProfileUpdateModal
    firstRender.unmount();

    const secondRender = render(
      <PublicProfileUpdateModal
        idOrSlug="dr-reload-test"
        supervisorName="Dr. Reload Test"
        isOpen={true}
        onClose={vi.fn()}
        onProfileUpdated={vi.fn()}
      />
    );

    // Editor workspace is restored automatically without asking for Secret Key again
    expect(await screen.findByTestId('supervisor-full-profile-editor')).toBeInTheDocument();
    expect(screen.queryByLabelText(/8-Character Secret Key/i)).not.toBeInTheDocument();
    expect(verifySpy).toHaveBeenCalledTimes(1);
    expect(wsSpy).toHaveBeenCalledWith('csrf-reload-persist-1');

    // Explicit logout clears sessionStorage and terminates session
    fireEvent.click(screen.getByRole('button', { name: /Close profile update modal/i }));
    await waitFor(() => {
      expect(logoutSpy).toHaveBeenCalledWith('csrf-reload-persist-1');
    });
    secondRender.unmount();

    // Reopening after explicit logout requires Secret Key again
    render(
      <PublicProfileUpdateModal
        idOrSlug="dr-reload-test"
        supervisorName="Dr. Reload Test"
        isOpen={true}
        onClose={vi.fn()}
        onProfileUpdated={vi.fn()}
      />
    );
    expect(await screen.findByLabelText(/8-Character Secret Key/i)).toBeInTheDocument();
  });
});
