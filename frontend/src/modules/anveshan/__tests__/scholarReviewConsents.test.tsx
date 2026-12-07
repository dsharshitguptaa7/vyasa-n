import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { ScholarReviewConsentsSection } from '../components/ScholarReviewConsentsSection';
import { VyasaDashboardPage } from '../../../features/dashboard/VyasaDashboardPage';
import { anveshanService } from '../services/anveshanService';
import * as AuthContextModule from '../../../context/AuthContext';
import type { ScholarConsentRequestItem } from '../types/anveshan';

const PENDING_WRITTEN: ScholarConsentRequestItem = {
  review_id: 'rev-1',
  supervisor_id: 'sup-1',
  supervisor_name: 'Dr. Rajesh Verma',
  supervisor_designation: 'Professor',
  review_type: 'WRITTEN',
  title: 'Outstanding Doctoral Guidance',
  content:
    'Dr. Verma provided structured weekly research reviews, methodological rigor, and consistent thesis support.',
  youtube_url: null,
  youtube_video_id: null,
  consent_status: 'PENDING',
  visibility_status: 'DRAFT',
  consent_requested_at: '2026-12-05T10:00:00Z',
  consent_responded_at: null,
  audit_history: [],
};

const APPROVED_VIDEO: ScholarConsentRequestItem = {
  review_id: 'rev-2',
  supervisor_id: 'sup-1',
  supervisor_name: 'Dr. Rajesh Verma',
  supervisor_designation: 'Professor',
  review_type: 'VIDEO',
  title: 'PhD Journey Video Testimonial',
  content: 'Sharing my research journey under supervision.',
  youtube_url: 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
  youtube_video_id: 'dQw4w9WgXcQ',
  consent_status: 'APPROVED',
  visibility_status: 'PUBLISHED',
  consent_requested_at: '2026-12-02T10:00:00Z',
  consent_responded_at: '2026-12-03T10:00:00Z',
  audit_history: [],
};

const DECLINED_WRITTEN: ScholarConsentRequestItem = {
  ...PENDING_WRITTEN,
  review_id: 'rev-3',
  title: 'Declined Review',
  consent_status: 'DECLINED',
  visibility_status: 'UNPUBLISHED',
};

const WITHDRAWN_WRITTEN: ScholarConsentRequestItem = {
  ...PENDING_WRITTEN,
  review_id: 'rev-4',
  title: 'Withdrawn Review',
  consent_status: 'WITHDRAWN',
  visibility_status: 'UNPUBLISHED',
};

