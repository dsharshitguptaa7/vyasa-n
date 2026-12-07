import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { ScholarReviewsManager } from '../components/ScholarReviewsManager';
import { SupervisorFullProfileEditor } from '../components/SupervisorFullProfileEditor';
import { SupervisorRoute } from '../../../components/auth/SupervisorRoute';
import { anveshanService } from '../services/anveshanService';
import * as AuthContextModule from '../../../context/AuthContext';
import type { EligibleReviewScholar, SupervisorScholarReview } from '../types/anveshan';

const SCHOLARS: EligibleReviewScholar[] = [
  {
    applicant_profile_id: 'ap-1',
    phd_candidate_id: null,
    full_name: 'Ananya Sharma',
    registration_number: 'PHD-2024-001',
    department: 'Computer Science',
    is_current: true,
    has_user_account: true,
  },
];

const SAMPLE_REVIEWS: SupervisorScholarReview[] = [
  {
    id: 'rev-1',
    supervisor_id: 'sup-1',
    review_type: 'WRITTEN',
    title: 'Mentoring Excellence',
    content: 'Weekly structured research guidance and clear thesis feedback.',
    youtube_url: null,
    youtube_video_id: null,
    scholar_applicant_profile_id: 'ap-1',
    scholar_phd_candidate_id: null,
    scholar_display_name: 'Ananya Sharma',
    scholar_verified_association: true,
    consent_status: 'PENDING',
    visibility_status: 'DRAFT',
    created_at: '2026-12-01T10:00:00Z',
    updated_at: '2026-12-01T10:00:00Z',
  },
  {
    id: 'rev-2',
    supervisor_id: 'sup-1',
    review_type: 'VIDEO',
    title: 'PhD Defense Reflection',
    content: 'Video testimonial on doctoral completion.',
    youtube_url: 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
    youtube_video_id: 'dQw4w9WgXcQ',
    scholar_applicant_profile_id: 'ap-1',
    scholar_phd_candidate_id: null,
    scholar_display_name: 'Ananya Sharma',
    scholar_verified_association: true,
    consent_status: 'APPROVED',
    visibility_status: 'DRAFT',
    created_at: '2026-12-02T10:00:00Z',
    updated_at: '2026-12-02T10:00:00Z',
  },
];

