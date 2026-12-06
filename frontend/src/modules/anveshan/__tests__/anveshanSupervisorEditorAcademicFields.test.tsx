import React from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { SupervisorFullProfileEditor } from '../components/SupervisorFullProfileEditor';
import { AnveshanPublicSupervisorProfilePage } from '../pages/AnveshanPublicSupervisorProfilePage';
import { anveshanService } from '../services/anveshanService';
import type { PublicSupervisorProfile, SupervisorFullEditorWorkspace } from '../types/publicRepository';

const baseWorkspace: SupervisorFullEditorWorkspace = {
  supervisor_id: 'sup-1',
  full_name: 'Dr. Anju Dixit',
  employee_or_faculty_code: 'FAC-101',
  designation: 'Professor',
  email: 'anju@csjmu.ac.in',
  has_photo: false,
  is_photo_public: false,
  subjects: [{ id: 'subj-1', name: 'Computer Science' }],
  research_centres: [{ id: 'rc-1', name: 'UIET Centre' }],
  research_areas: [],
  research_keywords: [],
  educational_qualifications: [],
  teaching_experience: [],
  administrative_roles: [],
  publications: [],
  projects: [],
  patents: [],
  copyrights: [],
  consultancies: [],
  scholars: [],
  awards: [],
  fellowships: [],
  memberships: [],
  has_cv: false,
  cv_is_public_opted_in: false,
  cv_is_publicly_accessible: false,
  scopus_verification_status: 'VERIFIED',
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

describe('SupervisorFullProfileEditor — Academic Fields & PhD Completion Status', () => {
  it('supports Section 1.B/1.C/1.D subsections, Currently Working disabling End Year, VIDWAN ID, and Ongoing/Complete PhD fields on mobile & desktop', async () => {
    window.innerWidth = 375;
    window.dispatchEvent(new Event('resize'));

    const patchSpy = vi
      .spyOn(anveshanService, 'patchEditorSection')
      .mockResolvedValue(baseWorkspace);

    render(
      <SupervisorFullProfileEditor
        csrfToken="csrf-1"
        initialWorkspace={baseWorkspace}
        onSessionExpired={() => {}}
        onWorkspaceUpdated={() => {}}
      />
    );

    // 1.B Educational Qualifications
    expect(screen.getByTestId('editor-subsection-qualifications')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Qualification / Degree'), {
      target: { value: 'Ph.D.' },
    });
    fireEvent.change(screen.getByLabelText('University / Institution'), {
      target: { value: 'CSJMU' },
    });
    fireEvent.change(screen.getByLabelText('Passing Year'), {
      target: { value: '2016' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Add Qualification' }));
    expect(screen.getAllByText(/Ph\.D\./).length).toBeGreaterThanOrEqual(2);

    // 1.C Teaching Experience: Currently Working disables End Year
    const teachEndYear = screen.getByLabelText('Teaching End Year') as HTMLInputElement;
    expect(teachEndYear.disabled).toBe(false);
    fireEvent.click(screen.getByLabelText('Currently Working'));
    expect(teachEndYear.disabled).toBe(true);

    // 1.D Administrative Roles
    fireEvent.change(screen.getByLabelText('Administrative Role / Position'), {
      target: { value: 'Dean Research' },
    });
    fireEvent.change(screen.getByLabelText('Administrative Institution / Organization'), {
      target: { value: 'CSJMU' },
    });
    fireEvent.change(screen.getByLabelText('Administrative Start Year'), {
      target: { value: '2023' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Add Administrative Role' }));
    expect(screen.getByText(/Dean Research/)).toBeInTheDocument();

    // Save Section 1
    fireEvent.click(screen.getByRole('button', { name: 'Save Section' }));
    expect(await screen.findByText('Basic profile and academic background saved.')).toBeInTheDocument();
    expect(patchSpy).toHaveBeenCalledWith(
      'csrf-1',
      'basic',
      expect.objectContaining({
        educational_qualifications: expect.arrayContaining([
          expect.objectContaining({ degree: 'Ph.D.', institution: 'CSJMU', passing_year: 2016 }),
        ]),
        administrative_roles: expect.arrayContaining([
          expect.objectContaining({ role: 'Dean Research', institution: 'CSJMU', start_year: 2023 }),
        ]),
      })
    );

    // Section 3: VIDWAN ID
    fireEvent.click(screen.getByRole('tab', { name: /3\. Identifiers/i }));
    const vidInput = await screen.findByLabelText('VIDWAN ID');
    fireEvent.change(vidInput, { target: { value: '543210' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save Section' }));
    expect(await screen.findByText('Researcher identifiers saved.')).toBeInTheDocument();
    expect(patchSpy).toHaveBeenCalledWith(
      'csrf-1',
      'identifiers',
      expect.objectContaining({ vidwan_id: '543210' })
    );

    // Section 7: PhD Scholars Ongoing vs Complete + Completion Year
    fireEvent.click(screen.getByRole('tab', { name: /7\. Ph\.D\. Scholars/i }));
    const statusSel = await screen.findByLabelText('Historical Scholar Status');
    expect(screen.queryByLabelText('Historical Completion Year')).not.toBeInTheDocument();
    fireEvent.change(statusSel, { target: { value: 'COMPLETE' } });
    expect(screen.getByLabelText('Historical Completion Year')).toBeInTheDocument();
  });

  it('displays Qualifications, Teaching Experience, Admin Roles, VIDWAN ID, Ongoing/Completed PhDs, and Generated CV on Public Supervisor Profile', async () => {
    window.innerWidth = 1280;
    window.dispatchEvent(new Event('resize'));
    const mockProfile: PublicSupervisorProfile = {
      id: 'sup-1',
      slug: 'dr-anju-dixit',
      full_name: 'Dr. Anju Dixit',
      designation: 'Professor',
      department_or_subject: 'Computer Science',
      scopus_verified: true,
      verified_scopus_id: '57200011223',
      public_scholars_count: 1,
      vidwan_id: '543210',
      vidwan_url: 'https://vidwan.inflibnet.ac.in/profile/543210',
      educational_qualifications: [
        { degree: 'Ph.D.', specialization: 'AI', institution: 'CSJMU', passing_year: 2015 },
      ],
      teaching_experience: [
        {
          institution: 'CSJMU',
          designation: 'Professor',
          start_year: 2018,
          is_current: true,
        },
      ],
      administrative_roles: [
        {
          role: 'Head of Department',
          institution: 'CSJMU',
          start_year: 2022,
          is_current: true,
        },
      ],
      scopus_subject_areas: [],
      publications: [],
      associated_scholars: [
        {
          id: 'sch-1',
          slug: 'sch-1',
          full_name: 'Riya Ongoing',
          research_area: 'GNNs',
          research_status: 'REGISTERED',
          registration_year: 2023,
          completion_status: 'ONGOING',
          is_current: true,
          supervision_role: 'SUPERVISOR',
        },
      ],
      historical_scholars: [
        {
          id: 'hist-1',
          scholar_name: 'Amit Completed',
          department: 'CSE',
          research_topic: 'Quantum ML',
          supervision_role: 'CO_SUPERVISOR',
          current_status: 'DEGREE_AWARDED',
          completion_status: 'COMPLETE',
          completion_year: 2023,
        },
        {
          id: 'hist-2',
          scholar_name: 'Legacy Completed No Year',
          department: 'CSE',
          research_topic: 'Data Mining',
          supervision_role: 'SUPERVISOR',
          current_status: 'DEGREE_AWARDED',
          completion_status: 'COMPLETE',
          completion_year: null,
        },
      ],
      has_public_cv: false,
    };

    vi.spyOn(anveshanService, 'getPublicSupervisorProfile').mockResolvedValue(mockProfile);

    render(
      <MemoryRouter initialEntries={['/anveshan/supervisors/dr-anju-dixit']}>
        <Routes>
          <Route
            path="/anveshan/supervisors/:supervisorIdOrSlug"
            element={<AnveshanPublicSupervisorProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    );

    // Overview must NOT display Educational Qualifications, Teaching Experience, or Administrative Roles
    expect(await screen.findByText(/VIDWAN ID: 543210/)).toBeInTheDocument();
    expect(screen.queryByTestId('public-edu-qualifications')).not.toBeInTheDocument();
    expect(screen.queryByTestId('public-teaching-experience')).not.toBeInTheDocument();
    expect(screen.queryByTestId('public-admin-roles')).not.toBeInTheDocument();

    // Switch to Academic Background tab -> displays all three in order A, B, C
    fireEvent.click(screen.getAllByRole('tab', { name: /Academic Background/i })[0]);
    const eduCard = await screen.findByTestId('public-edu-qualifications');
    const teachCard = screen.getByTestId('public-teaching-experience');
    const roleCard = screen.getByTestId('public-admin-roles');
    expect(eduCard).toBeInTheDocument();
    expect(teachCard).toBeInTheDocument();
    expect(roleCard).toBeInTheDocument();
    expect(eduCard.compareDocumentPosition(teachCard) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(teachCard.compareDocumentPosition(roleCard) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(eduCard).toHaveTextContent('Ph.D.');
    expect(eduCard).toHaveTextContent('2015');
    expect(teachCard).toHaveTextContent('2018 – Present');
    expect(roleCard).toHaveTextContent('Head of Department');
    expect(roleCard).toHaveTextContent('2022 – Present');

    // Switch to Ph.D. Supervision tab
    fireEvent.click(screen.getAllByRole('tab', { name: /Ph\.D\. Supervision/i })[0]);
    expect(await screen.findByText(/Ongoing Ph\.D\. Supervision/)).toBeInTheDocument();
    expect(screen.getByText(/Completed Ph\.D\. Supervision/)).toBeInTheDocument();
    expect(screen.getByText('Riya Ongoing')).toBeInTheDocument();
    expect(screen.getByText('Amit Completed')).toBeInTheDocument();
    expect(screen.getByText(/Completed \(2023\)/)).toBeInTheDocument();
    expect(screen.getByText('Legacy Completed No Year')).toBeInTheDocument();
    expect(screen.getByText('Completed')).toBeInTheDocument();

    // Switch to CV tab
    fireEvent.click(screen.getAllByRole('tab', { name: /CV & Documents/i })[0]);
    expect(
      await screen.findByRole('link', { name: /Download Generated Academic CV \(PDF\)/i })
    ).toBeInTheDocument();
  });
});
