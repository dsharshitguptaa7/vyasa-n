import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MultiSubjectSelector } from '../components/MultiSubjectSelector';
import { AnveshanBulkImportPage } from '../pages/AnveshanBulkImportPage';
import { anveshanService } from '../services/anveshanService';

vi.mock('../../../context/AuthContext', () => ({
  useAuth: () => ({
    user: { id: 'mgr-1', authority_role: 'MANAGER', roles: ['nivaran_manager'] },
    isSuperAdmin: false,
    isManager: true,
  }),
}));

const SUBJECTS = [
  { id: 's-1', name: 'Computer Science' },
  { id: 's-2', name: 'Mathematics' },
  { id: 's-3', name: 'Physics' },
];

describe('MultiSubjectSelector', () => {
  it('supports searching, multi-selecting, setting primary, and removing chips without duplicates', () => {
    const onChange = vi.fn();
    render(
      <MultiSubjectSelector
        subjects={SUBJECTS}
        selectedIds={['s-1']}
        primaryId="s-1"
        onChange={onChange}
      />
    );

    // Search filters visible options
    fireEvent.change(screen.getByPlaceholderText(/search subjects/i), {
      target: { value: 'math' },
    });
    expect(screen.getByText('Mathematics')).toBeInTheDocument();
    expect(screen.queryByText('Physics')).not.toBeInTheDocument();

    // Selecting Mathematics adds it while preserving primary s-1
    fireEvent.click(screen.getByLabelText('Mathematics'));
    expect(onChange).toHaveBeenCalledWith(['s-1', 's-2'], 's-1');
  });

  it('allows switching primary subject and removing subjects', () => {
    const onChange = vi.fn();
    render(
      <MultiSubjectSelector
        subjects={SUBJECTS}
        selectedIds={['s-1', 's-2']}
        primaryId="s-1"
        onChange={onChange}
      />
    );

    fireEvent.click(screen.getByTitle('Set as primary subject'));
    expect(onChange).toHaveBeenCalledWith(['s-1', 's-2'], 's-2');

    fireEvent.click(screen.getByLabelText('Remove Computer Science'));
    expect(onChange).toHaveBeenCalledWith(['s-2'], '');
  });
});

describe('AnveshanBulkImportPage multi-subject preview', () => {
  it('renders all assigned subjects, count, mode, and primary badge in preview table', async () => {
    vi.spyOn(anveshanService, 'listBulkImportBatches').mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 20,
      total_pages: 1,
    });
    vi.spyOn(anveshanService, 'previewBulkImport').mockResolvedValue({
      batch_id: 'b-1',
      batch_number: 'SHODH-IMP-1',
      entity_type: 'SUPERVISOR',
      uploaded_filename: 'sups.json',
      file_format: 'JSON',
      status: 'PREVIEWED',
      total_rows: 1,
      valid_rows: 1,
      warning_rows: 0,
      invalid_rows: 0,
      duplicate_rows: 0,
      review_required_rows: 0,
      to_create_count: 1,
      to_reuse_count: 0,
      created_at: new Date().toISOString(),
      rows: [
        {
          row_number: 1,
          entity_name: 'Dr. Amit Sharma',
          primary_identifier: 'EMP101',
          validation_status: 'VALID',
          result_status: 'PENDING',
          proposed_action: 'UPDATE_SUBJECTS',
          errors: [],
          warnings: [],
          duplicate_match: null,
          subject_names: ['Mathematics', 'Physics', 'Computer Science'],
          primary_subject_name: 'Mathematics',
          subject_count: 3,
          subject_mode: 'ADD',
          created_entity_id: 'sup-1',
          canonical_researcher_id: 'sup-1',
        },
      ],
    });

    render(<AnveshanBulkImportPage />);
    const fileInput = screen.getByLabelText('Upload Excel or JSON file');
    const file = new File(['{}'], 'sups.json', { type: 'application/json' });
    fireEvent.change(fileInput, { target: { files: [file] } });
    fireEvent.click(screen.getByRole('button', { name: /upload & preview/i }));

    expect(await screen.findByText('3 subjects')).toBeInTheDocument();
    expect(screen.getByText('ADD')).toBeInTheDocument();
    expect(screen.getByText(/Mathematics \(Primary\)/)).toBeInTheDocument();
    expect(screen.getByText('Physics')).toBeInTheDocument();
    expect(screen.getByText('Computer Science')).toBeInTheDocument();
  });
});
