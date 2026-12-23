import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AppIcon, Badge, Button, Card, EmptyState, PageContainer } from '@vyasa/ui';
import { useAuth } from '../../../context/AuthContext';
import { anveshanService } from '../services/anveshanService';
import {
  BulkImportBatchDetail,
  BulkImportBatchSummary,
  BulkImportEntityType,
  BulkImportExecutionResponse,
  BulkImportPreviewResponse,
  BulkImportRowPreview,
  BulkRowValidationStatus,
} from '../types/bulkImport';

const MAX_CLIENT_BYTES = 5 * 1024 * 1024;

interface EntityOption {
  type: BulkImportEntityType;
  title: string;
  subtitle: string;
  orderHint: string;
}

const ENTITY_OPTIONS: EntityOption[] = [
  {
    type: 'RESEARCH_CENTRE',
    title: 'Import Research Centres',
    subtitle: 'University departments, affiliated college centres, and research units.',
    orderHint: 'Step 1 (Recommended first)',
  },
  {
    type: 'SUPERVISOR',
    title: 'Import Supervisors / Faculty',
    subtitle: 'Ph.D. supervisors and faculty researchers with optional centre/subject links.',
    orderHint: 'Step 2',
  },
  {
    type: 'RESEARCH_SCHOLAR',
    title: 'Import Research Scholars',
    subtitle: 'Doctoral scholars with optional supervisor and research centre assignments.',
    orderHint: 'Step 3',
  },
];

const STATUS_BADGE_VARIANT: Record<
  BulkRowValidationStatus,
  'success' | 'warning' | 'danger' | 'info' | 'neutral'
> = {
  VALID: 'success',
  WARNING: 'warning',
  INVALID: 'danger',
  DUPLICATE: 'info',
  REVIEW_REQUIRED: 'warning',
};

function triggerBlobDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export const AnveshanBulkImportPage: React.FC = () => {
  const auth = useAuth();
  const authorityRole = (auth.user?.authority_role || '').toUpperCase();
  const isManager =
    !auth.isSuperAdmin &&
    (authorityRole === 'MANAGER' ||
      Boolean((auth as unknown as { isManager?: boolean }).isManager));

  const [selectedEntity, setSelectedEntity] =
    useState<BulkImportEntityType>('RESEARCH_CENTRE');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [statusFilter, setStatusFilter] = useState<'ALL' | BulkRowValidationStatus>('ALL');
  const [approveWarnings, setApproveWarnings] = useState(false);
  const [explicitConfirm, setExplicitConfirm] = useState(false);

  const [preview, setPreview] = useState<BulkImportPreviewResponse | null>(null);
  const [execution, setExecution] = useState<BulkImportExecutionResponse | null>(null);
  const [history, setHistory] = useState<BulkImportBatchSummary[]>([]);
  const [selectedBatchDetail, setSelectedBatchDetail] =
    useState<BulkImportBatchDetail | null>(null);

  const [uploading, setUploading] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [downloadingKey, setDownloadingKey] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadHistory = useCallback(async () => {
    if (!isManager) return;
    setLoadingHistory(true);
    try {
      const res = await anveshanService.listBulkImportBatches({ page: 1, page_size: 20 });
      setHistory(res.items);
    } catch {
      // non-fatal
    } finally {
      setLoadingHistory(false);
    }
  }, [isManager]);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  const handleSelectEntity = (type: BulkImportEntityType) => {
    setSelectedEntity(type);
    setSelectedFile(null);
    setPreview(null);
    setExecution(null);
    setStatusFilter('ALL');
    setApproveWarnings(false);
    setExplicitConfirm(false);
    setErrorMsg(null);
    setSuccessMsg(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const handleDownloadTemplate = async (
    entityType: BulkImportEntityType,
    fmt: 'xlsx' | 'json'
  ) => {
    const key = `${entityType}-${fmt}`;
    setDownloadingKey(key);
    setErrorMsg(null);
    try {
      const blob = await anveshanService.downloadBulkImportTemplate(entityType, fmt);
      const ext = fmt === 'json' ? 'json' : 'xlsx';
      triggerBlobDownload(
        blob,
        `shodhsetu_${entityType.toLowerCase()}_template.${ext}`
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to download template.');
    } finally {
      setDownloadingKey(null);
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setErrorMsg(null);
    setSuccessMsg(null);
    const file = e.target.files?.[0] || null;
    if (!file) {
      setSelectedFile(null);
      return;
    }
    const lower = file.name.toLowerCase();
    if (!lower.endsWith('.xlsx') && !lower.endsWith('.json')) {
      setErrorMsg('Only Excel (.xlsx) and JSON (.json) files are supported.');
      setSelectedFile(null);
      return;
    }
    if (file.size > MAX_CLIENT_BYTES) {
      setErrorMsg('File exceeds the 5 MB maximum upload limit.');
      setSelectedFile(null);
      return;
    }
    setSelectedFile(file);
  };

  const handleUploadPreview = async () => {
    if (!selectedFile) {
      setErrorMsg('Please select an Excel (.xlsx) or JSON (.json) file to upload.');
      return;
    }
    setUploading(true);
    setErrorMsg(null);
    setSuccessMsg(null);
    setExecution(null);
    setExplicitConfirm(false);
    try {
      const res = await anveshanService.previewBulkImport(selectedEntity, selectedFile);
      setPreview(res);
      setStatusFilter('ALL');
      setSuccessMsg(
        `Preview ready (${res.batch_number}): ${res.total_rows} row(s) parsed.`
      );
      void loadHistory();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to parse and preview file.');
    } finally {
      setUploading(false);
    }
  };

  const handleConfirmImport = async () => {
    if (!preview) return;
    if (!explicitConfirm) {
      setErrorMsg('Please confirm the import summary checkbox before executing.');
      return;
    }
    setConfirming(true);
    setErrorMsg(null);
    setSuccessMsg(null);
    try {
      const res = await anveshanService.confirmBulkImport(
        preview.batch_id,
        approveWarnings
      );
      setExecution(res);
      setSuccessMsg(
        `Import ${res.batch_number} completed: ${res.created_count} created, ${res.reused_count} reused, ${res.skipped_rows} skipped, ${res.failed_rows} failed.`
      );
      void loadHistory();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Bulk import execution failed.');
    } finally {
      setConfirming(false);
    }
  };

  const handleDownloadErrorReport = async (batchId: string, batchNumber: string) => {
    setDownloadingKey(`report-${batchId}`);
    setErrorMsg(null);
    try {
      const blob = await anveshanService.downloadBulkImportErrorReport(batchId);
      triggerBlobDownload(blob, `${batchNumber}_validation_report.xlsx`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to download report.');
    } finally {
      setDownloadingKey(null);
    }
  };

  const handleViewBatchDetail = async (batchId: string) => {
    setErrorMsg(null);
    try {
      const detail = await anveshanService.getBulkImportBatchDetail(batchId);
      setSelectedBatchDetail(detail);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to load batch details.');
    }
  };

  const activeRows: BulkImportRowPreview[] = useMemo(() => {
    const base = execution?.rows || preview?.rows || [];
    if (statusFilter === 'ALL') return base;
    return base.filter((r) => r.validation_status === statusFilter);
  }, [execution, preview, statusFilter]);

  if (!isManager) {
    return (
      <PageContainer>
        <Card>
          <EmptyState
            title="SHODHSETU Manager Access Required"
            description="Bulk Entry & Import is restricted to authorized SHODHSETU Research Managers."
          />
        </Card>
      </PageContainer>
    );
  }

  return (
    <PageContainer>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'flex-start',
            flexWrap: 'wrap',
            gap: '1rem',
          }}
        >
          <div>
            <h1 style={{ margin: 0, fontSize: '1.5rem', color: '#0f2b48' }}>
              SHODHSETU Bulk Entry &amp; Import
            </h1>
            <p style={{ margin: '0.25rem 0 0', color: '#475569', fontSize: '0.92rem' }}>
              Upload Excel (.xlsx) or JSON (.json) files to validate, preview, and import
              Research Centres, Supervisors, and Research Scholars.
            </p>
          </div>
          <Badge variant="info">Manager Only</Badge>
        </div>

        {errorMsg && (
          <div
            role="alert"
            style={{
              padding: '0.75rem 1rem',
              borderRadius: '8px',
              background: '#fef2f2',
              border: '1px solid #fecaca',
              color: '#991b1b',
            }}
          >
            {errorMsg}
          </div>
        )}

        {successMsg && (
          <div
            role="status"
            style={{
              padding: '0.75rem 1rem',
              borderRadius: '8px',
              background: '#f0fdf4',
              border: '1px solid #bbf7d0',
              color: '#166534',
            }}
          >
            {successMsg}
          </div>
        )}

        {/* Entity Selector Cards */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))',
            gap: '1rem',
          }}
        >
          {ENTITY_OPTIONS.map((opt) => {
            const isSelected = selectedEntity === opt.type;
            return (
              <Card key={opt.type}>
                <div
                  style={{
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '0.65rem',
                    borderLeft: isSelected ? '4px solid #0f2b48' : '4px solid transparent',
                    paddingLeft: '0.65rem',
                  }}
                >
                  <div
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                    }}
                  >
                    <strong style={{ color: '#0f2b48', fontSize: '1rem' }}>
                      {opt.title}
                    </strong>
                    <Badge variant={isSelected ? 'info' : 'neutral'} size="sm">
                      {opt.orderHint}
                    </Badge>
                  </div>
                  <p style={{ margin: 0, fontSize: '0.84rem', color: '#475569' }}>
                    {opt.subtitle}
                  </p>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
                    <Button
                      size="sm"
                      variant={isSelected ? 'primary' : 'outline'}
                      onClick={() => handleSelectEntity(opt.type)}
                    >
                      {isSelected ? 'Selected' : 'Select'}
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      isLoading={downloadingKey === `${opt.type}-xlsx`}
                      onClick={() => handleDownloadTemplate(opt.type, 'xlsx')}
                    >
                      <AppIcon name="file-text" size={14} /> Excel Template
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      isLoading={downloadingKey === `${opt.type}-json`}
                      onClick={() => handleDownloadTemplate(opt.type, 'json')}
                    >
                      <AppIcon name="file-text" size={14} /> JSON Sample
                    </Button>
                  </div>
                </div>
              </Card>
            );
          })}
        </div>

        {/* Upload & Parse Card */}
        <Card>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
            <h2 style={{ margin: 0, fontSize: '1.1rem', color: '#0f2b48' }}>
              Upload File —{' '}
              {ENTITY_OPTIONS.find((o) => o.type === selectedEntity)?.title}
            </h2>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                flexWrap: 'wrap',
                gap: '0.75rem',
              }}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".xlsx,.json"
                aria-label="Upload Excel or JSON file"
                onChange={handleFileChange}
              />
              <Button
                variant="primary"
                isLoading={uploading}
                disabled={!selectedFile || uploading}
                onClick={handleUploadPreview}
              >
                Upload &amp; Preview
              </Button>
              {selectedFile && (
                <span style={{ fontSize: '0.84rem', color: '#475569' }}>
                  Selected: <strong>{selectedFile.name}</strong> (
                  {(selectedFile.size / 1024).toFixed(1)} KB)
                </span>
              )}
            </div>
          </div>
        </Card>

        {/* Preview & Confirmation Card */}
        {preview && (
          <Card>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  flexWrap: 'wrap',
                  gap: '0.75rem',
                }}
              >
                <div>
                  <h2 style={{ margin: 0, fontSize: '1.1rem', color: '#0f2b48' }}>
                    Validation Preview ({preview.batch_number})
                  </h2>
                  <p style={{ margin: '0.2rem 0 0', fontSize: '0.84rem', color: '#475569' }}>
                    Total: {preview.total_rows} • Valid: {preview.valid_rows} • Warnings:{' '}
                    {preview.warning_rows} • Invalid: {preview.invalid_rows} • Duplicates:{' '}
                    {preview.duplicate_rows} • Review Required:{' '}
                    {preview.review_required_rows}
                  </p>
                  <p style={{ margin: '0.15rem 0 0', fontSize: '0.84rem', color: '#0f2b48' }}>
                    Proposed: <strong>{preview.to_create_count}</strong> to create,{' '}
                    <strong>{preview.to_reuse_count}</strong> existing records to reuse.
                  </p>
                </div>
                <Button
                  size="sm"
                  variant="outline"
                  isLoading={downloadingKey === `report-${preview.batch_id}`}
                  onClick={() =>
                    handleDownloadErrorReport(preview.batch_id, preview.batch_number)
                  }
                >
                  <AppIcon name="file-text" size={14} /> Download Validation Report (.xlsx)
                </Button>
              </div>

              {/* Status Filter Pills */}
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
                {(
                  [
                    'ALL',
                    'VALID',
                    'WARNING',
                    'INVALID',
                    'DUPLICATE',
                    'REVIEW_REQUIRED',
                  ] as const
                ).map((st) => (
                  <Button
                    key={st}
                    size="sm"
                    variant={statusFilter === st ? 'primary' : 'outline'}
                    onClick={() => setStatusFilter(st)}
                  >
                    {st}
                  </Button>
                ))}
              </div>

              {/* Preview Table */}
              <div style={{ overflowX: 'auto' }}>
                <table
                  style={{
                    width: '100%',
                    borderCollapse: 'collapse',
                    fontSize: '0.85rem',
                  }}
                >
                  <thead>
                    <tr style={{ background: '#f8fafc', textAlign: 'left' }}>
                      <th style={{ padding: '0.5rem', borderBottom: '1px solid #e2e8f0' }}>
                        Row #
                      </th>
                      <th style={{ padding: '0.5rem', borderBottom: '1px solid #e2e8f0' }}>
                        Entity Name
                      </th>
                      <th style={{ padding: '0.5rem', borderBottom: '1px solid #e2e8f0' }}>
                        Identifier
                      </th>
                      <th style={{ padding: '0.5rem', borderBottom: '1px solid #e2e8f0' }}>
                        Subjects
                      </th>
                      <th style={{ padding: '0.5rem', borderBottom: '1px solid #e2e8f0' }}>
                        Status
                      </th>
                      <th style={{ padding: '0.5rem', borderBottom: '1px solid #e2e8f0' }}>
                        Proposed Action
                      </th>
                      <th style={{ padding: '0.5rem', borderBottom: '1px solid #e2e8f0' }}>
                        Errors / Warnings / Match Info
                      </th>
                      {execution && (
                        <th style={{ padding: '0.5rem', borderBottom: '1px solid #e2e8f0' }}>
                          Result
                        </th>
                      )}
                    </tr>
                  </thead>
                  <tbody>
                    {activeRows.map((row) => (
                      <tr key={row.row_number}>
                        <td style={{ padding: '0.5rem', borderBottom: '1px solid #f1f5f9' }}>
                          {row.row_number}
                        </td>
                        <td style={{ padding: '0.5rem', borderBottom: '1px solid #f1f5f9' }}>
                          {row.entity_name || '—'}
                        </td>
                        <td style={{ padding: '0.5rem', borderBottom: '1px solid #f1f5f9' }}>
                          {row.primary_identifier || '—'}
                        </td>
                        <td style={{ padding: '0.5rem', borderBottom: '1px solid #f1f5f9' }}>
                          {row.subject_names && row.subject_names.length > 0 ? (
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                              <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.75rem', color: '#475569' }}>
                                <span>
                                  {row.subject_count ?? row.subject_names.length} subject
                                  {(row.subject_count ?? row.subject_names.length) === 1 ? '' : 's'}
                                </span>
                                {row.subject_mode && row.subject_mode !== 'CREATE' && (
                                  <Badge variant="neutral" size="sm">
                                    {row.subject_mode}
                                  </Badge>
                                )}
                              </div>
                              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.25rem' }}>
                                {row.subject_names.map((sn) => {
                                  const isPrimary = sn === row.primary_subject_name;
                                  return (
                                    <Badge
                                      key={sn}
                                      variant={isPrimary ? 'primary' : 'neutral'}
                                      size="sm"
                                    >
                                      {sn}
                                      {isPrimary ? ' (Primary)' : ''}
                                    </Badge>
                                  );
                                })}
                              </div>
                            </div>
                          ) : (
                            '—'
                          )}
                        </td>
                        <td style={{ padding: '0.5rem', borderBottom: '1px solid #f1f5f9' }}>
                          <Badge
                            variant={STATUS_BADGE_VARIANT[row.validation_status]}
                            size="sm"
                          >
                            {row.validation_status}
                          </Badge>
                        </td>
                        <td style={{ padding: '0.5rem', borderBottom: '1px solid #f1f5f9' }}>
                          {row.proposed_action}
                        </td>
                        <td style={{ padding: '0.5rem', borderBottom: '1px solid #f1f5f9' }}>
                          {row.errors.length > 0 && (
                            <div style={{ color: '#991b1b' }}>
                              {row.errors.join('; ')}
                            </div>
                          )}
                          {row.warnings.length > 0 && (
                            <div style={{ color: '#92400e' }}>
                              {row.warnings.join('; ')}
                            </div>
                          )}
                          {row.duplicate_match && (
                            <div style={{ color: '#1e40af' }}>
                              {String(row.duplicate_match.reason || '')}
                            </div>
                          )}
                        </td>
                        {execution && (
                          <td style={{ padding: '0.5rem', borderBottom: '1px solid #f1f5f9' }}>
                            <Badge variant="neutral" size="sm">
                              {row.result_status}
                            </Badge>
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Confirmation Controls */}
              {!execution && (
                <div
                  style={{
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '0.65rem',
                    padding: '0.85rem',
                    background: '#f8fafc',
                    borderRadius: '8px',
                    border: '1px solid #e2e8f0',
                  }}
                >
                  {preview.warning_rows > 0 && (
                    <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                      <input
                        type="checkbox"
                        checked={approveWarnings}
                        onChange={(e) => setApproveWarnings(e.target.checked)}
                      />
                      <span>
                        Approve and import {preview.warning_rows} warning row(s)
                      </span>
                    </label>
                  )}
                  <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <input
                      type="checkbox"
                      checked={explicitConfirm}
                      onChange={(e) => setExplicitConfirm(e.target.checked)}
                    />
                    <span>
                      I confirm executing this bulk import (invalid and ambiguous
                      review-required rows will be skipped; no login accounts will be
                      created).
                    </span>
                  </label>
                  <div>
                    <Button
                      variant="primary"
                      isLoading={confirming}
                      disabled={!explicitConfirm || confirming}
                      onClick={handleConfirmImport}
                    >
                      Confirm Import
                    </Button>
                  </div>
                </div>
              )}
            </div>
          </Card>
        )}

        {/* Import History Card */}
        <Card>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
              }}
            >
              <h2 style={{ margin: 0, fontSize: '1.1rem', color: '#0f2b48' }}>
                Import History
              </h2>
              <Button size="sm" variant="outline" onClick={() => void loadHistory()}>
                Refresh
              </Button>
            </div>
            {loadingHistory ? (
              <p style={{ color: '#475569', fontSize: '0.85rem' }}>Loading history...</p>
            ) : history.length === 0 ? (
              <EmptyState
                title="No Bulk Import Batches Yet"
                description="Uploaded previews and completed imports will appear here."
              />
            ) : (
              <div style={{ overflowX: 'auto' }}>
                <table
                  style={{
                    width: '100%',
                    borderCollapse: 'collapse',
                    fontSize: '0.85rem',
                  }}
                >
                  <thead>
                    <tr style={{ background: '#f8fafc', textAlign: 'left' }}>
                      <th style={{ padding: '0.5rem', borderBottom: '1px solid #e2e8f0' }}>
                        Batch #
                      </th>
                      <th style={{ padding: '0.5rem', borderBottom: '1px solid #e2e8f0' }}>
                        Entity
                      </th>
                      <th style={{ padding: '0.5rem', borderBottom: '1px solid #e2e8f0' }}>
                        Filename
                      </th>
                      <th style={{ padding: '0.5rem', borderBottom: '1px solid #e2e8f0' }}>
                        Uploaded By
                      </th>
                      <th style={{ padding: '0.5rem', borderBottom: '1px solid #e2e8f0' }}>
                        Status
                      </th>
                      <th style={{ padding: '0.5rem', borderBottom: '1px solid #e2e8f0' }}>
                        Counts (Total / OK / Fail / Skip)
                      </th>
                      <th style={{ padding: '0.5rem', borderBottom: '1px solid #e2e8f0' }}>
                        Actions
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {history.map((b) => (
                      <tr key={b.id}>
                        <td style={{ padding: '0.5rem', borderBottom: '1px solid #f1f5f9' }}>
                          {b.batch_number}
                        </td>
                        <td style={{ padding: '0.5rem', borderBottom: '1px solid #f1f5f9' }}>
                          {b.entity_type}
                        </td>
                        <td style={{ padding: '0.5rem', borderBottom: '1px solid #f1f5f9' }}>
                          {b.uploaded_filename}
                        </td>
                        <td style={{ padding: '0.5rem', borderBottom: '1px solid #f1f5f9' }}>
                          {b.uploaded_by_name}
                        </td>
                        <td style={{ padding: '0.5rem', borderBottom: '1px solid #f1f5f9' }}>
                          <Badge variant="info" size="sm">
                            {b.status}
                          </Badge>
                        </td>
                        <td style={{ padding: '0.5rem', borderBottom: '1px solid #f1f5f9' }}>
                          {b.total_rows} / {b.successful_rows} / {b.failed_rows} /{' '}
                          {b.skipped_rows}
                        </td>
                        <td style={{ padding: '0.5rem', borderBottom: '1px solid #f1f5f9' }}>
                          <div style={{ display: 'flex', gap: '0.4rem' }}>
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => void handleViewBatchDetail(b.id)}
                            >
                              Details
                            </Button>
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() =>
                                void handleDownloadErrorReport(b.id, b.batch_number)
                              }
                            >
                              Report
                            </Button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {selectedBatchDetail && (
              <div
                style={{
                  marginTop: '0.75rem',
                  padding: '0.85rem',
                  background: '#f8fafc',
                  borderRadius: '8px',
                  border: '1px solid #e2e8f0',
                }}
              >
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    marginBottom: '0.5rem',
                  }}
                >
                  <strong>
                    Batch {selectedBatchDetail.batch_number} — Row Audit (
                    {selectedBatchDetail.rows.length} rows)
                  </strong>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setSelectedBatchDetail(null)}
                  >
                    Close
                  </Button>
                </div>
                <div style={{ maxHeight: '260px', overflowY: 'auto', fontSize: '0.82rem' }}>
                  {selectedBatchDetail.rows.map((r) => (
                    <div
                      key={r.row_number}
                      style={{
                        padding: '0.35rem 0',
                        borderBottom: '1px solid #e2e8f0',
                      }}
                    >
                      Row {r.row_number}: <strong>{r.entity_name || '—'}</strong> •{' '}
                      {r.validation_status} → {r.result_status}
                      {r.created_entity_id ? ` • ID: ${r.created_entity_id}` : ''}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </Card>
      </div>
    </PageContainer>
  );
};
