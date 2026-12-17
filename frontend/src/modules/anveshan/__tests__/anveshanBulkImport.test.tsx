import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { AnveshanBulkImportPage } from '../pages/AnveshanBulkImportPage';
import { anveshanService } from '../services/anveshanService';

const mockUseAuth = vi.fn();
vi.mock('../../../context/AuthContext', () => ({
  useAuth: () => mockUseAuth(),
}));

describe('AnveshanBulkImportPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUseAuth.mockReturnValue({
      user: { id: 'u1', authority_role: 'MANAGER', roles: ['nivaran_manager'] },
      isSuperAdmin: false,
      isManager: true,
    });
    vi.spyOn(anveshanService, 'listBulkImportBatches').mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 20,
      total_pages: 1,
    });
  });

  it('restricts access to SHODHSETU Managers', () => {
    mockUseAuth.mockReturnValue({
      user: { id: 'u2', authority_role: 'DEAN', roles: ['nivaran_dean'] },
      isSuperAdmin: false,
      isManager: false,
    });
    render(
      <MemoryRouter>
        <AnveshanBulkImportPage />
      </MemoryRouter>
    );
    expect(screen.getByText(/SHODHSETU Manager Access Required/i)).toBeInTheDocument();
  });

  it('downloads templates, previews upload, filters rows, and confirms import', async () => {
    const mockBlob = new Blob(['test'], { type: 'application/json' });
    const dlSpy = vi
      .spyOn(anveshanService, 'downloadBulkImportTemplate')
      .mockResolvedValue(mockBlob);
    const errSpy = vi
      .spyOn(anveshanService, 'downloadBulkImportErrorReport')
      .mockResolvedValue(mockBlob);
    const prevSpy = vi.spyOn(anveshanService, 'previewBulkImport').mockResolvedValue({
      batch_id: 'b-1',
      batch_number: 'SHODH-IMP-001',
      entity_type: 'RESEARCH_CENTRE',
      uploaded_filename: 'centres.json',
      file_format: 'JSON',
      status: 'PREVIEWED',
      total_rows: 2,
      valid_rows: 1,
      warning_rows: 0,
      invalid_rows: 1,
      duplicate_rows: 0,
      review_required_rows: 0,
      to_create_count: 1,
      to_reuse_count: 0,
      created_at: '2026-12-15T00:00:00Z',
      rows: [
        {
          row_number: 1,
          entity_name: 'School of AI',
          primary_identifier: 'RC-AI',
          validation_status: 'VALID',
          result_status: 'PENDING',
          proposed_action: 'CREATE',
          errors: [],
          warnings: [],
          duplicate_match: null,
          created_entity_id: null,
          canonical_researcher_id: null,
        },
        {
          row_number: 2,
          entity_name: 'A',
          primary_identifier: 'RC-BAD',
          validation_status: 'INVALID',
          result_status: 'PENDING',
          proposed_action: 'SKIP',
          errors: ['name too short'],
          warnings: [],
          duplicate_match: null,
          created_entity_id: null,
          canonical_researcher_id: null,
        },
      ],
    });
    const confirmSpy = vi.spyOn(anveshanService, 'confirmBulkImport').mockResolvedValue({
      batch_id: 'b-1',
      batch_number: 'SHODH-IMP-001',
      entity_type: 'RESEARCH_CENTRE',
      uploaded_filename: 'centres.json',
      status: 'COMPLETED',
      total_rows: 2,
      successful_rows: 1,
      failed_rows: 0,
      skipped_rows: 1,
      created_count: 1,
      reused_count: 0,
      approve_warnings: false,
      executed_at: '2026-12-15T00:01:00Z',
      rows: [
        {
          row_number: 1,
          entity_name: 'School of AI',
          primary_identifier: 'RC-AI',
          validation_status: 'VALID',
          result_status: 'CREATED',
          proposed_action: 'CREATE',
          errors: [],
          warnings: [],
          duplicate_match: null,
          created_entity_id: 'c-1',
          canonical_researcher_id: null,
        },
        {
          row_number: 2,
          entity_name: 'A',
          primary_identifier: 'RC-BAD',
          validation_status: 'INVALID',
          result_status: 'SKIPPED',
          proposed_action: 'SKIP',
          errors: ['name too short'],
          warnings: [],
          duplicate_match: null,
          created_entity_id: null,
          canonical_researcher_id: null,
        },
      ],
    });

    const origCreateObjectURL = URL.createObjectURL;
    const origRevokeObjectURL = URL.revokeObjectURL;
    URL.createObjectURL = vi.fn(() => 'blob:mock');
    URL.revokeObjectURL = vi.fn();

    try {
      render(
        <MemoryRouter>
          <AnveshanBulkImportPage />
        </MemoryRouter>
      );

      // Template download
      const jsonButtons = screen.getAllByRole('button', { name: /JSON Sample/i });
      fireEvent.click(jsonButtons[0]);
      await waitFor(() =>
        expect(dlSpy).toHaveBeenCalledWith('RESEARCH_CENTRE', 'json')
      );

      // Invalid file extension
      const fileInput = screen.getByLabelText(/Upload Excel or JSON file/i);
      const badFile = new File(['bad'], 'bad.txt', { type: 'text/plain' });
      fireEvent.change(fileInput, { target: { files: [badFile] } });
      expect(
        screen.getByText(/Only Excel \(\.xlsx\) and JSON \(\.json\) files are supported/i)
      ).toBeInTheDocument();

      // Valid JSON upload & preview
      const validFile = new File(['{"records":[]}'], 'centres.json', {
        type: 'application/json',
      });
      fireEvent.change(fileInput, { target: { files: [validFile] } });
      fireEvent.click(screen.getByRole('button', { name: /Upload & Preview/i }));

      await waitFor(() => expect(prevSpy).toHaveBeenCalled());
      expect(screen.getByText('School of AI')).toBeInTheDocument();
      expect(screen.getByText('name too short')).toBeInTheDocument();

      // Filter to INVALID
      fireEvent.click(screen.getByRole('button', { name: 'INVALID' }));
      expect(screen.queryByText('School of AI')).not.toBeInTheDocument();
      expect(screen.getByText('name too short')).toBeInTheDocument();
      fireEvent.click(screen.getByRole('button', { name: 'ALL' }));

      // Download validation report
      fireEvent.click(
        screen.getByRole('button', { name: /Download Validation Report/i })
      );
      await waitFor(() => expect(errSpy).toHaveBeenCalledWith('b-1'));

      // Confirm import
      const confirmCheckbox = screen.getByRole('checkbox', {
        name: /I confirm executing this bulk import/i,
      });
      fireEvent.click(confirmCheckbox);
      fireEvent.click(screen.getByRole('button', { name: /Confirm Import/i }));

      await waitFor(() => expect(confirmSpy).toHaveBeenCalledWith('b-1', false));
      expect(screen.getByText(/1 created, 0 reused, 1 skipped, 0 failed/i)).toBeInTheDocument();
    } finally {
      URL.createObjectURL = origCreateObjectURL;
      URL.revokeObjectURL = origRevokeObjectURL;
    }
  });
});
