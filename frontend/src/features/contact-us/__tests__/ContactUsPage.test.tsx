import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { ContactUsPage } from '../ContactUsPage';
import { contactUsService } from '../../../services/contactUsService';
import { ContactUsManagementPage } from '../../../admin/pages/website/ContactUsManagementPage';
import { contactUsAdminService } from '../../../admin/services/contactUsAdminService';
import { AuthProvider } from '../../../context/AuthContext';

vi.mock('../../../services/contactUsService', () => ({
  contactUsService: {
    getPublicContacts: vi.fn(),
    submitEnquiry: vi.fn(),
  },
}));

vi.mock('../../../admin/services/contactUsAdminService', () => ({
  contactUsAdminService: {
    listContacts: vi.fn(),
    createContact: vi.fn(),
    updateContact: vi.fn(),
    deleteContact: vi.fn(),
    listEnquiries: vi.fn(),
    getEnquiry: vi.fn(),
    updateEnquiryStatus: vi.fn(),
    deleteEnquiry: vi.fn(),
  },
}));

describe('ContactUsPage (Public)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders active official contacts with mailto links', async () => {
    vi.mocked(contactUsService.getPublicContacts).mockResolvedValueOnce([
      {
        id: 'c1',
        name: 'Prof. A. K. Verma',
        designation: 'Director, Research & Development',
        email: 'director.rd@csjmu.ac.in',
        display_order: 1,
      },
    ]);

    render(
      <MemoryRouter>
        <ContactUsPage />
      </MemoryRouter>
    );

    expect(await screen.findByText('Prof. A. K. Verma')).toBeInTheDocument();
    expect(screen.getByText('Director, Research & Development')).toBeInTheDocument();
    const mailLink = screen.getByRole('link', { name: /director\.rd@csjmu\.ac\.in/i });
    expect(mailLink).toHaveAttribute('href', 'mailto:director.rd@csjmu.ac.in');
  });

  it('renders empty state when no contacts are configured', async () => {
    vi.mocked(contactUsService.getPublicContacts).mockResolvedValueOnce([]);

    render(
      <MemoryRouter>
        <ContactUsPage />
      </MemoryRouter>
    );

    expect(await screen.findByText('No official contacts listed')).toBeInTheDocument();
  });

  it('validates enquiry form and submits successfully with form reset', async () => {
    vi.mocked(contactUsService.getPublicContacts).mockResolvedValueOnce([]);
    vi.mocked(contactUsService.submitEnquiry).mockResolvedValueOnce({
      id: 'e1',
      subject: 'Portal Assistance',
      submitted_at: '2026-12-07T01:00:00Z',
    });

    render(
      <MemoryRouter>
        <ContactUsPage />
      </MemoryRouter>
    );

    // Submit empty form -> validation errors
    fireEvent.click(screen.getByRole('button', { name: /submit enquiry/i }));
    expect(await screen.findByText('Please enter your full name.')).toBeInTheDocument();
    expect(screen.getByText('Please enter your email address.')).toBeInTheDocument();
    expect(contactUsService.submitEnquiry).not.toHaveBeenCalled();

    // Fill valid inputs
    fireEvent.change(screen.getByPlaceholderText('Enter your full name'), {
      target: { value: 'Rohan Mehta' },
    });
    fireEvent.change(screen.getByPlaceholderText('you@example.com'), {
      target: { value: 'rohan@example.com' },
    });
    fireEvent.change(screen.getByPlaceholderText('Brief subject of your enquiry'), {
      target: { value: 'Portal Assistance' },
    });
    fireEvent.change(screen.getByPlaceholderText('Write your enquiry details here...'), {
      target: { value: 'I would like to know about the Ph.D. portal schedule.' },
    });

    fireEvent.click(screen.getByRole('button', { name: /submit enquiry/i }));

    await waitFor(() => {
      expect(contactUsService.submitEnquiry).toHaveBeenCalledWith({
        name: 'Rohan Mehta',
        email: 'rohan@example.com',
        subject: 'Portal Assistance',
        message: 'I would like to know about the Ph.D. portal schedule.',
        website: undefined,
      });
    });

    expect(
      await screen.findByText(/Your enquiry "Portal Assistance" has been received/i)
    ).toBeInTheDocument();
    expect(screen.getByPlaceholderText('Enter your full name')).toHaveValue('');
  });
});

describe('ContactUsManagementPage (Sadmin)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders official contacts tab and enquiries tab with status update', async () => {
    vi.mocked(contactUsAdminService.listContacts).mockResolvedValue([
      {
        id: 'c1',
        name: 'Dr. S. Gupta',
        designation: 'Nodal Officer',
        email: 'nodal@csjmu.ac.in',
        is_active: true,
        display_order: 1,
        created_at: '2026-12-07T01:00:00Z',
        updated_at: '2026-12-07T01:00:00Z',
      },
    ]);
    vi.mocked(contactUsAdminService.listEnquiries).mockResolvedValue({
      items: [
        {
          id: 'e1',
          name: 'Priya Nair',
          email: 'priya@example.com',
          subject: 'Grant Clarification',
          message: 'Please clarify the ANUDAAN grant guidelines.',
          status: 'NEW',
          created_at: '2026-12-07T01:05:00Z',
          updated_at: '2026-12-07T01:05:00Z',
        },
      ],
      total: 1,
      new_count: 1,
      skip: 0,
      limit: 15,
    });

    render(
      <MemoryRouter>
        <AuthProvider>
          <ContactUsManagementPage />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText('Dr. S. Gupta')).toBeInTheDocument();

    // Switch to Enquiries tab
    fireEvent.click(screen.getByRole('tab', { name: /enquiries/i }));
    expect(await screen.findByText('Priya Nair')).toBeInTheDocument();
    expect(screen.getByText('Grant Clarification')).toBeInTheDocument();
  });
});
