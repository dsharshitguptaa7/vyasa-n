import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthContext, AuthContextValue } from '../../../context/AuthContext';
import { AnveshanDirectoriesPage } from '../pages/AnveshanDirectoriesPage';
import { anveshanService } from '../services/anveshanService';

function buildAuth(overrides: Partial<AuthContextValue>): AuthContextValue {
  return {
    user: {
      id: 'u1',
      email: 'actor@csjmu.ac.in',
      roles: ['authority'],
      first_name: 'Test',
      last_name: 'Actor',
    } as AuthContextValue['user'],
    token: 'tok',
    isAuthenticated: true,
    isLoading: false,
    isAdmin: false,
    isSuperAdmin: false,
    isViceChancellor: false,
    isAuthority: true,
    isApplicant: false,
    isManager: false,
    isAssistantDean: false,
    isAssociateDean: false,
    isDean: false,
    authorityRole: null,
    authorityId: 'a1',
    authorityDesignation: null,
    persona: 'authority',
    displayName: 'Test Actor',
    login: vi.fn(),
    completeTwoFactorAuth: vi.fn(),
    logout: vi.fn(),
    refreshUser: vi.fn(),
    ...overrides,
  };
}

describe('ANVESHAN Research Centre Deactivation & Deletion', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('supports Research Centre status filters, deactivation, reactivation, and safe deletion for Managers', async () => {
    const activeReferencedCentre = {
      id: 'rc-ref',
      centre_code: 'REF-01',
      name: 'School of Referenced Sciences',
      centre_type: 'UNIVERSITY_DEPARTMENT' as const,
      city_or_campus: 'Main Campus',
      is_active: true,
      supervisor_count: 2,
      active_supervisor_count: 2,
      candidate_count: 3,
      applicant_profile_count: 1,
      created_by_user_id: 'u1',
      created_at: '2026-09-01T10:00:00Z',
      updated_at: '2026-09-01T10:00:00Z',
    };
    const activeEmptyCentre = {
      id: 'rc-empty',
      centre_code: 'EMP-01',
      name: 'Empty Test Centre',
      centre_type: 'OTHER' as const,
      city_or_campus: 'North Campus',
      is_active: true,
      supervisor_count: 0,
      active_supervisor_count: 0,
      candidate_count: 0,
      applicant_profile_count: 0,
      created_by_user_id: 'u1',
      created_at: '2026-09-01T10:00:00Z',
      updated_at: '2026-09-01T10:00:00Z',
    };
    const inactiveCentre = {
      id: 'rc-inact',
      centre_code: 'INA-01',
      name: 'Archived Centre',
      centre_type: 'AFFILIATED_COLLEGE_CENTRE' as const,
      city_or_campus: 'City Campus',
      is_active: false,
      supervisor_count: 1,
      active_supervisor_count: 0,
      candidate_count: 0,
      applicant_profile_count: 0,
      created_by_user_id: 'u1',
      created_at: '2026-09-01T10:00:00Z',
      updated_at: '2026-09-01T10:00:00Z',
    };

    vi.spyOn(anveshanService, 'listResearchCentres').mockResolvedValue({
      items: [activeReferencedCentre, activeEmptyCentre, inactiveCentre],
      total: 3,
      page: 1,
      page_size: 500,
      total_pages: 1,
    });
    vi.spyOn(anveshanService, 'listSupervisors').mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 500,
      total_pages: 1,
    });
    vi.spyOn(anveshanService, 'listRoutingSubjects').mockResolvedValue([]);
    const statusSpy = vi.spyOn(anveshanService, 'setResearchCentreStatus').mockResolvedValue({
      ...activeReferencedCentre,
      is_active: false,
    });
    const deleteSpy = vi.spyOn(anveshanService, 'deleteResearchCentre').mockResolvedValue({
      id: 'rc-empty',
      name: 'Empty Test Centre',
      deleted: true,
      message: "Research centre 'Empty Test Centre' permanently deleted.",
    });

    render(
      <AuthContext.Provider value={buildAuth({ isManager: true, authorityRole: 'MANAGER' })}>
        <MemoryRouter initialEntries={['/modules/anveshan/research-centres']}>
          <Routes>
            <Route path="/modules/anveshan/research-centres" element={<AnveshanDirectoriesPage />} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );

    await waitFor(() => {
      expect(screen.getAllByText('School of Referenced Sciences').length).toBeGreaterThan(0);
      expect(screen.getAllByText('Empty Test Centre').length).toBeGreaterThan(0);
    });

    expect(screen.getAllByRole('option', { name: 'All Centres' }).length).toBeGreaterThan(0);
    expect(screen.getByRole('option', { name: 'Active Centres' })).toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'Inactive Centres' })).toBeInTheDocument();

    const deleteButtons = screen.getAllByRole('button', { name: 'Delete' });
    expect(deleteButtons).toHaveLength(1);

    const deactivateButtons = screen.getAllByRole('button', { name: 'Deactivate' });
    fireEvent.click(deactivateButtons[0]);

    await waitFor(() => {
      expect(screen.getByText('Deactivate Research Centre')).toBeInTheDocument();
      expect(screen.getByText('Historical Records Preserved')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: 'Confirm Deactivate' }));

    await waitFor(() => {
      expect(statusSpy).toHaveBeenCalledWith('rc-ref', false);
    });

    fireEvent.change(screen.getByLabelText('Status'), { target: { value: 'inactive' } });
    await waitFor(() => {
      expect(screen.getAllByText('Archived Centre').length).toBeGreaterThan(0);
    });
    fireEvent.click(screen.getByRole('button', { name: 'Activate' }));
    await waitFor(() => {
      expect(screen.getByText('Activate Research Centre')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: 'Confirm Activate' }));
    await waitFor(() => {
      expect(statusSpy).toHaveBeenCalledWith('rc-inact', true);
    });

    fireEvent.change(screen.getByLabelText('Status'), { target: { value: 'active' } });
    await waitFor(() => {
      expect(screen.getAllByText('Empty Test Centre').length).toBeGreaterThan(0);
    });
    fireEvent.click(screen.getByRole('button', { name: 'Delete' }));
    await waitFor(() => {
      expect(screen.getByText('Permanently Delete Research Centre')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: 'Confirm Permanent Delete' }));
    await waitFor(() => {
      expect(deleteSpy).toHaveBeenCalledWith('rc-empty');
    });
  });

  it('hides Edit, Deactivate, Activate, and Delete actions for non-manager users', async () => {
    vi.spyOn(anveshanService, 'listResearchCentres').mockResolvedValue({
      items: [
        {
          id: 'rc-1',
          centre_code: 'RC-1',
          name: 'Readonly Centre',
          centre_type: 'UNIVERSITY_DEPARTMENT',
          city_or_campus: 'Main Campus',
          is_active: true,
          supervisor_count: 0,
          active_supervisor_count: 0,
          candidate_count: 0,
          applicant_profile_count: 0,
          created_by_user_id: 'u1',
          created_at: '2026-09-01T10:00:00Z',
          updated_at: '2026-09-01T10:00:00Z',
        },
      ],
      total: 1,
      page: 1,
      page_size: 500,
      total_pages: 1,
    });
    vi.spyOn(anveshanService, 'listSupervisors').mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 500,
      total_pages: 1,
    });
    vi.spyOn(anveshanService, 'listRoutingSubjects').mockResolvedValue([]);

    render(
      <AuthContext.Provider value={buildAuth({ isManager: false, isAssistantDean: true, authorityRole: 'ASSISTANT_DEAN' })}>
        <MemoryRouter initialEntries={['/modules/anveshan/research-centres']}>
          <Routes>
            <Route path="/modules/anveshan/research-centres" element={<AnveshanDirectoriesPage />} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );

    await waitFor(() => {
      expect(screen.getAllByText('Readonly Centre').length).toBeGreaterThan(0);
    });
    expect(screen.getByRole('button', { name: 'View Details' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Edit' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Deactivate' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Delete' })).not.toBeInTheDocument();
  });
});
