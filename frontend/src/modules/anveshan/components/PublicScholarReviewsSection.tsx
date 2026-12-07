import React, { useMemo, useState } from 'react';
import { Badge, EmptyState, LoadingState, Modal } from '@vyasa/ui';
import type { PublicScholarReview } from '../types/anveshan';
import {
  buildYouTubeEmbedUrl,
  buildYouTubeThumbnailUrl,
  extractYouTubeVideoId,
} from '../utils/youtube';

type PublicReviewFilter = 'ALL' | 'WRITTEN' | 'VIDEO';

interface PublicScholarReviewsSectionProps {
  reviews: PublicScholarReview[];
  loading?: boolean;
  error?: string | null;
  showHeading?: boolean;
}

function formatPublishedDate(iso?: string | null): string {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  return d.toLocaleDateString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  });
}

/**
 * Defensive public-visibility check: backend is authoritative, and frontend
 * additionally rejects any object that carries non-public status fields.
 */
function isSafePublicReview(item: PublicScholarReview): boolean {
  const raw = item as PublicScholarReview & {
    visibility_status?: string;
    consent_status?: string;
  };
  if (raw.visibility_status && raw.visibility_status !== 'PUBLISHED') return false;
  if (raw.consent_status && raw.consent_status !== 'APPROVED') return false;
  if (item.review_type !== 'WRITTEN' && item.review_type !== 'VIDEO') return false;
  return Boolean(item.title && item.title.trim());
}

