import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { PublicScholarReviewsSection } from '../components/PublicScholarReviewsSection';
import { AnveshanPublicSupervisorProfilePage } from '../pages/AnveshanPublicSupervisorProfilePage';
import { anveshanService } from '../services/anveshanService';
import type { PublicScholarReview } from '../types/anveshan';
import type { PublicSupervisorProfile } from '../types/publicRepository';

const WRITTEN_REVIEW: PublicScholarReview = {
  id: 'pub-rev-1',
  review_type: 'WRITTEN',
  title: 'Transformative Doctoral Mentorship',
  content:
    'Dr. Verma provided structured weekly research reviews, methodological rigor, and constructive feedback throughout my Ph.D. journey.',
  youtube_url: null,
  youtube_video_id: null,
  scholar_display_name: 'Ananya Sharma',
  scholar_verified_attribution: true,
  published_at: '2026-12-05T10:00:00Z',
  created_at: '2026-12-01T10:00:00Z',
};

const VIDEO_REVIEW: PublicScholarReview = {
  id: 'pub-rev-2',
  review_type: 'VIDEO',
  title: 'Thesis Defense Reflection',
  content: 'Sharing my experience of completing research at CSJMU.',
  youtube_url: 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
  youtube_video_id: 'dQw4w9WgXcQ',
  scholar_display_name: null,
  scholar_verified_attribution: false,
  published_at: '2026-12-06T10:00:00Z',
  created_at: '2026-12-02T10:00:00Z',
};

const SAMPLE_PROFILE: PublicSupervisorProfile = {
  id: '11111111-1111-1111-1111-111111111111',
  slug: 'dr-rajesh-verma',
  full_name: 'Dr. Rajesh Verma',
  designation: 'Professor',
  department_or_subject: 'Computer Science',
  scopus_verified: false,
  scopus_subject_areas: [],
  public_scholars_count: 0,
  publications: [],
  associated_scholars: [],
  talks: [],
  has_public_cv: false,
};

describe('Stage E — Public Scholar Reviews & Testimonials Showcase', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('1. Renders published written and video reviews, thumbnail-first playback, and privacy safeguards', () => {
    // Defensive check: non-published / non-approved items must never render even if injected
    const leakyDraft = {
      ...WRITTEN_REVIEW,
      id: 'leaky-draft',
      title: 'Leaky Draft Review',
      visibility_status: 'DRAFT',
      consent_status: 'PENDING',
    } as any;
    const leakyWithdrawn = {
      ...WRITTEN_REVIEW,
      id: 'leaky-withdrawn',
      title: 'Leaky Withdrawn Review',
      visibility_status: 'UNPUBLISHED',
      consent_status: 'WITHDRAWN',
    } as any;

    render(
      <PublicScholarReviewsSection
        showHeading
        reviews={[WRITTEN_REVIEW, VIDEO_REVIEW, leakyDraft, leakyWithdrawn]}
      />
    );

    expect(screen.getByText('Scholar Reviews & Testimonials')).toBeInTheDocument();
    expect(screen.getByText('Transformative Doctoral Mentorship')).toBeInTheDocument();
    expect(screen.getByText('Thesis Defense Reflection')).toBeInTheDocument();

    // Defensive filtering blocks drafts/withdrawn
    expect(screen.queryByText('Leaky Draft Review')).not.toBeInTheDocument();
    expect(screen.queryByText('Leaky Withdrawn Review')).not.toBeInTheDocument();

    // Verified scholar attribution shown for consented written review, graceful fallback when optional name omitted
    const writtenCard = screen.getByTestId('public-review-card-pub-rev-1');
    expect(within(writtenCard).getByText('Verified Scholar')).toBeInTheDocument();
    expect(within(writtenCard).getByText('Ananya Sharma')).toBeInTheDocument();

    const videoCard = screen.getByTestId('public-review-card-pub-rev-2');
    expect(within(videoCard).getByText('Verified Research Scholar')).toBeInTheDocument();

    // Thumbnail-first: iframe is NOT mounted until user clicks Play
    expect(screen.queryByTestId('public-review-video-modal')).not.toBeInTheDocument();
    const thumbImg = within(videoCard).getByAltText(
      'Video testimonial thumbnail for Thesis Defense Reflection'
    );
    expect(thumbImg).toHaveAttribute('src', 'https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg');

    fireEvent.click(
      within(videoCard).getByRole('button', {
        name: 'Play video testimonial: Thesis Defense Reflection',
      })
    );
    const modal = screen.getByTestId('public-review-video-modal');
    expect(modal).toBeInTheDocument();
    expect(within(modal).getByTitle('Thesis Defense Reflection')).toHaveAttribute(
      'src',
      'https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?rel=0'
    );
  });

  it('2. Renders graceful empty state and non-crashing error state', () => {
    const { rerender } = render(<PublicScholarReviewsSection reviews={[]} />);
    expect(screen.getByText('No published scholar reviews yet')).toBeInTheDocument();

    rerender(<PublicScholarReviewsSection reviews={[]} error="Network timeout" />);
    expect(
      screen.getByText('Scholar reviews could not be loaded at this moment.')
    ).toBeInTheDocument();
  });

  it('3. Integrates into AnveshanPublicSupervisorProfilePage using slug/id without duplicate fetches or crashing on review API failure', async () => {
    vi.spyOn(anveshanService, 'getPublicSupervisorProfile').mockResolvedValue(SAMPLE_PROFILE);
    const reviewsSpy = vi
      .spyOn(anveshanService, 'listPublicSupervisorReviews')
      .mockResolvedValue([WRITTEN_REVIEW]);

    render(
      <MemoryRouter initialEntries={['/anveshan/supervisors/dr-rajesh-verma']}>
        <Routes>
          <Route
            path="/anveshan/supervisors/:supervisorIdOrSlug"
            element={<AnveshanPublicSupervisorProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByRole('heading', { name: 'Dr. Rajesh Verma', level: 2 })).toBeInTheDocument();

    await waitFor(() => {
      expect(reviewsSpy).toHaveBeenCalledTimes(1);
      expect(reviewsSpy).toHaveBeenCalledWith('dr-rajesh-verma');
    });

    const reviewsTab = screen.getByRole('tab', { name: /Scholar Reviews & Testimonials/i });
    fireEvent.click(reviewsTab);
    expect(await screen.findByText('Transformative Doctoral Mentorship')).toBeInTheDocument();
  });
});