describe('Stage C — ScholarReviewsManager & Authorization', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('1. Blocks unauthorized roles via SupervisorRoute', () => {
    vi.spyOn(AuthContextModule, 'useAuth').mockReturnValue({
      isAuthenticated: true,
      isLoading: false,
      isSupervisor: false,
      isSuperAdmin: false,
    } as any);

    render(
      <MemoryRouter>
        <SupervisorRoute>
          <ScholarReviewsManager />
        </SupervisorRoute>
      </MemoryRouter>
    );

    expect(screen.getByText('Access Restricted')).toBeInTheDocument();
    expect(screen.queryByText('+ Add Written Review')).not.toBeInTheDocument();
  });

  it('2. Renders reviews, blocks publishing while consent is pending, and allows publishing when approved', async () => {
    vi.spyOn(anveshanService, 'listSupervisorScholarReviews').mockResolvedValue(SAMPLE_REVIEWS);
    vi.spyOn(anveshanService, 'listEligibleReviewScholars').mockResolvedValue(SCHOLARS);
    const pubSpy = vi
      .spyOn(anveshanService, 'publishSupervisorScholarReview')
      .mockResolvedValue({ ...SAMPLE_REVIEWS[1], visibility_status: 'PUBLISHED' });

    render(<ScholarReviewsManager />);

    expect(await screen.findByText('Mentoring Excellence')).toBeInTheDocument();
    expect(screen.getByText('PhD Defense Reflection')).toBeInTheDocument();

    // Pending consent review has Publish disabled
    const card1 = screen.getByTestId('scholar-review-item-rev-1');
    expect(within(card1).getByText('Consent Pending')).toBeInTheDocument();
    expect(within(card1).getByRole('button', { name: 'Publish' })).toBeDisabled();

    // Approved consent review has Publish enabled and triggers API
    const card2 = screen.getByTestId('scholar-review-item-rev-2');
    expect(within(card2).getByText('Consent Approved')).toBeInTheDocument();
    const pubBtn2 = within(card2).getByRole('button', { name: 'Publish' });
    expect(pubBtn2).not.toBeDisabled();
    fireEvent.click(pubBtn2);

    await waitFor(() => {
      expect(pubSpy).toHaveBeenCalledWith('rev-2');
    });
  });

  it('3. Creates written review and validates/previews YouTube video testimonial URLs', async () => {
    vi.spyOn(anveshanService, 'listSupervisorScholarReviews').mockResolvedValue([]);
    vi.spyOn(anveshanService, 'listEligibleReviewScholars').mockResolvedValue(SCHOLARS);
    const createSpy = vi
      .spyOn(anveshanService, 'createSupervisorScholarReview')
      .mockResolvedValue(SAMPLE_REVIEWS[0]);

    render(<ScholarReviewsManager />);
    await screen.findByText('No scholar reviews added yet');

    // Open Written Review modal and submit
    fireEvent.click(screen.getByRole('button', { name: '+ Add Written Review' }));
    fireEvent.change(screen.getByLabelText(/Review Title/i), {
      target: { value: 'Great Research Guidance' },
    });
    fireEvent.change(screen.getByLabelText(/Written Review Content/i), {
      target: { value: 'Consistent mentoring and constructive research feedback.' },
    });
    fireEvent.change(screen.getByLabelText(/Associated Research Scholar/i), {
      target: { value: 'ap:ap-1' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Save Draft' }));

    await waitFor(() => {
      expect(createSpy).toHaveBeenCalledWith({
        review_type: 'WRITTEN',
        title: 'Great Research Guidance',
        content: 'Consistent mentoring and constructive research feedback.',
        youtube_url: null,
        scholar_applicant_profile_id: 'ap-1',
        scholar_phd_candidate_id: null,
      });
    });

    // Open Video Testimonial modal and verify invalid & valid YouTube URL preview
    fireEvent.click(screen.getByRole('button', { name: '+ Add Video Testimonial' }));
    fireEvent.change(screen.getByLabelText(/Video Title/i), {
      target: { value: 'Scholar Video Testimonial' },
    });
    fireEvent.change(screen.getByLabelText(/YouTube URL/i), {
      target: { value: 'https://vimeo.com/123456' },
    });
    expect(screen.getByText(/Unsupported or invalid YouTube URL/i)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/YouTube URL/i), {
      target: { value: 'https://youtu.be/dQw4w9WgXcQ' },
    });
    expect(screen.getByText(/Valid YouTube Video ID: dQw4w9WgXcQ/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Preview Video' }));
    expect(screen.getByTitle('Scholar Video Testimonial')).toHaveAttribute(
      'src',
      'https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?rel=0'
    );
  });

  it('4. Deletes a review via ConfirmDialog and reflects withdrawn consent as unpublished', async () => {
    const withdrawnReview: SupervisorScholarReview = {
      ...SAMPLE_REVIEWS[0],
      id: 'rev-w',
      consent_status: 'WITHDRAWN',
      visibility_status: 'UNPUBLISHED',
    };
    vi.spyOn(anveshanService, 'listSupervisorScholarReviews').mockResolvedValue([withdrawnReview]);
    vi.spyOn(anveshanService, 'listEligibleReviewScholars').mockResolvedValue(SCHOLARS);
    const delSpy = vi.spyOn(anveshanService, 'deleteSupervisorScholarReview').mockResolvedValue();

    render(<ScholarReviewsManager />);
    const card = await screen.findByTestId('scholar-review-item-rev-w');
    expect(within(card).getByText('Consent Withdrawn')).toBeInTheDocument();
    expect(within(card).getByText('Unpublished')).toBeInTheDocument();
    expect(within(card).getByRole('button', { name: 'Publish' })).toBeDisabled();

    fireEvent.click(within(card).getByRole('button', { name: 'Delete' }));
    expect(screen.getByText('Delete Scholar Review?')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Delete Review' }));

    await waitFor(() => {
      expect(delSpy).toHaveBeenCalledWith('rev-w');
    });
  });

  it('5. Renders ScholarReviewsManager directly inside SupervisorFullProfileEditor using verified edit session CSRF', async () => {
    const listSpy = vi
      .spyOn(anveshanService, 'listEditorScholarReviews')
      .mockResolvedValue(SAMPLE_REVIEWS);
    const scholarsSpy = vi
      .spyOn(anveshanService, 'listEditorEligibleReviewScholars')
      .mockResolvedValue(SCHOLARS);

    const workspace = {
      supervisor_id: 'sup-1',
      full_name: 'Dr. Rajesh Verma',
      employee_or_faculty_code: 'EMP-1001',
      faculty_category: 'SUPERVISOR',
      is_public_visible: true,
      subjects: [],
      research_centres: [],
      publications: [],
      projects: [],
      patents: [],
      copyrights: [],
      consultancies: [],
      scholars: [],
      awards: [],
      fellowships: [],
      memberships: [],
      talks: [],
      educational_qualifications: [],
      teaching_experience: [],
      administrative_roles: [],
      research_areas_list: [],
      research_keywords_list: [],
      has_cv: false,
      cv_is_public_opted_in: false,
      cv_has_approved_version: false,
      cv_is_publicly_accessible: false,
      has_photo: false,
      is_photo_public: false,
      is_identifiers_public: true,
      is_projects_public: false,
      is_ip_public: false,
      is_awards_public: false,
      is_historical_scholars_public: false,
    } as any;

    render(
      <MemoryRouter>
        <SupervisorFullProfileEditor
          csrfToken="csrf-xyz"
          initialWorkspace={workspace}
          onSessionExpired={vi.fn()}
          onWorkspaceUpdated={vi.fn()}
        />
      </MemoryRouter>
    );

    const reviewsTab = screen.getByRole('tab', { name: /11\. Scholar Reviews/i });
    fireEvent.click(reviewsTab);

    expect(screen.queryByText(/Authenticated Supervisor Sign-In Required/i)).not.toBeInTheDocument();
    expect(await screen.findByText('Mentoring Excellence')).toBeInTheDocument();
    expect(listSpy).toHaveBeenCalledWith('csrf-xyz');
    expect(scholarsSpy).toHaveBeenCalledWith('csrf-xyz');
  });
});
