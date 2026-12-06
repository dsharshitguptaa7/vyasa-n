import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthContext, AuthContextValue } from '../../../context/AuthContext';
import { SupervisorDocumentsWorkspace } from '../components/SupervisorDocumentsWorkspace';
import { AnveshanDocumentReviewQueuePage } from '../pages/AnveshanDocumentReviewQueuePage';
import { anveshanService } from '../services/anveshanService';
import type {
  ManagerDocumentReviewQueueItem,
  SupervisorDocument,
} from '../types/anveshan';

function buildManagerAuth(): AuthContextValue {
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
  };
}

const sampleCvDoc: SupervisorDocument = {
  id: 'doc-cv-1',
  supervisor_id: 'sup-1',
  document_kind: 'ACADEMIC_CV',
  category: 'ACADEMIC_CV',
  title: 'Academic CV',
  description: null,
  latest_version_id: 'ver-cv-1',
  current_approved_version_id: 'ver-cv-1',
  is_public_opted_in: false,
  is_photo_public: null,
  is_public_profile_visible: true,
  is_publicly_accessible: false,
  latest_version: {
    id: 'ver-cv-1',
    document_id: 'doc-cv-1',
    supervisor_id: 'sup-1',
    version_number: 1,
    original_filename: 'cv_v1.pdf',
    detected_mime_type: 'application/pdf',
    file_size_bytes: 102400,
    sha256_checksum: 'a'.repeat(64),
    review_status: 'UPLOADED',
    is_archived: false,
    created_at: '2026-12-06T00:00:00Z',
  },
  current_approved_version: {
    id: 'ver-cv-1',
    document_id: 'doc-cv-1',
    supervisor_id: 'sup-1',
    version_number: 1,
    original_filename: 'cv_v1.pdf',
    detected_mime_type: 'application/pdf',
    file_size_bytes: 102400,
    sha256_checksum: 'a'.repeat(64),
    review_status: 'APPROVED',
    is_archived: false,
    created_at: '2026-12-06T00:00:00Z',
  },
  versions: [
    {
      id: 'ver-cv-1',
      document_id: 'doc-cv-1',
      supervisor_id: 'sup-1',
      version_number: 1,
      original_filename: 'cv_v1.pdf',
      detected_mime_type: 'application/pdf',
      file_size_bytes: 102400,
      sha256_checksum: 'a'.repeat(64),
      review_status: 'UPLOADED',
      is_archived: false,
      created_at: '2026-12-06T00:00:00Z',
    },
  ],
  created_at: '2026-12-06T00:00:00Z',
  updated_at: '2026-12-06T00:00:00Z',
};

describe('ANVESHAN Phase 2 — Photo, CV & Document Vault UI', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders Photo, CV opt-in confirmation, and all 7 Vault categories', async () => {
    vi.spyOn(anveshanService, 'getSupervisorPhotoStatus').mockResolvedValue(null);
    vi.spyOn(anveshanService, 'getSupervisorCv').mockResolvedValue(sampleCvDoc);
    vi.spyOn(anveshanService, 'listSupervisorVaultDocuments').mockResolvedValue([]);
    const visSpy = vi
      .spyOn(anveshanService, 'setSupervisorCvVisibility')
      .mockResolvedValue({ ...sampleCvDoc, is_public_opted_in: true });

    render(<SupervisorDocumentsWorkspace />);

    await waitFor(() => {
      expect(screen.getByText('Profile Photograph')).toBeInTheDocument();
      expect(screen.getByText('Academic CV (PDF Only)')).toBeInTheDocument();
      expect(screen.getByText('Academic Document Vault')).toBeInTheDocument();
    });

    // Verify all 7 categories exist in selector
    const catSelect = screen.getByLabelText(/Document Category/i) as HTMLSelectElement;
    expect(catSelect.options.length).toBe(7);

    // Explicit CV public visibility toggle confirmation
    fireEvent.click(screen.getByRole('button', { name: /Enable Public CV Visibility/i }));
    fireEvent.click(screen.getByRole('button', { name: /^Confirm$/i }));

    await waitFor(() => {
      expect(visSpy).toHaveBeenCalledWith(true);
    });
  });

  it('allows Manager to approve submitted CV and archive approved version', async () => {
    const submittedItem: ManagerDocumentReviewQueueItem = {
      version_id: 'ver-1',
      document_id: 'doc-1',
      supervisor_id: 'sup-1',
      supervisor_name: 'Dr. Supervisor A',
      employee_or_faculty_code: 'EMP-01',
      document_kind: 'ACADEMIC_CV',
      category: 'ACADEMIC_CV',
      title: 'Academic CV',
      version_number: 1,
      original_filename: 'cv.pdf',
      detected_mime_type: 'application/pdf',
      file_size_bytes: 50000,
      review_status: 'SUBMITTED',
      is_archived: false,
      created_at: '2026-12-06T00:00:00Z',
    };

    vi.spyOn(anveshanService, 'listDocumentReviewQueue')
      .mockResolvedValueOnce([submittedItem])
      .mockResolvedValueOnce([{ ...submittedItem, review_status: 'APPROVED' }])
      .mockResolvedValueOnce([{ ...submittedItem, review_status: 'ARCHIVED', is_archived: true }]);

    const approveSpy = vi
      .spyOn(anveshanService, 'approveDocumentVersion')
      .mockResolvedValue({ ...submittedItem, review_status: 'APPROVED' });
    const archiveSpy = vi
      .spyOn(anveshanService, 'archiveDocumentVersion')
      .mockResolvedValue({ ...submittedItem, review_status: 'ARCHIVED', is_archived: true });

    render(
      <AuthContext.Provider value={buildManagerAuth()}>
        <AnveshanDocumentReviewQueuePage />
      </AuthContext.Provider>,
    );

    await waitFor(() => {
      expect(screen.getByText('Dr. Supervisor A')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /^Approve$/i }));
    await waitFor(() => {
      expect(approveSpy).toHaveBeenCalledWith('ver-1', undefined);
    });

    const reasonInput = screen.getByLabelText(/Review comment or archival reason/i);
    fireEvent.change(reasonInput, { target: { value: 'Replaced by new term CV' } });
    fireEvent.click(screen.getByRole('button', { name: /Archive Approved Version/i }));

    await waitFor(() => {
      expect(archiveSpy).toHaveBeenCalledWith('ver-1', 'Replaced by new term CV');
    });
  });
});
