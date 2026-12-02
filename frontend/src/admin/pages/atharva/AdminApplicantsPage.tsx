import React, { useState, useEffect, useCallback } from 'react';
import { Badge, Button, LoadingState, EmptyState, Select, AppIcon } from '@vyasa/ui';
import { useNavigate } from 'react-router-dom';
import { AdminLayout } from '../../components/AdminLayout';
import { atharvaAdminService } from '../../services/atharvaAdminService';
import {
  ApplicantDirectoryItem,
  ApplicantStatusSummary,
} from '../../../modules/atharva-veda/nivaran/types/applicantDirectory';
import { ApplicantDirectoryTable } from '../../../modules/atharva-veda/nivaran/components/ApplicantDirectoryTable';
import {
  ApplicantAccountActionModals,
  ApplicantActionType,
  PendingApplicantAction,
} from '../../components/atharva/ApplicantAccountActionModals';

export const AdminApplicantsPage: React.FC = () => {
  const navigate = useNavigate();

  const [searchInput, setSearchInput] = useState('');
  const [appliedSearch, setAppliedSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(15);

  const [items, setItems] = useState<ApplicantDirectoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [summary, setSummary] = useState<ApplicantStatusSummary>({
    registered_applicants: 0,
    active_applicants: 0,
    suspended_applicants: 0,
    deleted_applicants: 0,
    total_applicants: 0,
  });

  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [feedbackMsg, setFeedbackMsg] = useState<string | null>(null);

  const [pendingAction, setPendingAction] = useState<PendingApplicantAction | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const fetchApplicants = useCallback(async () => {
    try {
      setLoading(true);
      setErrorMsg(null);
      const data = await atharvaAdminService.getApplicants({
        search: appliedSearch || undefined,
        status: statusFilter,
        page,
        pageSize,
      });
      setItems(data.items);
      setTotal(data.total);
      setTotalPages(Math.max(1, data.total_pages || 1));
      if (data.summary) {
        setSummary(data.summary);
      }
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to load applicants.');
    } finally {
      setLoading(false);
    }
  }, [appliedSearch, statusFilter, page, pageSize]);

  useEffect(() => {
    fetchApplicants();
  }, [fetchApplicants]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    setAppliedSearch(searchInput.trim());
  };

  const handleClear = () => {
    setSearchInput('');
    setAppliedSearch('');
    setStatusFilter('ALL');
    setPage(1);
  };

  const handleOpenAction = (type: ApplicantActionType, applicant: ApplicantDirectoryItem) => {
    setActionError(null);
    setPendingAction({ type, applicant });
  };

  const handleExecuteAction = async (
    type: ApplicantActionType,
    applicant: ApplicantDirectoryItem,
    reason: string
  ) => {
    try {
      setIsSubmitting(true);
      setActionError(null);
      setFeedbackMsg(null);

      if (type === 'suspend') {
        await atharvaAdminService.suspendApplicant(applicant.user_id, reason);
        setFeedbackMsg(`Applicant "${applicant.full_name}" has been suspended.`);
      } else if (type === 'reactivate') {
        await atharvaAdminService.reactivateApplicant(applicant.user_id, reason || undefined);
        setFeedbackMsg(`Applicant "${applicant.full_name}" has been reactivated.`);
      } else if (type === 'delete') {
        await atharvaAdminService.deleteApplicant(applicant.user_id, reason);
        setFeedbackMsg(`Applicant "${applicant.full_name}" has been deleted (archived).`);
      } else if (type === 'restore') {
        await atharvaAdminService.restoreApplicant(applicant.user_id, reason || undefined);
        setFeedbackMsg(`Applicant "${applicant.full_name}" has been restored to Active status.`);
      }

      setPendingAction(null);
      await fetchApplicants();
    } catch (err: unknown) {
      setActionError(err instanceof Error ? err.message : 'Administrative action failed.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AdminLayout activeTab="applicants">
      <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
        {/* Header Banner */}
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'flex-start',
            flexWrap: 'wrap',
            gap: '16px',
            padding: '20px 24px',
            backgroundColor: '#ffffff',
            borderRadius: '8px',
            border: '1px solid var(--vyasa-border, #e3dcd1)',
            boxShadow: 'var(--vyasa-shadow-sm)',
          }}
        >
          <div style={{ maxWidth: '760px' }}>
            <div
              style={{
                fontSize: '11px',
                fontWeight: 700,
                letterSpacing: '0.08em',
                textTransform: 'uppercase',
                color: 'var(--vyasa-gold, #b2811a)',
                marginBottom: '4px',
              }}
            >
              Atharva Veda (निवारण) &bull; Account Governance
            </div>
            <h2
              style={{
                margin: '0 0 6px',
                fontSize: '21px',
                fontWeight: 700,
                color: 'var(--vyasa-primary, #0f2b48)',
                fontFamily: 'var(--vyasa-font-scholarly, serif)',
              }}
            >
              Applicant Directory &amp; Account Management
            </h2>
            <p style={{ margin: 0, fontSize: '13px', color: '#4b5565', lineHeight: 1.55 }}>
              Inspect registered applicants, manage account suspension and archival lifecycle, and
              preserve grievance history with full audit logging.
            </p>
          </div>

          <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
            <Badge variant="success">Active Registered: {summary.registered_applicants}</Badge>
            <Badge variant="warning">Suspended: {summary.suspended_applicants}</Badge>
            <Badge variant="danger">Deleted: {summary.deleted_applicants}</Badge>
          </div>
        </div>

        {/* Summary KPI Strip */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
            gap: '14px',
          }}
        >
          <div
            style={{
              padding: '16px 18px',
              backgroundColor: '#ffffff',
              border: '1px solid var(--vyasa-border, #e3dcd1)',
              borderTop: '3px solid #0d766e',
              borderRadius: '8px',
            }}
          >
            <div style={{ fontSize: '11px', fontWeight: 700, color: '#64748b', textTransform: 'uppercase' }}>
              Active Registered Applicants
            </div>
            <div style={{ fontSize: '26px', fontWeight: 700, color: '#047857', marginTop: '4px' }}>
              {summary.registered_applicants}
            </div>
            <div style={{ fontSize: '11.5px', color: '#64748b' }}>
              Counted in public landing stats
            </div>
          </div>

          <div
            style={{
              padding: '16px 18px',
              backgroundColor: '#ffffff',
              border: '1px solid var(--vyasa-border, #e3dcd1)',
              borderTop: '3px solid #d97706',
              borderRadius: '8px',
            }}
          >
            <div style={{ fontSize: '11px', fontWeight: 700, color: '#64748b', textTransform: 'uppercase' }}>
              Suspended Accounts
            </div>
            <div style={{ fontSize: '26px', fontWeight: 700, color: '#b45309', marginTop: '4px' }}>
              {summary.suspended_applicants}
            </div>
            <div style={{ fontSize: '11.5px', color: '#64748b' }}>
              Excluded from public counts
            </div>
          </div>

          <div
            style={{
              padding: '16px 18px',
              backgroundColor: '#ffffff',
              border: '1px solid var(--vyasa-border, #e3dcd1)',
              borderTop: '3px solid #dc2626',
              borderRadius: '8px',
            }}
          >
            <div style={{ fontSize: '11px', fontWeight: 700, color: '#64748b', textTransform: 'uppercase' }}>
              Deleted / Archived
            </div>
            <div style={{ fontSize: '26px', fontWeight: 700, color: '#b91c1c', marginTop: '4px' }}>
              {summary.deleted_applicants}
            </div>
            <div style={{ fontSize: '11.5px', color: '#64748b' }}>
              Grievances &amp; identifiers preserved
            </div>
          </div>

          <div
            style={{
              padding: '16px 18px',
              backgroundColor: '#ffffff',
              border: '1px solid var(--vyasa-border, #e3dcd1)',
              borderTop: '3px solid #0f2b48',
              borderRadius: '8px',
            }}
          >
            <div style={{ fontSize: '11px', fontWeight: 700, color: '#64748b', textTransform: 'uppercase' }}>
              Total Records
            </div>
            <div style={{ fontSize: '26px', fontWeight: 700, color: '#0f2b48', marginTop: '4px' }}>
              {summary.total_applicants}
            </div>
            <div style={{ fontSize: '11.5px', color: '#64748b' }}>
              All applicant accounts
            </div>
          </div>
        </div>

        {/* Success / Error Feedback */}
        {feedbackMsg && (
          <div
            role="status"
            style={{
              padding: '12px 16px',
              backgroundColor: '#f0fdf4',
              border: '1px solid #bbf7d0',
              borderRadius: '6px',
              color: '#166534',
              fontSize: '13px',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              gap: '12px',
            }}
          >
            <span>{feedbackMsg}</span>
            <Button variant="ghost" size="sm" onClick={() => setFeedbackMsg(null)}>
              Dismiss
            </Button>
          </div>
        )}

        {errorMsg && (
          <div
            role="alert"
            style={{
              padding: '12px 16px',
              backgroundColor: '#fef2f2',
              border: '1px solid #fecaca',
              borderRadius: '6px',
              color: '#b91c1c',
              fontSize: '13px',
            }}
          >
            {errorMsg}
          </div>
        )}

        {/* Search & Filter Toolbar */}
        <div
          style={{
            display: 'flex',
            gap: '12px',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            backgroundColor: '#ffffff',
            padding: '14px 18px',
            borderRadius: '8px',
            border: '1px solid var(--vyasa-border, #e3dcd1)',
          }}
        >
          <form
            onSubmit={handleSearchSubmit}
            style={{ display: 'flex', gap: '8px', flex: '1 1 340px', flexWrap: 'wrap', alignItems: 'center' }}
          >
            <input
              type="text"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search by applicant name, registration ID, email, or mobile..."
              aria-label="Search applicants"
              style={{
                flex: '1 1 240px',
                padding: '8px 12px',
                borderRadius: '6px',
                border: '1px solid #cbd5e1',
                fontSize: '13px',
              }}
            />
            <Button type="submit" variant="primary" size="sm" disabled={loading}>
              Search
            </Button>
            {(appliedSearch || statusFilter !== 'ALL') && (
              <Button type="button" variant="outline" size="sm" onClick={handleClear}>
                Reset
              </Button>
            )}
          </form>

          <div style={{ display: 'flex', gap: '10px', alignItems: 'center', flexWrap: 'wrap' }}>
            <div style={{ minWidth: '170px' }}>
              <Select
                aria-label="Filter by account status"
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setPage(1);
                }}
                options={[
                  { value: 'ALL', label: 'All Statuses' },
                  { value: 'ACTIVE', label: 'Active' },
                  { value: 'SUSPENDED', label: 'Suspended' },
                  { value: 'DELETED', label: 'Deleted' },
                ]}
              />
            </div>
            <div style={{ minWidth: '120px' }}>
              <Select
                aria-label="Rows per page"
                value={String(pageSize)}
                onChange={(e) => {
                  setPageSize(Number(e.target.value));
                  setPage(1);
                }}
                options={[
                  { value: '10', label: '10 / page' },
                  { value: '15', label: '15 / page' },
                  { value: '25', label: '25 / page' },
                  { value: '50', label: '50 / page' },
                ]}
              />
            </div>
            <Button
              variant="outline"
              size="sm"
              leftIcon={<AppIcon name="settings" size={14} />}
              onClick={() => navigate('/admin/atharva/audit-logs')}
            >
              Audit Logs
            </Button>
          </div>
        </div>

        {/* Table */}
        {loading ? (
          <LoadingState message="Loading applicant accounts..." />
        ) : items.length === 0 ? (
          <EmptyState
            title="No Applicant Accounts Found"
            description="No applicants match your current search or account status filter."
          />
        ) : (
          <>
            <ApplicantDirectoryTable
              items={items}
              onSelectApplicant={(applicant) =>
                navigate(`/admin/atharva/applicants/${applicant.user_id}`)
              }
              renderActions={(applicant) => (
                <>
                  {applicant.account_status === 'ACTIVE' && (
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => handleOpenAction('suspend', applicant)}
                    >
                      Suspend
                    </Button>
                  )}
                  {applicant.account_status === 'SUSPENDED' && (
                    <Button
                      variant="primary"
                      size="sm"
                      onClick={() => handleOpenAction('reactivate', applicant)}
                    >
                      Reactivate
                    </Button>
                  )}
                  {applicant.account_status !== 'DELETED' ? (
                    <Button
                      variant="outline"
                      size="sm"
                      style={{ color: '#dc2626', borderColor: '#fca5a5' }}
                      onClick={() => handleOpenAction('delete', applicant)}
                    >
                      Delete
                    </Button>
                  ) : (
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => handleOpenAction('restore', applicant)}
                    >
                      Restore
                    </Button>
                  )}
                </>
              )}
            />

            {/* Pagination */}
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                flexWrap: 'wrap',
                gap: '12px',
                fontSize: '13px',
                color: '#475569',
              }}
            >
              <span>
                Showing page {page} of {totalPages} ({total} matching applicants)
              </span>
              <div style={{ display: 'flex', gap: '8px' }}>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  &larr; Previous
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                >
                  Next &rarr;
                </Button>
              </div>
            </div>
          </>
        )}
      </div>

      <ApplicantAccountActionModals
        pendingAction={pendingAction}
        isSubmitting={isSubmitting}
        errorMsg={actionError}
        onClose={() => {
          if (!isSubmitting) setPendingAction(null);
        }}
        onSubmit={handleExecuteAction}
      />
    </AdminLayout>
  );
};
