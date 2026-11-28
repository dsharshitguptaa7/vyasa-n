import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { BrowserRouter } from 'react-router-dom';
import { GrievanceGlanceSection } from '../components/GrievanceGlanceSection';
import { LandingPage } from '../LandingPage';
import { grievanceTransparencyService } from '../../../services/grievanceTransparencyService';
import { visitorService } from '../../../services/visitorService';

describe('GrievanceGlanceSection Suite', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('1. Renders loading state initially without crashing', () => {
    vi.spyOn(grievanceTransparencyService, 'getPublicStats').mockReturnValue(
      new Promise(() => {}) // never resolves
    );

    render(<GrievanceGlanceSection />);

    expect(screen.getByRole('region', { name: /Grievance Redressal at a Glance/i })).toBeInTheDocument();
    expect(screen.getByText(/Grievance Redressal at a Glance/i)).toBeInTheDocument();
    expect(screen.getByText(/Registered Applicants/i)).toBeInTheDocument();
    expect(screen.getByText(/Grievances Resolved/i)).toBeInTheDocument();
    expect(screen.getByTestId('stat-card-registered-applicants')).toBeInTheDocument();
    expect(screen.getByTestId('stat-card-grievances-resolved')).toBeInTheDocument();
  });

  it('2. Loads and displays live backend grievance statistics', async () => {
    vi.spyOn(grievanceTransparencyService, 'getPublicStats').mockResolvedValue({
      registered_applicants: 775,
      grievances_resolved: 48,
    });

    render(<GrievanceGlanceSection />);

    await waitFor(() => {
      expect(screen.getByTestId('stat-registered-applicants')).toBeInTheDocument();
      expect(screen.getByTestId('stat-grievances-resolved')).toBeInTheDocument();
    });

    // Verify prominent numbers settle with locale formatting
    await waitFor(() => {
      expect(screen.getByTestId('stat-registered-applicants')).toHaveTextContent('775');
      expect(screen.getByTestId('stat-grievances-resolved')).toHaveTextContent('48');
    });

    // Verify section badges, labels and descriptions
    expect(screen.getByText(/Atharva Veda • Grievance Transparency/i)).toBeInTheDocument();
    expect(screen.getByText(/Unique Scholars/i)).toBeInTheDocument();
    expect(screen.getByText(/Statutory Redressal/i)).toBeInTheDocument();
    expect(
      screen.getByText(/Total unique applicants registered through the Grievance module across academic disciplines/i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Total grievances successfully resolved through multi-tier review and institutional authority workflows/i)
    ).toBeInTheDocument();

    // Verify footer guarantees
    expect(screen.getByText(/Live Aggregated Statistics/i)).toBeInTheDocument();
    expect(screen.getByText(/Zero PII Exposure \(Public Aggregate Only\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Atharva Veda: निवारण Data Source/i)).toBeInTheDocument();
  });

  it('3. Gracefully displays fallback state if API fails without crashing', async () => {
    vi.spyOn(grievanceTransparencyService, 'getPublicStats').mockRejectedValue(new Error('Network error'));

    render(<GrievanceGlanceSection />);

    await waitFor(() => {
      expect(screen.getByTestId('stat-card-registered-applicants')).toHaveTextContent('—');
      expect(screen.getByTestId('stat-card-grievances-resolved')).toHaveTextContent('—');
    });

    // Heading and labels remain visible and clean
    expect(screen.getByText(/Grievance Redressal at a Glance/i)).toBeInTheDocument();
    expect(screen.getByText(/Registered Applicants/i)).toBeInTheDocument();
    expect(screen.getByText(/Grievances Resolved/i)).toBeInTheDocument();
  });

  it('4. Integrates seamlessly into LandingPage preserving 12 institutional sections', async () => {
    vi.spyOn(grievanceTransparencyService, 'getPublicStats').mockResolvedValue({
      registered_applicants: 775,
      grievances_resolved: 48,
    });
    vi.spyOn(visitorService, 'getOrTrackVisitor').mockResolvedValue({
      total_visitors: 500,
      today_visitors: 25,
      date: '2026-11-28',
      timezone: 'Asia/Kolkata',
    });

    render(
      <BrowserRouter>
        <LandingPage />
      </BrowserRouter>
    );

    // Verify Grievance Redressal at a Glance is rendered inside LandingPage
    expect(document.getElementById('grievance-glance')).toBeInTheDocument();
    expect(screen.getByText(/Grievance Redressal at a Glance/i)).toBeInTheDocument();

    // Verify exactly 12 <section> tags remain intact on LandingPage
    const sections = Array.from(document.querySelectorAll('section'));
    expect(sections.length).toBe(12);
  });
});
