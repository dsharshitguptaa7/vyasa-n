import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Badge, Button, Card, EmptyState, LoadingState } from '@vyasa/ui';
import { anveshanService } from '../services/anveshanService';
import type {
  ScholarConsentRequestItem,
  ScholarReviewConsentStatus,
} from '../types/anveshan';
import {
  buildYouTubeEmbedUrl,
  buildYouTubeThumbnailUrl,
  extractYouTubeVideoId,
} from '../utils/youtube';
import { ConfirmDialog } from './ConfirmDialog';

const STATUS_META: Record<
  ScholarReviewConsentStatus,
  { label: string; variant: 'neutral' | 'warning' | 'success' | 'danger' }
> = {
  NOT_REQUESTED: { label: 'Not Requested', variant: 'neutral' },
  PENDING: { label: 'Pending Your Decision', variant: 'warning' },
  APPROVED: { label: 'Approved', variant: 'success' },
  DECLINED: { label: 'Declined', variant: 'danger' },
  WITHDRAWN: { label: 'Withdrawn', variant: 'danger' },
};

type ConsentFilterTab = 'ALL' | 'PENDING' | 'APPROVED' | 'DECLINED' | 'WITHDRAWN';

function formatDate(iso?: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  });
}

function extractErrorMessage(err: unknown, fallback: string): string {
  if (typeof err === 'object' && err !== null) {
    const anyErr = err as {
      message?: string;
      response?: { data?: { detail?: unknown; message?: unknown } };
    };
    const detail = anyErr.response?.data?.detail;
    if (typeof detail === 'string' && detail.trim()) return detail;
    if (typeof anyErr.response?.data?.message === 'string' && anyErr.response.data.message.trim()) {
      return anyErr.response.data.message;
    }
    if (anyErr.message) return anyErr.message;
  }
  return fallback;
}

