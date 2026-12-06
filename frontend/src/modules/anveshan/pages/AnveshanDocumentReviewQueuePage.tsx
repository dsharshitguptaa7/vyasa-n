import React, { useCallback, useEffect, useState } from 'react';
import { Badge, Card, EmptyState, LoadingState, PageContainer, SectionHeading } from '@vyasa/ui';
import { useAuth } from '../../../context/AuthContext';
import { anveshanService } from '../services/anveshanService';
import {
  ManagerDocumentReviewQueueItem,
  SupervisorVaultCategory,
  VAULT_CATEGORY_LABELS,
} from '../types/anveshan';

export const AnveshanDocumentReviewQueuePage: React.FC = () => {
  const { isManager, isSuperAdmin } = useAuth();
  const canManage = Boolean(isManager && !isSuperAdmin);

  const [items, setItems] = useState<ManagerDocumentReviewQueueItem[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>('SUBMITTED');
  const [reasonInput, setReasonInput] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const loadQueue = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await anveshanService.listDocumentReviewQueue({
        review_status: statusFilter,
      });
      setItems(data);
    } catch {
      setError('Unable to load Supervisor document review queue.');
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    void loadQueue();
  }, [loadQueue]);

  const handleApprove = async (versionId: string) => {
    setBusyId(versionId);
    setError(null);
    setFeedback(null);
    try {
      await anveshanService.approveDocumentVersion(versionId, reasonInput || undefined);
      setReasonInput('');
      await loadQueue();
      setFeedback('Document version approved.');
    } catch {
      setError('Failed to approve document version.');
    } finally {
      setBusyId(null);
    }
  };

  const handleReasonAction = async (
    versionId: string,
    kind: 'reject' | 'corrections' | 'archive',
  ) => {
    if (reasonInput.trim().length < 3) {
      setError('Enter a review/archival reason (at least 3 characters).');
      return;
    }
    setBusyId(versionId);
    setError(null);
    setFeedback(null);
    try {
      if (kind === 'reject') {
        await anveshanService.rejectDocumentVersion(versionId, reasonInput.trim());
        setFeedback('Document version rejected.');
      } else if (kind === 'corrections') {
        await anveshanService.requestCorrectionsDocumentVersion(versionId, reasonInput.trim());
        setFeedback('Corrections requested.');
      } else {
        await anveshanService.archiveDocumentVersion(versionId, reasonInput.trim());
        setFeedback('Approved document version archived.');
      }
      setReasonInput('');
      await loadQueue();
    } catch {
      setError('Failed to apply review action.');
    } finally {
      setBusyId(null);
    }
  };

  return (
    <PageContainer>
      <SectionHeading
        eyebrow="1ST PILLAR • RIG VEDA • शोधसेतु (SHODHSETU)"
        title="Supervisor CV & Document Review Queue"
        description="Review submitted Academic CVs and private Academic Document Vault uploads."
      />

      <Card>
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-xs">
              <label htmlFor="doc-queue-status" className="font-medium text-slate-700">
                Filter Status:
              </label>
              <select
                id="doc-queue-status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
              >
                <option value="SUBMITTED">Submitted (Pending Review)</option>
                <option value="APPROVED">Approved</option>
                <option value="CORRECTIONS_REQUESTED">Corrections Requested</option>
                <option value="REJECTED">Rejected</option>
                <option value="ARCHIVED">Archived</option>
                <option value="ALL">All Statuses</option>
              </select>
            </div>

            {canManage && (
              <div className="flex-1 max-w-md">
                <input
                  type="text"
                  aria-label="Review comment or archival reason"
                  value={reasonInput}
                  onChange={(e) => setReasonInput(e.target.value)}
                  placeholder="Review comment / rejection or archival reason (min 3 chars)"
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                />
              </div>
            )}
          </div>

          {error && (
            <div
              role="alert"
              className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
            >
              {error}
            </div>
          )}
          {feedback && (
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
              {feedback}
            </div>
          )}

          {loading ? (
            <LoadingState message="Loading document review queue..." />
          ) : items.length === 0 ? (
            <EmptyState
              title="No matching documents"
              description="No document versions match the selected filter."
            />
          ) : (
            <div className="space-y-3">
              {items.map((item) => (
                <div
                  key={item.version_id}
                  className="rounded-xl border border-slate-200 p-4 text-xs space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-semibold text-slate-900">{item.supervisor_name}</span>
                      {item.employee_or_faculty_code && (
                        <span className="ml-2 text-slate-500">
                          ({item.employee_or_faculty_code})
                        </span>
                      )}
                      <div className="mt-0.5 text-slate-600">
                        {item.title} ·{' '}
                        {VAULT_CATEGORY_LABELS[item.category as SupervisorVaultCategory] ||
                          item.category}{' '}
                        · v{item.version_number} ({item.original_filename})
                      </div>
                    </div>
                    <Badge>{item.review_status}</Badge>
                  </div>

                  {item.review_comment && (
                    <div className="text-[11px] text-slate-600">
                      Comment: {item.review_comment}
                    </div>
                  )}

                  {canManage && (
                    <div className="flex flex-wrap gap-2 pt-1">
                      {item.review_status === 'SUBMITTED' && (
                        <>
                          <button
                            type="button"
                            disabled={busyId === item.version_id}
                            onClick={() => handleApprove(item.version_id)}
                            className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
                          >
                            Approve
                          </button>
                          <button
                            type="button"
                            disabled={busyId === item.version_id}
                            onClick={() => handleReasonAction(item.version_id, 'corrections')}
                            className="rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-900 hover:bg-amber-100"
                          >
                            Request Corrections
                          </button>
                          <button
                            type="button"
                            disabled={busyId === item.version_id}
                            onClick={() => handleReasonAction(item.version_id, 'reject')}
                            className="rounded-lg border border-rose-300 bg-rose-50 px-3 py-1.5 text-xs font-medium text-rose-800 hover:bg-rose-100"
                          >
                            Reject
                          </button>
                        </>
                      )}

                      {item.review_status === 'APPROVED' && !item.is_archived && (
                        <button
                          type="button"
                          disabled={busyId === item.version_id}
                          onClick={() => handleReasonAction(item.version_id, 'archive')}
                          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          Archive Approved Version
                        </button>
                      )}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </Card>
    </PageContainer>
  );
};

export default AnveshanDocumentReviewQueuePage;
