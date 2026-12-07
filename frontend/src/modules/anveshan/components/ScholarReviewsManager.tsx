import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Badge, Button, Card, EmptyState, LoadingState, Modal } from '@vyasa/ui';
import { anveshanService } from '../services/anveshanService';
import type {
  EligibleReviewScholar,
  ScholarReviewConsentStatus,
  ScholarReviewType,
  ScholarReviewVisibilityStatus,
  SupervisorScholarReview,
} from '../types/anveshan';
import {
  buildYouTubeEmbedUrl,
  buildYouTubeThumbnailUrl,
  extractYouTubeVideoId,
} from '../utils/youtube';
import { ConfirmDialog } from './ConfirmDialog';

const CONSENT_META: Record<
  ScholarReviewConsentStatus,
  { label: string; variant: 'neutral' | 'warning' | 'success' | 'danger' }
> = {
  NOT_REQUESTED: { label: 'Consent Not Requested', variant: 'neutral' },
  PENDING: { label: 'Consent Pending', variant: 'warning' },
  APPROVED: { label: 'Consent Approved', variant: 'success' },
  DECLINED: { label: 'Consent Declined', variant: 'danger' },
  WITHDRAWN: { label: 'Consent Withdrawn', variant: 'danger' },
};

const VISIBILITY_META: Record<
  ScholarReviewVisibilityStatus,
  { label: string; variant: 'neutral' | 'teal' | 'warning' }
> = {
  DRAFT: { label: 'Draft', variant: 'neutral' },
  PUBLISHED: { label: 'Published', variant: 'teal' },
  UNPUBLISHED: { label: 'Unpublished', variant: 'warning' },
};

function formatDateTime(iso?: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  });
}

function scholarKey(apId?: string | null, candId?: string | null): string {
  if (apId) return `ap:${apId}`;
  if (candId) return `cand:${candId}`;
  return '';
}

function parseScholarKey(key: string): {
  scholar_applicant_profile_id: string | null;
  scholar_phd_candidate_id: string | null;
} {
  if (key.startsWith('ap:')) {
    return { scholar_applicant_profile_id: key.slice(3), scholar_phd_candidate_id: null };
  }
  if (key.startsWith('cand:')) {
    return { scholar_applicant_profile_id: null, scholar_phd_candidate_id: key.slice(5) };
  }
  return { scholar_applicant_profile_id: null, scholar_phd_candidate_id: null };
}

function extractErrInfo(err: unknown, fallback: string): { status?: number; message: string } {
  if (typeof err === 'object' && err !== null) {
    const anyErr = err as {
      statusCode?: number;
      message?: string;
      response?: { status?: number; data?: { detail?: unknown; message?: unknown } };
    };
    const status = anyErr.statusCode ?? anyErr.response?.status;
    const detail = anyErr.response?.data?.detail;
    if (typeof detail === 'string' && detail.trim()) return { status, message: detail };
    if (Array.isArray(detail) && detail.length > 0) {
      const firstMsg = (detail[0] as { msg?: string })?.msg;
      if (firstMsg) return { status, message: firstMsg };
    }
    if (typeof anyErr.response?.data?.message === 'string' && anyErr.response.data.message.trim()) {
      return { status, message: anyErr.response.data.message };
    }
    if (anyErr.message) return { status, message: anyErr.message };
  }
  return { message: fallback };
}

export interface ScholarReviewsManagerProps {
  editorCsrfToken?: string;
  onSessionExpired?: () => void;
  onReviewsChanged?: () => Promise<void> | void;
}