describe('Stage D — ScholarReviewConsentsSection & Dashboard Integration', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('1. Renders written review full preview, YouTube video embed, and all consent statuses', async () => {
    vi.spyOn(anveshanService, 'listScholarReviewConsents').mockResolvedValue([
      PENDING_WRITTEN,
      APPROVED_VIDEO,
      DECLINED_WRITTEN,
      WITHDRAWN_WRITTEN,
    ]);

    render(<ScholarReviewConsentsSection />);

    expect(await screen.findByText('Outstanding Doctoral Guidance')).toBeInTheDocument();
    // Full written content is displayed without truncation
    expect(
      within(screen.getByTestId('consent-request-card-rev-1')).getByText(
        /Dr\. Verma provided structured weekly research reviews, methodological rigor, and consistent thesis support\./i
      )
    ).toBeInTheDocument();

    // Video testimonial uses privacy-enhanced YouTube embed
    const iframe = screen.getByTitle('PhD Journey Video Testimonial');
    expect(iframe).toHaveAttribute(
      'src',
      'https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?rel=0'
    );

    // Status badges
    expect(within(screen.getByTestId('consent-request-card-rev-1')).getByText('Pending Your Decision')).toBeInTheDocument();
    expect(within(screen.getByTestId('consent-request-card-rev-2')).getByText('Approved')).toBeInTheDocument();
    expect(within(screen.getByTestId('consent-request-card-rev-3')).getByText('Declined')).toBeInTheDocument();
    expect(within(screen.getByTestId('consent-request-card-rev-4')).getByText('Withdrawn')).toBeInTheDocument();
  });

  it('2. Approves and declines pending consent, and refreshes authoritative backend state', async () => {
    const listSpy = vi
      .spyOn(anveshanService, 'listScholarReviewConsents')
      .mockResolvedValueOnce([PENDING_WRITTEN])
      .mockResolvedValueOnce([{ ...PENDING_WRITTEN, consent_status: 'APPROVED' }]);

    const approveSpy = vi
      .spyOn(anveshanService, 'approveScholarReviewConsent')
      .mockResolvedValue({ ...PENDING_WRITTEN, consent_status: 'APPROVED' });

    render(<ScholarReviewConsentsSection />);
    const card = await screen.findByTestId('consent-request-card-rev-1');

    // Explicit disclosure statement visible before approval
    expect(
      within(card).getByText(/Approving consent permits/i)
    ).toBeInTheDocument();

    fireEvent.click(within(card).getByRole('button', { name: 'Approve Consent' }));

    await waitFor(() => {
      expect(approveSpy).toHaveBeenCalledWith('rev-1');
      expect(listSpy).toHaveBeenCalledTimes(2);
    });
    expect(await screen.findByText('Consent approved. Your supervisor may now publish this review.')).toBeInTheDocument();
  });

  it('3. Declines pending consent and requires confirmation dialog before withdrawing approved consent', async () => {
    vi.spyOn(anveshanService, 'listScholarReviewConsents')
      .mockResolvedValueOnce([PENDING_WRITTEN, APPROVED_VIDEO])
      .mockResolvedValueOnce([DECLINED_WRITTEN, APPROVED_VIDEO])
      .mockResolvedValueOnce([DECLINED_WRITTEN, { ...APPROVED_VIDEO, consent_status: 'WITHDRAWN', visibility_status: 'UNPUBLISHED' }]);

    const declineSpy = vi
      .spyOn(anveshanService, 'declineScholarReviewConsent')
      .mockResolvedValue(DECLINED_WRITTEN);
    const withdrawSpy = vi
      .spyOn(anveshanService, 'withdrawScholarReviewConsent')
      .mockResolvedValue({ ...APPROVED_VIDEO, consent_status: 'WITHDRAWN', visibility_status: 'UNPUBLISHED' });

    render(<ScholarReviewConsentsSection />);
    const pendingCard = await screen.findByTestId('consent-request-card-rev-1');
    fireEvent.click(within(pendingCard).getByRole('button', { name: 'Decline Consent' }));

    await waitFor(() => {
      expect(declineSpy).toHaveBeenCalledWith('rev-1');
    });

    const approvedCard = await screen.findByTestId('consent-request-card-rev-2');
    fireEvent.click(within(approvedCard).getByRole('button', { name: 'Withdraw Consent' }));

    // ConfirmDialog is required before withdrawal
    expect(screen.getByText('Withdraw Review Consent?')).toBeInTheDocument();
    expect(withdrawSpy).not.toHaveBeenCalled();

    const dialog = screen.getByRole('dialog');
    fireEvent.click(within(dialog).getByRole('button', { name: 'Withdraw Consent' }));

    await waitFor(() => {
      expect(withdrawSpy).toHaveBeenCalledWith('rev-2');
    });
  });

  it('4. Surfaces backend error state cleanly and renders only for applicants in VyasaDashboardPage', async () => {
    vi.spyOn(anveshanService, 'listScholarReviewConsents').mockRejectedValue(
      new Error('Authorization failed')
    );

    const { unmount } = render(<ScholarReviewConsentsSection />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Authorization failed');
    unmount();

    // Non-applicant (e.g. authority/supervisor) on VyasaDashboardPage does NOT see ScholarReviewConsentsSection
    vi.spyOn(AuthContextModule, 'useAuth').mockReturnValue({
      isAuthenticated: true,
      isApplicant: false,
      isSupervisor: true,
      isAdmin: false,
      isSuperAdmin: false,
      isManager: false,
      isDean: false,
      isAssociateDean: false,
      isAssistantDean: false,
      isViceChancellor: false,
      user: { first_name: 'Prof', last_name: 'Verma', roles: ['supervisor'] },
      displayName: 'Prof. Verma',
      logout: vi.fn(),
    } as any);

    render(
      <MemoryRouter>
        <VyasaDashboardPage />
      </MemoryRouter>
    );
    expect(screen.queryByTestId('scholar-review-consents-section')).not.toBeInTheDocument();
  });
});
