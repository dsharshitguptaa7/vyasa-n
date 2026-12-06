import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { GenerateAcademicCvPanel } from '../components/GenerateAcademicCvPanel';
import { anveshanService } from '../services/anveshanService';
import type { SupervisorCvCompleteness, SupervisorDocument } from '../types/anveshan';

vi.mock('../components/PdfDocumentViewer', () => ({
  PdfDocumentViewer: ({ title }: { title?: string }) => (
    <div data-testid="mock-pdf-viewer">{title}</div>
  ),
}));

const sampleExistingCv: SupervisorDocument = {
  id: 'doc-cv-1',
  supervisor_id: 'sup-1',
  document_kind: 'ACADEMIC_CV',
  category: 'ACADEMIC_CV',
  title: 'Academic CV',
  description: null,
  latest_version_id: 'ver-cv-1',
  current_approved_version_id: 'ver-cv-1',
  is_public_opted_in: true,
  is_photo_public: null,
  is_public_profile_visible: true,
  is_publicly_accessible: true,
  latest_version: {
    id: 'ver-cv-1',
    document_id: 'doc-cv-1',
    supervisor_id: 'sup-1',
    version_number: 1,
    original_filename: 'old-cv.pdf',
    detected_mime_type: 'application/pdf',
    file_size_bytes: 12000,
    sha256_checksum: 'a'.repeat(64),
    review_status: 'APPROVED',
    is_archived: false,
    created_at: '2026-12-01T00:00:00Z',
  },
  current_approved_version: {
    id: 'ver-cv-1',
    document_id: 'doc-cv-1',
    supervisor_id: 'sup-1',
    version_number: 1,
    original_filename: 'old-cv.pdf',
    detected_mime_type: 'application/pdf',
    file_size_bytes: 12000,
    sha256_checksum: 'a'.repeat(64),
    review_status: 'APPROVED',
    is_archived: false,
    created_at: '2026-12-01T00:00:00Z',
  },
  versions: [],
  created_at: '2026-12-01T00:00:00Z',
  updated_at: '2026-12-01T00:00:00Z',
};

const sampleCompleteness: SupervisorCvCompleteness = {
  supervisor_id: 'sup-1',
  supervisor_name: 'Prof. Rajesh Sharma',
  generated_at: '2026-12-06T12:00:00Z',
  data_coverage_date: '06 December 2026',
  has_existing_cv: true,
  current_cv_filename: 'old-cv.pdf',
  current_cv_version_number: 1,
  current_cv_updated_at: '2026-12-01T00:00:00Z',
  completeness_percentage: 80,
  available_sections_count: 8,
  total_sections_count: 10,
  sections: [
    { key: 'photo', label: 'Profile Photograph', available: true, status_text: 'Available' },
    {
      key: 'publications',
      label: 'Publications',
      available: true,
      count: 12,
      status_text: '12 record(s)',
    },
    {
      key: 'projects',
      label: 'Research Projects & Grants',
      available: false,
      count: 0,
      status_text: '0 record(s)',
      guidance: 'Record sponsored research projects or grants if applicable.',
    },
  ],
  missing_guidance: ['Record sponsored research projects or grants if applicable.'],
};

describe('SHODHSETU Generate Academic CV Workflow', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    if (!URL.createObjectURL) {
      URL.createObjectURL = vi.fn(() => 'blob:mock-cv-url');
    } else {
      vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:mock-cv-url');
    }
    if (!URL.revokeObjectURL) {
      URL.revokeObjectURL = vi.fn();
    } else {
      vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {});
    }
  });

  it('generates CV, shows completeness & preview, and confirms before replacing existing CV', async () => {
    vi.spyOn(anveshanService, 'getSupervisorCvCompleteness').mockResolvedValue(sampleCompleteness);
    vi.spyOn(anveshanService, 'fetchSupervisorGeneratedCvBlob').mockResolvedValue(
      new Blob(['%PDF-1.4 mock'], { type: 'application/pdf' }),
    );
    const updatedDoc: SupervisorDocument = {
      ...sampleExistingCv,
      latest_version_id: 'ver-cv-2',
      current_approved_version_id: 'ver-cv-2',
      current_approved_version: {
        ...sampleExistingCv.current_approved_version!,
        id: 'ver-cv-2',
        version_number: 2,
        original_filename: 'prof-rajesh-sharma-academic-cv.pdf',
      },
    };
    const publishSpy = vi
      .spyOn(anveshanService, 'publishSupervisorGeneratedCv')
      .mockResolvedValue(updatedDoc);
    const onCvPublished = vi.fn();

    render(
      <GenerateAcademicCvPanel existingCv={sampleExistingCv} onCvPublished={onCvPublished} />,
    );

    fireEvent.click(screen.getByRole('button', { name: /Generate Academic CV/i }));

    await waitFor(() => {
      expect(screen.getByText(/80% Complete \(8\/10 sections\)/i)).toBeInTheDocument();
    });

    expect(screen.getByText(/06 December 2026/i)).toBeInTheDocument();
    expect(screen.getByText(/Record sponsored research projects or grants/i)).toBeInTheDocument();
    expect(screen.getByTestId('mock-pdf-viewer')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Download PDF/i })).toBeInTheDocument();

    // Clicking Publish / Replace opens confirmation dialog first
    fireEvent.click(screen.getByRole('button', { name: /Publish \/ Replace Current CV/i }));
    expect(screen.getByRole('dialog', { name: /Confirm Replace Current Academic CV/i })).toBeInTheDocument();
    expect(publishSpy).not.toHaveBeenCalled();

    // Confirming publishes and notifies parent
    fireEvent.click(screen.getByRole('button', { name: /Confirm & Replace Public CV/i }));
    await waitFor(() => {
      expect(publishSpy).toHaveBeenCalledTimes(1);
      expect(onCvPublished).toHaveBeenCalledWith(updatedDoc);
    });
  });
});