export const ScholarReviewsManager: React.FC<ScholarReviewsManagerProps> = ({
  editorCsrfToken,
  onSessionExpired,
  onReviewsChanged,
}) => {
  const [reviews, setReviews] = useState<SupervisorScholarReview[]>([]);
  const [scholars, setScholars] = useState<EligibleReviewScholar[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  // Create / Edit modal state
  const [formOpen, setFormOpen] = useState(false);
  const [editingReview, setEditingReview] = useState<SupervisorScholarReview | null>(null);
  const [reviewType, setReviewType] = useState<ScholarReviewType>('WRITTEN');
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [youtubeUrl, setYoutubeUrl] = useState('');
  const [selectedScholarKey, setSelectedScholarKey] = useState('');
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [showInlinePreview, setShowInlinePreview] = useState(false);

  // Video playback modal
  const [activeVideoReview, setActiveVideoReview] = useState<SupervisorScholarReview | null>(null);

  // Delete confirm dialog
  const [pendingDelete, setPendingDelete] = useState<SupervisorScholarReview | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const [revList, scholarList] = await Promise.all([
        editorCsrfToken
          ? anveshanService.listEditorScholarReviews(editorCsrfToken)
          : anveshanService.listSupervisorScholarReviews(),
        editorCsrfToken
          ? anveshanService.listEditorEligibleReviewScholars(editorCsrfToken)
          : anveshanService.listEligibleReviewScholars(),
      ]);
      setReviews(revList);
      setScholars(scholarList);
    } catch (err) {
      const info = extractErrInfo(err, 'Unable to load Scholar Reviews workspace.');
      if (info.status === 401 && editorCsrfToken && onSessionExpired) {
        onSessionExpired();
        return;
      }
      setLoadError(info.message);
    } finally {
      setLoading(false);
    }
  }, [editorCsrfToken, onSessionExpired]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const extractedFormVideoId = useMemo(
    () => extractYouTubeVideoId(youtubeUrl),
    [youtubeUrl]
  );

  const openCreateModal = (type: ScholarReviewType) => {
    setEditingReview(null);
    setReviewType(type);
    setTitle('');
    setContent('');
    setYoutubeUrl('');
    setSelectedScholarKey('');
    setFormError(null);
    setShowInlinePreview(false);
    setFormOpen(true);
  };

  const openEditModal = (rev: SupervisorScholarReview) => {
    setEditingReview(rev);
    setReviewType(rev.review_type);
    setTitle(rev.title);
    setContent(rev.content || '');
    setYoutubeUrl(rev.youtube_url || '');
    setSelectedScholarKey(scholarKey(rev.scholar_applicant_profile_id, rev.scholar_phd_candidate_id));
    setFormError(null);
    setShowInlinePreview(false);
    setFormOpen(true);
  };

  const handleSaveForm = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;
    setFormError(null);

    const trimmedTitle = title.trim();
    if (trimmedTitle.length < 2) {
      setFormError('Review title must be at least 2 characters.');
      return;
    }

    const trimmedContent = content.trim();
    if (reviewType === 'WRITTEN' && trimmedContent.length < 10) {
      setFormError('Written review content must be at least 10 characters.');
      return;
    }

    if (reviewType === 'VIDEO') {
      if (!youtubeUrl.trim() || !extractYouTubeVideoId(youtubeUrl)) {
        setFormError(
          'Please enter a valid YouTube URL (youtube.com/watch?v=..., youtu.be/..., youtube.com/embed/..., or youtube.com/shorts/...).'
        );
        return;
      }
    }

    const scholarIds = parseScholarKey(selectedScholarKey);
    setSubmitting(true);
    try {
      if (editingReview) {
        const updatePayload = {
          title: trimmedTitle,
          content: trimmedContent || null,
          youtube_url: reviewType === 'VIDEO' ? youtubeUrl.trim() : null,
          ...scholarIds,
        };
        if (editorCsrfToken) {
          await anveshanService.updateEditorScholarReview(
            editorCsrfToken,
            editingReview.id,
            updatePayload
          );
        } else {
          await anveshanService.updateSupervisorScholarReview(editingReview.id, updatePayload);
        }
        setFeedback({ type: 'success', text: 'Scholar review updated.' });
      } else {
        const createPayload = {
          review_type: reviewType,
          title: trimmedTitle,
          content: trimmedContent || null,
          youtube_url: reviewType === 'VIDEO' ? youtubeUrl.trim() : null,
          ...scholarIds,
        };
        if (editorCsrfToken) {
          await anveshanService.createEditorScholarReview(editorCsrfToken, createPayload);
        } else {
          await anveshanService.createSupervisorScholarReview(createPayload);
        }
        setFeedback({ type: 'success', text: 'Scholar review saved as draft.' });
      }
      setFormOpen(false);
      await loadData();
      if (onReviewsChanged) await onReviewsChanged();
    } catch (err) {
      const info = extractErrInfo(err, 'Unable to save scholar review.');
      if (info.status === 401 && editorCsrfToken && onSessionExpired) {
        onSessionExpired();
        return;
      }
      setFormError(info.message);
    } finally {
      setSubmitting(false);
    }
  };

  const runRowAction = async (
    reviewId: string,
    action: () => Promise<unknown>,
    successMsg: string
  ) => {
    if (busyId) return;
    setBusyId(reviewId);
    setFeedback(null);
    try {
      await action();
      setFeedback({ type: 'success', text: successMsg });
      await loadData();
      if (onReviewsChanged) await onReviewsChanged();
    } catch (err) {
      const info = extractErrInfo(err, 'Action could not be completed.');
      if (info.status === 401 && editorCsrfToken && onSessionExpired) {
        onSessionExpired();
        return;
      }
      setFeedback({
        type: 'error',
        text: info.message,
      });
    } finally {
      setBusyId(null);
    }
  };

  const activeModalVideoId = activeVideoReview
    ? activeVideoReview.youtube_video_id || extractYouTubeVideoId(activeVideoReview.youtube_url)
    : null;

  return (
    <section
      id="scholar-reviews-manager"
      aria-label="Scholar Reviews Management"
      className="space-y-4"
    >
      <Card>
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-4">
          <div className="space-y-1">
            <h2 className="text-base font-semibold text-slate-900">Scholar Reviews</h2>
            <p className="text-xs text-slate-600">
              Manage written reviews and YouTube video testimonials from your supervised research
              scholars. Reviews can only be published after explicit scholar consent approval.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="primary"
              size="sm"
              onClick={() => openCreateModal('WRITTEN')}
            >
              + Add Written Review
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => openCreateModal('VIDEO')}
            >
              + Add Video Testimonial
            </Button>
          </div>
        </div>

        {feedback && (
          <div
            role="status"
            className={`mt-4 rounded-lg border px-3 py-2 text-xs font-medium ${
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
            <LoadingState message="Loading Scholar Reviews..." />
          </div>
        ) : loadError ? (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800"
          >
            {loadError}
          </div>
        ) : reviews.length === 0 ? (
          <div className="mt-4">
            <EmptyState
              title="No scholar reviews added yet"
              description="Add a written scholar experience or a YouTube video testimonial, associate a verified scholar, and request their consent before publishing."
            />
          </div>
        ) : (
          <div className="mt-4 space-y-3">
            {reviews.map((rev) => {
              const consentMeta = CONSENT_META[rev.consent_status];
              const visMeta = VISIBILITY_META[rev.visibility_status];
              const videoId =
                rev.review_type === 'VIDEO'
                  ? rev.youtube_video_id || extractYouTubeVideoId(rev.youtube_url)
                  : null;
              const isBusy = busyId === rev.id;
              const canRequestConsent =
                rev.scholar_verified_association &&
                (rev.consent_status === 'NOT_REQUESTED' ||
                  rev.consent_status === 'DECLINED' ||
                  rev.consent_status === 'WITHDRAWN');
              const canPublish =
                rev.consent_status === 'APPROVED' && rev.visibility_status !== 'PUBLISHED';

              return (
                <article
                  key={rev.id}
                  data-testid={`scholar-review-item-${rev.id}`}
                  className="rounded-xl border border-slate-200 bg-slate-50/40 p-4 space-y-3"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="space-y-1.5 min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant={rev.review_type === 'VIDEO' ? 'info' : 'primary'} size="sm">
                          {rev.review_type === 'VIDEO' ? 'Video Testimonial' : 'Written Review'}
                        </Badge>
                        <Badge variant={consentMeta.variant} size="sm">
                          {consentMeta.label}
                        </Badge>
                        <Badge variant={visMeta.variant} size="sm">
                          {visMeta.label}
                        </Badge>
                      </div>
                      <h3 className="text-sm font-semibold text-slate-900 break-words">
                        {rev.title}
                      </h3>
                      <div className="text-xs text-slate-600">
                        {rev.scholar_verified_association && rev.scholar_display_name ? (
                          <span>
                            Associated Scholar:{' '}
                            <strong className="text-slate-800">{rev.scholar_display_name}</strong>
                          </span>
                        ) : (
                          <span className="text-amber-700">
                            No verified scholar linked yet — link a scholar to request consent.
                          </span>
                        )}
                        <span className="mx-2 text-slate-300">|</span>
                        <span>Created {formatDateTime(rev.created_at)}</span>
                        <span className="mx-1 text-slate-300">•</span>
                        <span>Updated {formatDateTime(rev.updated_at)}</span>
                      </div>
                    </div>

                    {videoId && (
                      <button
                        type="button"
                        onClick={() => setActiveVideoReview(rev)}
                        aria-label={`Preview video: ${rev.title}`}
                        className="relative w-32 aspect-video rounded-lg overflow-hidden border border-slate-200 bg-slate-900 shrink-0 group cursor-pointer"
                      >
                        <img
                          src={buildYouTubeThumbnailUrl(videoId)}
                          alt={`Thumbnail for ${rev.title}`}
                          className="w-full h-full object-cover"
                        />
                        <span className="absolute inset-0 flex items-center justify-center bg-slate-900/35 text-white text-[11px] font-semibold group-hover:bg-slate-900/50">
                          ▶ Play
                        </span>
                      </button>
                    )}
                  </div>

                  {rev.content && (
                    <p className="text-xs leading-relaxed text-slate-700 whitespace-pre-line">
                      {rev.content}
                    </p>
                  )}

                  <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-slate-200/70">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={isBusy}
                      onClick={() => openEditModal(rev)}
                    >
                      Edit
                    </Button>

                    {canRequestConsent && (
                      <Button
                        type="button"
                        variant="gold"
                        size="sm"
                        disabled={isBusy}
                        onClick={() =>
                          void runRowAction(
                            rev.id,
                            () =>
                              editorCsrfToken
                                ? anveshanService.requestEditorScholarReviewConsent(
                                    editorCsrfToken,
                                    rev.id
                                  )
                                : anveshanService.requestScholarReviewConsent(rev.id),
                            'Consent request sent to the associated scholar.'
                          )
                        }
                      >
                        Request Consent
                      </Button>
                    )}

                    {rev.visibility_status === 'PUBLISHED' ? (
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={isBusy}
                        onClick={() =>
                          void runRowAction(
                            rev.id,
                            () =>
                              editorCsrfToken
                                ? anveshanService.unpublishEditorScholarReview(
                                    editorCsrfToken,
                                    rev.id
                                  )
                                : anveshanService.unpublishSupervisorScholarReview(rev.id),
                            'Review unpublished from your public profile.'
                          )
                        }
                      >
                        Unpublish
                      </Button>
                    ) : (
                      <Button
                        type="button"
                        variant="teal"
                        size="sm"
                        disabled={isBusy || !canPublish}
                        title={
                          canPublish
                            ? 'Publish this review to your public profile'
                            : 'Requires explicit scholar consent approval before publishing'
                        }
                        onClick={() =>
                          void runRowAction(
                            rev.id,
                            () =>
                              editorCsrfToken
                                ? anveshanService.publishEditorScholarReview(
                                    editorCsrfToken,
                                    rev.id
                                  )
                                : anveshanService.publishSupervisorScholarReview(rev.id),
                            'Scholar review published to your public profile.'
                          )
                        }
                      >
                        Publish
                      </Button>
                    )}

                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      disabled={isBusy}
                      onClick={() => setPendingDelete(rev)}
                      className="text-rose-700 hover:bg-rose-50"
                    >
                      Delete
                    </Button>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </Card>

      {/* Add / Edit Review Modal */}
      <Modal
        isOpen={formOpen}
        onClose={() => !submitting && setFormOpen(false)}
        title={
          editingReview
            ? `Edit ${reviewType === 'VIDEO' ? 'Video Testimonial' : 'Written Review'}`
            : `Add ${reviewType === 'VIDEO' ? 'Video Testimonial' : 'Written Review'}`
        }
      >
        <form onSubmit={handleSaveForm} className="space-y-4">
          {formError && (
            <div
              role="alert"
              className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
            >
              {formError}
            </div>
          )}

          <div>
            <label htmlFor="sr-title" className="block text-xs font-semibold text-slate-700 mb-1">
              {reviewType === 'VIDEO' ? 'Video Title' : 'Review Title'} *
            </label>
            <input
              id="sr-title"
              type="text"
              required
              maxLength={300}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder={
                reviewType === 'VIDEO'
                  ? 'e.g., Doctoral Research Mentoring Experience'
                  : 'e.g., Structured Guidance Throughout Ph.D. Thesis'
              }
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-500 focus:outline-none"
            />
          </div>

          {reviewType === 'VIDEO' && (
            <div className="space-y-2">
              <label htmlFor="sr-youtube" className="block text-xs font-semibold text-slate-700 mb-1">
                YouTube URL *
              </label>
              <input
                id="sr-youtube"
                type="url"
                required
                value={youtubeUrl}
                onChange={(e) => setYoutubeUrl(e.target.value)}
                placeholder="https://www.youtube.com/watch?v=... or https://youtu.be/..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-500 focus:outline-none"
              />
              {youtubeUrl.trim() && !extractedFormVideoId && (
                <p className="text-xs text-rose-700">
                  Unsupported or invalid YouTube URL. Supported formats: youtube.com/watch?v=...,
                  youtu.be/..., youtube.com/embed/..., youtube.com/shorts/...
                </p>
              )}
              {extractedFormVideoId && (
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-medium text-emerald-700">
                      Valid YouTube Video ID: {extractedFormVideoId}
                    </span>
                    <button
                      type="button"
                      onClick={() => setShowInlinePreview((p) => !p)}
                      className="text-xs font-semibold text-indigo-700 underline cursor-pointer"
                    >
                      {showInlinePreview ? 'Hide Video Preview' : 'Preview Video'}
                    </button>
                  </div>
                  {showInlinePreview ? (
                    <div className="relative w-full aspect-video rounded-md overflow-hidden bg-black">
                      <iframe
                        src={buildYouTubeEmbedUrl(extractedFormVideoId)}
                        title={title || 'YouTube Testimonial Preview'}
                        loading="lazy"
                        referrerPolicy="strict-origin-when-cross-origin"
                        sandbox="allow-scripts allow-same-origin allow-presentation allow-popups allow-popups-to-escape-sandbox"
                        allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                        allowFullScreen
                        className="absolute inset-0 w-full h-full border-0"
                      />
                    </div>
                  ) : (
                    <img
                      src={buildYouTubeThumbnailUrl(extractedFormVideoId)}
                      alt="YouTube testimonial thumbnail preview"
                      className="w-48 aspect-video rounded object-cover border border-slate-200"
                    />
                  )}
                </div>
              )}
            </div>
          )}

          <div>
            <label htmlFor="sr-content" className="block text-xs font-semibold text-slate-700 mb-1">
              {reviewType === 'VIDEO' ? 'Description (Optional)' : 'Written Review Content *'}
            </label>
            <textarea
              id="sr-content"
              rows={reviewType === 'VIDEO' ? 3 : 5}
              required={reviewType === 'WRITTEN'}
              maxLength={reviewType === 'VIDEO' ? 2000 : 5000}
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder={
                reviewType === 'VIDEO'
                  ? 'Optional context about this scholar video testimonial...'
                  : 'Enter the scholar’s written supervision experience (minimum 10 characters)...'
              }
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-500 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="sr-scholar" className="block text-xs font-semibold text-slate-700 mb-1">
              Associated Research Scholar
            </label>
            <select
              id="sr-scholar"
              value={selectedScholarKey}
              onChange={(e) => setSelectedScholarKey(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white focus:border-slate-500 focus:outline-none"
            >
              <option value="">-- Select verified supervised scholar (optional for draft) --</option>
              {scholars.map((s) => {
                const val = scholarKey(s.applicant_profile_id, s.phd_candidate_id);
                if (!val) return null;
                return (
                  <option key={val} value={val}>
                    {s.full_name}
                    {s.registration_number ? ` (${s.registration_number})` : ''}
                    {s.department ? ` · ${s.department}` : ''}
                    {!s.has_user_account ? ' [No login account]' : ''}
                  </option>
                );
              })}
            </select>
            <p className="mt-1 text-[11px] text-slate-500">
              Only scholars verified under your supervision records can be attributed. Scholar
              consent approval is required before publishing.
            </p>
          </div>

          <div className="flex flex-wrap justify-end gap-2 pt-2 border-t border-slate-100">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={submitting}
              onClick={() => setFormOpen(false)}
            >
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm" isLoading={submitting}>
              {editingReview ? 'Save Changes' : 'Save Draft'}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Video Player Modal */}
      <Modal
        isOpen={Boolean(activeVideoReview && activeModalVideoId)}
        onClose={() => setActiveVideoReview(null)}
        title={activeVideoReview?.title || 'Testimonial Video'}
      >
        {activeVideoReview && activeModalVideoId && (
          <div className="space-y-3">
            <div className="relative w-full aspect-video rounded-lg overflow-hidden bg-black">
              <iframe
                src={buildYouTubeEmbedUrl(activeModalVideoId)}
                title={activeVideoReview.title}
                loading="lazy"
                referrerPolicy="strict-origin-when-cross-origin"
                sandbox="allow-scripts allow-same-origin allow-presentation allow-popups allow-popups-to-escape-sandbox"
                allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                allowFullScreen
                className="absolute inset-0 w-full h-full border-0"
              />
            </div>
            {activeVideoReview.content && (
              <p className="text-xs text-slate-600">{activeVideoReview.content}</p>
            )}
          </div>
        )}
      </Modal>

      {/* Delete Confirmation Dialog */}
      <ConfirmDialog
        isOpen={Boolean(pendingDelete)}
        title="Delete Scholar Review?"
        message={
          pendingDelete
            ? `Are you sure you want to delete "${pendingDelete.title}"? This action cannot be undone.`
            : ''
        }
        confirmLabel="Delete Review"
        variant="danger"
        isLoading={Boolean(pendingDelete && busyId === pendingDelete.id)}
        onCancel={() => setPendingDelete(null)}
        onConfirm={() => {
          if (!pendingDelete) return;
          const target = pendingDelete;
          setPendingDelete(null);
          void runRowAction(
            target.id,
            () =>
              editorCsrfToken
                ? anveshanService.deleteEditorScholarReview(editorCsrfToken, target.id)
                : anveshanService.deleteSupervisorScholarReview(target.id),
            'Scholar review deleted.'
          );
        }}
      />
    </section>
  );
};

export default ScholarReviewsManager;