export const ScholarReviewConsentsSection: React.FC = () => {
  const [items, setItems] = useState<ScholarConsentRequestItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  const [busyReviewId, setBusyReviewId] = useState<string | null>(null);
  const [activeFilter, setActiveFilter] = useState<ConsentFilterTab>('ALL');
  const [pendingWithdrawItem, setPendingWithdrawItem] = useState<ScholarConsentRequestItem | null>(
    null
  );

  const loadConsents = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await anveshanService.listScholarReviewConsents();
      setItems(data);
    } catch (err) {
      setError(extractErrorMessage(err, 'Unable to load scholar review consent requests.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadConsents();
  }, [loadConsents]);

  const counts = useMemo(
    () => ({
      ALL: items.length,
      PENDING: items.filter((i) => i.consent_status === 'PENDING').length,
      APPROVED: items.filter((i) => i.consent_status === 'APPROVED').length,
      DECLINED: items.filter((i) => i.consent_status === 'DECLINED').length,
      WITHDRAWN: items.filter((i) => i.consent_status === 'WITHDRAWN').length,
    }),
    [items]
  );

  const filteredItems = useMemo(() => {
    if (activeFilter === 'ALL') return items;
    return items.filter((i) => i.consent_status === activeFilter);
  }, [items, activeFilter]);

  const handleAction = async (
    reviewId: string,
    actionFn: () => Promise<unknown>,
    successText: string
  ) => {
    if (busyReviewId) return;
    setBusyReviewId(reviewId);
    setFeedback(null);
    try {
      await actionFn();
      setFeedback({ type: 'success', text: successText });
      await loadConsents();
    } catch (err) {
      setFeedback({
        type: 'error',
        text: extractErrorMessage(err, 'Unable to update consent decision.'),
      });
    } finally {
      setBusyReviewId(null);
    }
  };

  return (
    <section
      id="scholar-review-consents"
      aria-labelledby="scholar-reviews-consent-heading"
      data-testid="scholar-review-consents-section"
      style={{ marginBottom: '28px' }}
    >
      <Card
        variant="scholarly"
        title="Scholar Reviews & Consent"
        subtitle="Review and authorize testimonials or video experiences requested by your research supervisor before they can be published."
        headerAction={
          counts.PENDING > 0 ? (
            <Badge variant="warning" size="sm">
              {counts.PENDING} Pending
            </Badge>
          ) : undefined
        }
      >
        <h2 id="scholar-reviews-consent-heading" className="sr-only">
          Scholar Reviews &amp; Consent
        </h2>

        {items.length > 0 && (
          <div
            role="tablist"
            aria-label="Filter consent requests by status"
            className="flex flex-wrap gap-2 mb-4"
          >
            {(
              [
                ['ALL', 'All'],
                ['PENDING', 'Pending'],
                ['APPROVED', 'Approved'],
                ['DECLINED', 'Declined'],
                ['WITHDRAWN', 'Withdrawn'],
              ] as [ConsentFilterTab, string][]
            ).map(([tabKey, tabLabel]) => {
              const selected = activeFilter === tabKey;
              return (
                <button
                  key={tabKey}
                  type="button"
                  role="tab"
                  aria-selected={selected}
                  onClick={() => setActiveFilter(tabKey)}
                  className={`rounded-full px-3 py-1 text-xs font-semibold border transition cursor-pointer ${
                    selected
                      ? 'bg-[#0f2b48] text-white border-[#0f2b48]'
                      : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
                  }`}
                >
                  {tabLabel} ({counts[tabKey]})
                </button>
              );
            })}
          </div>
        )}

        {feedback && (
          <div
            role="status"
            className={`mb-4 rounded-lg border px-3 py-2 text-xs font-medium ${
              feedback.type === 'success'
                ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                : 'border-rose-200 bg-rose-50 text-rose-800'
            }`}
          >
            {feedback.text}
          </div>
        )}

        {loading ? (
          <div className="py-6">
            <LoadingState message="Loading consent requests..." />
          </div>
        ) : error ? (
          <div
            role="alert"
            className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800 space-y-2"
          >
            <div>{error}</div>
            <Button type="button" variant="outline" size="sm" onClick={() => void loadConsents()}>
              Retry
            </Button>
          </div>
        ) : filteredItems.length === 0 ? (
          <EmptyState
            title={
              items.length === 0
                ? 'No scholar review consent requests'
                : 'No requests in this status'
            }
            description={
              items.length === 0
                ? 'When your research supervisor requests your consent to publish a written review or video testimonial, it will appear here for your approval.'
                : 'Select another status filter above to view your other consent records.'
            }
          />
        ) : (
          <div className="space-y-4">
            {filteredItems.map((item) => {
              const statusMeta = STATUS_META[item.consent_status];
              const isBusy = busyReviewId === item.review_id;
              const videoId =
                item.review_type === 'VIDEO'
                  ? item.youtube_video_id || extractYouTubeVideoId(item.youtube_url)
                  : null;

              return (
                <article
                  key={item.review_id}
                  data-testid={`consent-request-card-${item.review_id}`}
                  className="rounded-xl border border-slate-200 bg-white p-4 space-y-3 shadow-xs"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="space-y-1 min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge
                          variant={item.review_type === 'VIDEO' ? 'info' : 'primary'}
                          size="sm"
                        >
                          {item.review_type === 'VIDEO' ? 'Video Testimonial' : 'Written Review'}
                        </Badge>
                        <Badge variant={statusMeta.variant} size="sm">
                          {statusMeta.label}
                        </Badge>
                      </div>
                      <h3 className="text-sm font-semibold text-slate-900 break-words">
                        {item.title}
                      </h3>
                      <div className="text-xs text-slate-600">
                        Supervisor: <strong className="text-slate-800">{item.supervisor_name}</strong>
                        {item.supervisor_designation ? ` (${item.supervisor_designation})` : ''}
                        <span className="mx-2 text-slate-300">|</span>
                        <span>Requested {formatDate(item.consent_requested_at)}</span>
                        {item.consent_responded_at && (
                          <>
                            <span className="mx-1 text-slate-300">•</span>
                            <span>Responded {formatDate(item.consent_responded_at)}</span>
                          </>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* Full Written Review Content (never truncated) */}
                  {item.review_type === 'WRITTEN' && item.content && (
                    <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-xs leading-relaxed text-slate-800 whitespace-pre-line">
                      {item.content}
                    </div>
                  )}

                  {/* Video Testimonial Preview using existing YouTube utilities */}
                  {item.review_type === 'VIDEO' && (
                    <div className="space-y-2">
                      {videoId ? (
                        <div className="relative w-full max-w-xl aspect-video rounded-lg overflow-hidden bg-black border border-slate-200">
                          <iframe
                            src={buildYouTubeEmbedUrl(videoId)}
                            title={item.title}
                            loading="lazy"
                            referrerPolicy="strict-origin-when-cross-origin"
                            sandbox="allow-scripts allow-same-origin allow-presentation allow-popups allow-popups-to-escape-sandbox"
                            allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                            allowFullScreen
                            className="absolute inset-0 w-full h-full border-0"
                          />
                        </div>
                      ) : (
                        <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                          Video preview unavailable for this URL.
                        </div>
                      )}
                      {videoId && (
                        <div className="sr-only">
                          <img src={buildYouTubeThumbnailUrl(videoId)} alt="" />
                        </div>
                      )}
                      {item.content && (
                        <p className="text-xs leading-relaxed text-slate-700 whitespace-pre-line">
                          {item.content}
                        </p>
                      )}
                    </div>
                  )}

                  {/* Consent Disclosure & Action Controls */}
                  {item.consent_status === 'PENDING' && (
                    <div className="rounded-lg border border-amber-200 bg-amber-50/70 p-3 space-y-2.5">
                      <p className="text-xs text-amber-950 m-0">
                        <strong>Please review carefully:</strong> Approving consent permits{' '}
                        <strong>{item.supervisor_name}</strong> to publish this exact{' '}
                        {item.review_type === 'VIDEO' ? 'video testimonial' : 'written review'} with
                        your verified scholar attribution on their public VYASAⁿ / SHODHSETU profile.
                      </p>
                      <div className="flex flex-wrap gap-2">
                        <Button
                          type="button"
                          variant="teal"
                          size="sm"
                          disabled={isBusy}
                          isLoading={isBusy}
                          onClick={() =>
                            void handleAction(
                              item.review_id,
                              () => anveshanService.approveScholarReviewConsent(item.review_id),
                              'Consent approved. Your supervisor may now publish this review.'
                            )
                          }
                        >
                          Approve Consent
                        </Button>
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={isBusy}
                          onClick={() =>
                            void handleAction(
                              item.review_id,
                              () => anveshanService.declineScholarReviewConsent(item.review_id),
                              'Consent declined. This review cannot be published.'
                            )
                          }
                        >
                          Decline Consent
                        </Button>
                      </div>
                    </div>
                  )}

                  {item.consent_status === 'APPROVED' && (
                    <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100">
                      <span className="text-xs text-emerald-800">
                        You have approved consent for this review. You may withdraw permission at any
                        time.
                      </span>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={isBusy}
                        onClick={() => setPendingWithdrawItem(item)}
                        className="text-rose-700 border-rose-300 hover:bg-rose-50"
                      >
                        Withdraw Consent
                      </Button>
                    </div>
                  )}

                  {item.consent_status === 'DECLINED' && (
                    <div className="text-xs text-rose-800 pt-1 border-t border-slate-100">
                      You declined this request. The supervisor cannot publish this review.
                    </div>
                  )}

                  {item.consent_status === 'WITHDRAWN' && (
                    <div className="text-xs text-rose-800 pt-1 border-t border-slate-100">
                      You withdrew consent. Public visibility has been revoked and the review is
                      unpublished.
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        )}
      </Card>

      <ConfirmDialog
        isOpen={Boolean(pendingWithdrawItem)}
        title="Withdraw Review Consent?"
        message={
          pendingWithdrawItem ? (
            <span>
              Withdrawing consent for <strong>&ldquo;{pendingWithdrawItem.title}&rdquo;</strong> will
              immediately revoke public publishing permission and unpublish it from{' '}
              <strong>{pendingWithdrawItem.supervisor_name}</strong>&rsquo;s public profile.
            </span>
          ) : (
            ''
          )
        }
        confirmLabel="Withdraw Consent"
        variant="danger"
        isLoading={Boolean(pendingWithdrawItem && busyReviewId === pendingWithdrawItem.review_id)}
        onCancel={() => setPendingWithdrawItem(null)}
        onConfirm={() => {
          if (!pendingWithdrawItem) return;
          const target = pendingWithdrawItem;
          setPendingWithdrawItem(null);
          void handleAction(
            target.review_id,
            () => anveshanService.withdrawScholarReviewConsent(target.review_id),
            'Consent withdrawn. Public visibility has been removed.'
          );
        }}
      />
    </section>
  );
};

export default ScholarReviewConsentsSection;
