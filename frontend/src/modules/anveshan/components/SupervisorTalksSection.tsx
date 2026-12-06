import React, { useMemo, useState } from 'react';
import { EmptyState, Modal } from '@vyasa/ui';
import { SupervisorTalkItem } from '../types/publicRepository';
import {
  buildYouTubeEmbedUrl,
  buildYouTubeThumbnailUrl,
  extractYouTubeVideoId,
  getTalkEntryTypeLabel,
} from '../utils/youtube';

type TalkFilter = 'ALL' | 'INVITED_TALK' | 'LECTURE';

interface SupervisorTalksSectionProps {
  talks: SupervisorTalkItem[];
}

function formatTalkDate(isoDate: string): string {
  if (!isoDate) return '';
  const parsed = new Date(`${isoDate}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return isoDate;
  return parsed.toLocaleDateString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  });
}

export const SupervisorTalksSection: React.FC<SupervisorTalksSectionProps> = ({ talks }) => {
  const [filter, setFilter] = useState<TalkFilter>('ALL');
  const [activeVideoTalk, setActiveVideoTalk] = useState<SupervisorTalkItem | null>(null);
  const [failedThumbs, setFailedThumbs] = useState<Record<string, boolean>>({});

  const sortedTalks = useMemo(
    () =>
      [...(talks || [])].sort((a, b) =>
        (b.event_date || '').localeCompare(a.event_date || '')
      ),
    [talks]
  );

  const invitedTalks = useMemo(
    () => sortedTalks.filter((t) => t.entry_type === 'INVITED_TALK'),
    [sortedTalks]
  );
  const lectures = useMemo(
    () => sortedTalks.filter((t) => t.entry_type === 'LECTURE'),
    [sortedTalks]
  );

  const activeVideoId = activeVideoTalk
    ? activeVideoTalk.youtube_video_id || extractYouTubeVideoId(activeVideoTalk.youtube_url)
    : null;

  const renderCard = (talk: SupervisorTalkItem) => {
    const videoId = talk.youtube_video_id || extractYouTubeVideoId(talk.youtube_url);
    const thumbFailed = Boolean(failedThumbs[talk.id]);
    const badgeLabel = getTalkEntryTypeLabel(talk.entry_type);

    return (
      <article
        key={talk.id}
        data-testid={`talk-card-${talk.id}`}
        style={{
          borderRadius: '12px',
          border: '1px solid #e2e8f0',
          background: '#ffffff',
          overflow: 'hidden',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
          boxShadow: '0 1px 2px rgba(15, 23, 42, 0.04)',
        }}
      >
        {videoId ? (
          <div
            style={{
              position: 'relative',
              width: '100%',
              aspectRatio: '16 / 9',
              background: '#0f172a',
              overflow: 'hidden',
            }}
          >
            {!thumbFailed ? (
              <img
                src={buildYouTubeThumbnailUrl(videoId)}
                alt={`Video thumbnail for ${talk.title}`}
                loading="lazy"
                style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }}
                onError={() =>
                  setFailedThumbs((prev) => ({ ...prev, [talk.id]: true }))
                }
              />
            ) : (
              <div
                style={{
                  width: '100%',
                  height: '100%',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  background: '#1e293b',
                  color: '#e2e8f0',
                  fontSize: '0.78rem',
                  padding: '0 0.75rem',
                  textAlign: 'center',
                }}
              >
                YouTube Recording Available
              </div>
            )}
            <button
              type="button"
              aria-label={`Play video: ${talk.title}`}
              onClick={() => setActiveVideoTalk(talk)}
              style={{
                position: 'absolute',
                inset: 0,
                width: '100%',
                height: '100%',
                border: 'none',
                padding: 0,
                background: 'rgba(15, 23, 42, 0.32)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                cursor: 'pointer',
              }}
            >
              <span
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.45rem',
                  borderRadius: '9999px',
                  background: 'rgba(255, 255, 255, 0.95)',
                  color: '#0f172a',
                  padding: '0.45rem 0.9rem',
                  fontSize: '0.78rem',
                  fontWeight: 700,
                  boxShadow: '0 4px 12px rgba(15, 23, 42, 0.28)',
                }}
              >
                <svg
                  width="14"
                  height="14"
                  viewBox="0 0 24 24"
                  fill="currentColor"
                  aria-hidden="true"
                >
                  <path d="M8 5v14l11-7z" />
                </svg>
                Watch Recording
              </span>
            </button>
          </div>
        ) : (
          <div style={{ padding: '0.75rem 1rem 0' }}>
            <span
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                borderRadius: '6px',
                background: '#f1f5f9',
                color: '#475569',
                padding: '0.2rem 0.55rem',
                fontSize: '0.7rem',
                fontWeight: 600,
              }}
            >
              Academic Record (No Video Attached)
            </span>
          </div>
        )}

        <div
          style={{
            padding: '0.9rem 1rem',
            flex: 1,
            display: 'flex',
            flexDirection: 'column',
            gap: '0.45rem',
          }}
        >
          <div
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: '0.5rem',
            }}
          >
            <span
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                borderRadius: '9999px',
                padding: '0.18rem 0.6rem',
                fontSize: '0.7rem',
                fontWeight: 600,
                border:
                  talk.entry_type === 'INVITED_TALK'
                    ? '1px solid #bfdbfe'
                    : '1px solid #99f6e4',
                background:
                  talk.entry_type === 'INVITED_TALK' ? '#eff6ff' : '#f0fdfa',
                color:
                  talk.entry_type === 'INVITED_TALK' ? '#1e40af' : '#115e59',
              }}
            >
              {badgeLabel}
            </span>
            <time
              dateTime={talk.event_date}
              style={{ fontSize: '0.75rem', fontWeight: 500, color: '#64748b' }}
            >
              {formatTalkDate(talk.event_date)}
            </time>
          </div>

          <h4
            style={{
              margin: 0,
              fontSize: '0.92rem',
              fontWeight: 700,
              color: '#0f172a',
              lineHeight: 1.35,
            }}
          >
            {talk.title}
          </h4>

          {(talk.organizer || talk.venue) && (
            <div style={{ fontSize: '0.78rem', color: '#475569', lineHeight: 1.45 }}>
              {talk.organizer && (
                <div>
                  <strong style={{ color: '#334155' }}>Organizer:</strong> {talk.organizer}
                </div>
              )}
              {talk.venue && (
                <div>
                  <strong style={{ color: '#334155' }}>Event / Venue:</strong> {talk.venue}
                </div>
              )}
            </div>
          )}

          {talk.description && (
            <p
              style={{
                margin: 0,
                fontSize: '0.78rem',
                color: '#475569',
                lineHeight: 1.5,
              }}
            >
              {talk.description}
            </p>
          )}
        </div>
      </article>
    );
  };

  const renderGroup = (heading: string, items: SupervisorTalkItem[]) => {
    if (items.length === 0) return null;
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
        <h3 className="anveshan-portfolio-section-title" style={{ margin: 0 }}>
          {heading} ({items.length})
        </h3>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {items.map(renderCard)}
        </div>
      </div>
    );
  };

  const showInvited = filter === 'ALL' || filter === 'INVITED_TALK';
  const showLectures = filter === 'ALL' || filter === 'LECTURE';
  const hasVisible =
    (showInvited && invitedTalks.length > 0) ||
    (showLectures && lectures.length > 0);

  return (
    <section
      className="anveshan-portfolio-section-card"
      data-testid="public-talks-section"
      style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}
    >
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '0.65rem',
          borderBottom: '1px solid #e2e8f0',
          paddingBottom: '0.75rem',
        }}
      >
        <div
          role="group"
          aria-label="Filter talks and lectures"
          style={{ display: 'flex', flexWrap: 'wrap', gap: '0.45rem' }}
        >
          {(
            [
              { id: 'ALL', label: `All (${sortedTalks.length})` },
              { id: 'INVITED_TALK', label: `Invited Talks (${invitedTalks.length})` },
              { id: 'LECTURE', label: `Lectures (${lectures.length})` },
            ] as const
          ).map((btn) => {
            const active = filter === btn.id;
            return (
              <button
                key={btn.id}
                type="button"
                aria-pressed={active}
                onClick={() => setFilter(btn.id)}
                style={{
                  padding: '0.4rem 0.8rem',
                  borderRadius: '6px',
                  fontSize: '0.78rem',
                  fontWeight: 600,
                  border: active ? '1px solid #0f2b48' : '1px solid #cbd5e1',
                  background: active ? '#0f2b48' : '#ffffff',
                  color: active ? '#ffffff' : '#334155',
                  cursor: 'pointer',
                }}
              >
                {btn.label}
              </button>
            );
          })}
        </div>
      </div>

      {hasVisible ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
          {showInvited && renderGroup('Invited Talks', invitedTalks)}
          {showLectures && renderGroup('Lectures', lectures)}
        </div>
      ) : (
        <EmptyState
          title="No invited talks or lectures"
          description={
            sortedTalks.length === 0
              ? 'Invited talks and academic lectures will appear here once added by the supervisor.'
              : 'No entries match the selected filter.'
          }
        />
      )}

      <Modal
        isOpen={Boolean(activeVideoTalk && activeVideoId)}
        onClose={() => setActiveVideoTalk(null)}
        title={activeVideoTalk?.title || 'Video Player'}
      >
        {activeVideoTalk && activeVideoId && (
          <div
            data-testid="talk-video-modal"
            style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}
          >
            <div
              style={{
                position: 'relative',
                width: '100%',
                paddingBottom: '56.25%',
                background: '#000000',
                borderRadius: '8px',
                overflow: 'hidden',
              }}
            >
              <iframe
                src={buildYouTubeEmbedUrl(activeVideoId)}
                title={activeVideoTalk.title}
                loading="lazy"
                referrerPolicy="strict-origin-when-cross-origin"
                sandbox="allow-scripts allow-same-origin allow-presentation allow-popups allow-popups-to-escape-sandbox"
                allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                allowFullScreen
                style={{
                  position: 'absolute',
                  inset: 0,
                  width: '100%',
                  height: '100%',
                  border: 0,
                }}
              />
            </div>
            <div
              style={{
                display: 'flex',
                flexWrap: 'wrap',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: '0.5rem',
                fontSize: '0.78rem',
                color: '#475569',
              }}
            >
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
                <strong style={{ color: '#0f172a' }}>
                  {getTalkEntryTypeLabel(activeVideoTalk.entry_type)}
                </strong>
                <span>Date: {formatTalkDate(activeVideoTalk.event_date)}</span>
                {activeVideoTalk.organizer && <span>• {activeVideoTalk.organizer}</span>}
                {activeVideoTalk.venue && <span>• {activeVideoTalk.venue}</span>}
              </div>
              <a
                href={`https://www.youtube.com/watch?v=${encodeURIComponent(activeVideoId)}`}
                target="_blank"
                rel="noopener noreferrer"
                style={{
                  color: '#1d4ed8',
                  fontWeight: 600,
                  textDecoration: 'underline',
                  whiteSpace: 'nowrap',
                }}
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
