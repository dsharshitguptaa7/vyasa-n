import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { LandingPage } from '../LandingPage';
import { AuthProvider } from '../../../context/AuthContext';

const mockNavigate = vi.fn();
vi.mock('react-router-dom', async () => {
  const actual = await vi.importActual<any>('react-router-dom');
  return {
    ...actual,
    useNavigate: () => mockNavigate,
  };
});

describe('VYASA Landing Page — SHODHSETU Fourth Operational Pillar', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  const renderLanding = () =>
    render(
      <MemoryRouter initialEntries={['/']}>
        <AuthProvider>
          <LandingPage />
        </AuthProvider>
      </MemoryRouter>
    );

  it('1. Four Domains section presents RIG VEDA / SHODHSETU as an operational pillar', () => {
    renderLanding();
    const domainsSection = document.getElementById('domains')!;
    expect(domainsSection).toBeInTheDocument();

    expect(within(domainsSection).getByRole('heading', { level: 3, name: 'शोधसेतु' })).toBeInTheDocument();
    expect(within(domainsSection).getByText('Research & Knowledge Creation')).toBeInTheDocument();
    expect(within(domainsSection).queryByText(/Conceptual Domain/i)).toBeNull();
    expect(within(domainsSection).queryByText(/Future Development/i)).toBeNull();

    const exploreBtn = within(domainsSection).getByRole('button', { name: 'Open शोधसेतु' });
    fireEvent.click(exploreBtn);
    expect(mockNavigate).toHaveBeenCalledWith('/anveshan');
  });

  it('2. Operational Pillars section renders all four pillars and navigates cleanly', () => {
    renderLanding();
    const pillarsSection = document.getElementById('operational-pillars')!;
    expect(pillarsSection).toBeInTheDocument();
    expect(
      within(pillarsSection).getByRole('heading', {
        level: 2,
        name: 'Four Operational Pillars. One Unified Ecosystem.',
      })
    ).toBeInTheDocument();

    // Existing 3 pillars remain intact
    const samikshaCard = screen.getByTestId('service-card-samiksha');
    const nivaranCard = screen.getByTestId('service-card-nivaran');
    const anudaanCard = screen.getByTestId('service-card-anudaan');
    const shodhsetuCard = screen.getByTestId('service-card-shodhsetu');

    expect(shodhsetuCard).toBeInTheDocument();
    expect(samikshaCard).toBeInTheDocument();
    expect(nivaranCard).toBeInTheDocument();
    expect(anudaanCard).toBeInTheDocument();
    

    // SHODHSETU card content
    expect(within(shodhsetuCard).getByText('RIG VEDA')).toBeInTheDocument();
    expect(within(shodhsetuCard).getByText('Operational Pillar')).toBeInTheDocument();
    expect(within(shodhsetuCard).getByText('शोधसेतु')).toBeInTheDocument();
    expect(within(shodhsetuCard).getByText(/Pillar • Research & Knowledge Creation/i)).toBeInTheDocument();
    expect(
      within(shodhsetuCard).getByText(
        /Explore CSJMU's unified research and knowledge repository, connecting verified researchers, Ph\.D\. scholars, supervisors, research centres, bibliometric profiles and published academic works\./i
      )
    ).toBeInTheDocument();

    // 6 capability chips
    expect(within(shodhsetuCard).getByText('Researcher & Scholar Profiles')).toBeInTheDocument();
    expect(within(shodhsetuCard).getByText('Supervisor–Scholar Connectivity')).toBeInTheDocument();
    expect(within(shodhsetuCard).getByText('Research Centre Directory')).toBeInTheDocument();
    expect(within(shodhsetuCard).getByText('Scopus Bibliometric Profiles')).toBeInTheDocument();
    expect(within(shodhsetuCard).getByText('Academic Publications')).toBeInTheDocument();
    expect(within(shodhsetuCard).getByText('Institutional Knowledge Repository')).toBeInTheDocument();

    // SHODHSETU Explore CTA
    fireEvent.click(within(shodhsetuCard).getByRole('button', { name: 'Explore शोधसेतु' }));
    expect(mockNavigate).toHaveBeenCalledWith('/anveshan');

    // Verify existing 3 pillars still route correctly
    fireEvent.click(within(samikshaCard).getByRole('button', { name: 'Explore समीक्षा' }));
    expect(mockNavigate).toHaveBeenCalledWith('/modules/sama-veda');

    fireEvent.click(within(nivaranCard).getByRole('button', { name: 'Explore निवारण' }));
    expect(mockNavigate).toHaveBeenCalledWith('/modules/atharva-veda/nivaran');

    fireEvent.click(within(anudaanCard).getByRole('button', { name: 'Explore अनुदान' }));
    expect(mockNavigate).toHaveBeenCalledWith('/modules/yajur-veda/anudaan');
  });

  it('3. Detailed SHODHSETU showcase displays required headings, capabilities, and public links', () => {
    renderLanding();
    const showcase = document.getElementById('anveshan')!;
    expect(showcase).toBeInTheDocument();

    expect(within(showcase).getByText('ऋग्वेद · प्रथम स्तंभ')).toBeInTheDocument();
    expect(within(showcase).getByText(/RIG VEDA\s+[•·]\s+FIRST PILLAR OF RESEARCH GOVERNANCE/i)).toBeInTheDocument();
    expect(within(showcase).getByRole('heading', { level: 2, name: 'शोधसेतु' })).toBeInTheDocument();
    expect(within(showcase).getByText('केंद्रीय शोध एवं ज्ञान संग्रहालय')).toBeInTheDocument();
    expect(within(showcase).getByText('शोधसेतु — Research & Knowledge Creation')).toBeInTheDocument();
    expect(within(showcase).getByText('Central Research Repository of CSJMU, Kanpur.')).toBeInTheDocument();

    expect(within(showcase).getByText('Researcher & Scholar Profiles')).toBeInTheDocument();
    expect(within(showcase).getByText('Supervisor–Scholar Connectivity')).toBeInTheDocument();
    expect(within(showcase).getByText('Research Centre Directory')).toBeInTheDocument();
    expect(within(showcase).getByText('Scopus Bibliometric Profiles')).toBeInTheDocument();
    expect(within(showcase).getByText('Academic Publications')).toBeInTheDocument();
    expect(within(showcase).getByText('Institutional Knowledge Repository')).toBeInTheDocument();

    fireEvent.click(within(showcase).getByRole('button', { name: 'Explore शोधसेतु' }));
    expect(mockNavigate).toHaveBeenCalledWith('/anveshan');

    fireEvent.click(within(showcase).getByRole('button', { name: 'Browse Supervisors in शोधसेतु' }));
    expect(mockNavigate).toHaveBeenCalledWith('/anveshan/supervisors');

    fireEvent.click(within(showcase).getByRole('button', { name: 'Browse Scholars in शोधसेतु' }));
    expect(mockNavigate).toHaveBeenCalledWith('/anveshan/scholars');
  });
});