export const PublicScholarReviewsSection: React.FC<PublicScholarReviewsSectionProps> = ({
  reviews,
  loading = false,
  error = null,
  showHeading = false,
}) => {
  const [filter, setFilter] = useState<PublicReviewFilter>('ALL');
  const [activeVideoReview, setActiveVideoReview] = useState<PublicScholarReview | null>(null);
  const [failedThumbs, setFailedThumbs] = useState<Record<string, boolean>>({});

  const safeReviews = useMemo(
    () => (reviews || []).filter(isSafePublicReview),
    [reviews]
  );

  const writtenReviews = useMemo(
    () => safeReviews.filter((r) => r.review_type === 'WRITTEN'),
    [safeReviews]
  );
  const videoReviews = useMemo(
    () => safeReviews.filter((r) => r.review_type === 'VIDEO'),
    [safeReviews]
  );

  const visibleReviews = useMemo(() => {
    if (filter === 'WRITTEN') return writtenReviews;
    if (filter === 'VIDEO') return videoReviews;
    return safeReviews;
  }, [filter, safeReviews, writtenReviews, videoReviews]);

  const activeVideoId = activeVideoReview
    ? activeVideoReview.youtube_video_id || extractYouTubeVideoId(activeVideoReview.youtube_url)
    : null;

  const showFilterBar =
    safeReviews.length > 0 && writtenReviews.length > 0 && videoReviews.length > 0;

  return (
    <section
      className="anveshan-portfolio-section-card space-y-5"
      aria-label="Scholar Reviews & Testimonials"
      data-testid="public-scholar-reviews-section"
    >
      {(showHeading || showFilterBar) && (
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
          {showHeading && (
            <div className="space-y-1 max-w-2xl">
              <h3
                id="public-scholar-reviews-heading"
                className="text-base font-semibold text-[#0f2b48] m-0"
              >
                Scholar Reviews &amp; Testimonials
              </h3>
              <p className="text-xs text-slate-600 m-0 leading-relaxed">
                Discover the experiences of research scholars and their academic journeys under this
                supervisor&apos;s guidance.
              </p>
            </div>
          )}

          {showFilterBar && (
            <div
              role="group"
              aria-label="Filter scholar reviews by type"
              className="flex flex-wrap gap-1.5"
            >
              {(
                [
                  ['ALL', 'All'],
                  ['WRITTEN', 'Written Reviews'],
                  ['VIDEO', 'Video Testimonials'],
                ] as [PublicReviewFilter, string][]
              ).map(([key, label]) => {
                const active = filter === key;
                return (
                  <button
                    key={key}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setFilter(key)}
                    className={`rounded-full px-3 py-1 text-xs font-semibold border transition cursor-pointer ${
                      active
                        ? 'bg-[#0f2b48] text-white border-[#0f2b48]'
                        : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
                    }`}
                  >
                    {label}
                  </button>
                );
              })}
            </div>
          )}
        </div>
      )}

      {loading ? (
        <div className="py-6">
          <LoadingState message="Loading scholar reviews..." />
        </div>
      ) : error ? (
        <div
          role="status"
          className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs text-slate-600"
        >
          Scholar reviews could not be loaded at this moment.
        </div>
      ) : safeReviews.length === 0 ? (
        <EmptyState
          title="No published scholar reviews yet"
          description="Scholar-consented written reviews and video testimonials will appear here once published by the supervisor."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {visibleReviews.map((rev) => {
            const isVideo = rev.review_type === 'VIDEO';
            const videoId = isVideo
              ? rev.youtube_video_id || extractYouTubeVideoId(rev.youtube_url)
              : null;
            const thumbFailed = Boolean(failedThumbs[rev.id]);
            const pubDate = formatPublishedDate(rev.published_at || rev.created_at);

            return (
              <article
                key={rev.id}
                data-testid={`public-review-card-${rev.id}`}
                className="rounded-xl border border-slate-200 bg-white overflow-hidden flex flex-col justify-between shadow-xs"
              >
                {isVideo && videoId && (
                  <div className="relative w-full aspect-video bg-slate-900 overflow-hidden">
                    {!thumbFailed ? (
                      <img
                        src={buildYouTubeThumbnailUrl(videoId)}
                        alt={`Video testimonial thumbnail for ${rev.title}`}
                        loading="lazy"
                        className="w-full h-full object-cover block"
                        onError={() =>
                          setFailedThumbs((prev) => ({ ...prev, [rev.id]: true }))
                        }
                      />
                    ) : (
                      <div className="w-full h-full flex items-center justify-center bg-slate-800 text-slate-200 text-xs px-3 text-center">
                        YouTube Testimonial Available
                      </div>
                    )}
                    <button
                      type="button"
                      aria-label={`Play video testimonial: ${rev.title}`}
                      onClick={() => setActiveVideoReview(rev)}
                      className="absolute inset-0 w-full h-full border-0 p-0 bg-slate-900/30 flex items-center justify-center cursor-pointer hover:bg-slate-900/45 transition"
                    >
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-white/95 text-slate-900 px-3.5 py-1.5 text-xs font-bold shadow-md">
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                          <polygon points="5 3 19 12 5 21 5 3" />
                        </svg>
                        <span>Watch Testimonial</span>
                      </span>
                    </button>
                  </div>
                )}

                <div className="p-4 flex-1 flex flex-col justify-between gap-3">
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge variant={isVideo ? 'info' : 'primary'} size="sm">
                        {isVideo ? 'Video Testimonial' : 'Written Review'}
                      </Badge>
                      {rev.scholar_verified_attribution && rev.scholar_display_name && (
                        <Badge variant="success" size="sm">
                          Verified Scholar
                        </Badge>
                      )}
                    </div>

                    <h4 className="text-sm font-semibold text-[#0f2b48] m-0 break-words leading-snug">
                      {rev.title}
                    </h4>

                    {rev.content && (
                      <p className="text-xs leading-relaxed text-slate-700 whitespace-pre-line m-0 break-words">
                        {rev.content}
                      </p>
                    )}
                  </div>

                  <div className="pt-2.5 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2 text-[11.5px] text-slate-500">
                    <div>
                      {rev.scholar_verified_attribution && rev.scholar_display_name ? (
                        <span>
                          By <strong className="text-slate-800">{rev.scholar_display_name}</strong>
                        </span>
                      ) : (
                        <span>Verified Research Scholar</span>
                      )}
                    </div>
                    {pubDate && <span>{pubDate}</span>}
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {/* Sandboxed Privacy-Enhanced YouTube Player Modal (reused pattern from SupervisorTalksSection) */}
      <Modal
        isOpen={Boolean(activeVideoReview && activeVideoId)}
        onClose={() => setActiveVideoReview(null)}
        title={activeVideoReview?.title || 'Scholar Video Testimonial'}
      >
        {activeVideoReview && activeVideoId && (
          <div
            data-testid="public-review-video-modal"
            className="flex flex-col gap-3"
          >
            <div className="relative w-full aspect-video bg-black rounded-lg overflow-hidden">
              <iframe
                src={buildYouTubeEmbedUrl(activeVideoId)}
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
              <p className="text-xs text-slate-600 leading-relaxed m-0">
                {activeVideoReview.content}
              </p>
            )}

            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
              <div>
                {activeVideoReview.scholar_verified_attribution &&
                activeVideoReview.scholar_display_name ? (
                  <span>
                    Shared by{' '}
                    <strong className="text-slate-800">
                      {activeVideoReview.scholar_display_name}
                    </strong>
                  </span>
                ) : (
                  <span>Verified Research Scholar</span>
                )}
              </div>
              <a
                href={`https://www.youtube.com/watch?v=${encodeURIComponent(activeVideoId)}`}
                target="_blank"
                rel="noopener noreferrer"
                className="text-blue-700 font-semibold underline whitespace-nowrap"
              >
                Open on YouTube ↗
              </a>
            </div>
          </div>
        )}
      </Modal>
    </section>
  );
};

export default PublicScholarReviewsSection;
