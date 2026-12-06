import { TalkEntryType } from '../types/publicRepository';

const YOUTUBE_VIDEO_ID_RE = /^[A-Za-z0-9_-]{11}$/;
const YOUTUBE_ALLOWED_HOSTS = new Set([
  'youtube.com',
  'www.youtube.com',
  'm.youtube.com',
  'youtu.be',
]);

/**
 * Extract a validated 11-character YouTube video ID from supported URL formats:
 * - youtube.com/watch?v=VIDEO_ID
 * - youtu.be/VIDEO_ID
 * - youtube.com/embed/VIDEO_ID
 * - youtube.com/shorts/VIDEO_ID
 */
export function extractYouTubeVideoId(url?: string | null): string | null {
  const cleaned = (url || '').trim();
  if (!cleaned) return null;

  let parsed: URL;
  try {
    parsed = new URL(cleaned);
  } catch {
    return null;
  }

  if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
    return null;
  }

  const host = parsed.hostname.toLowerCase();
  if (!YOUTUBE_ALLOWED_HOSTS.has(host)) {
    return null;
  }

  const parts = parsed.pathname.split('/').filter(Boolean);
  let videoId: string | null = null;

  if (host === 'youtu.be') {
    if (parts.length === 1) {
      videoId = parts[0];
    }
  } else if (parts.length === 1 && parts[0] === 'watch') {
    const vVals = parsed.searchParams.getAll('v');
    if (vVals.length === 1) {
      videoId = vVals[0];
    }
  } else if (parts.length === 2 && (parts[0] === 'embed' || parts[0] === 'shorts')) {
    videoId = parts[1];
  }

  return videoId && YOUTUBE_VIDEO_ID_RE.test(videoId) ? videoId : null;
}

export function isValidYouTubeUrl(url?: string | null): boolean {
  const cleaned = (url || '').trim();
  if (!cleaned) return true; // Optional field
  return extractYouTubeVideoId(cleaned) !== null;
}

export function buildYouTubeEmbedUrl(videoId: string): string {
  return `https://www.youtube-nocookie.com/embed/${encodeURIComponent(videoId)}?rel=0`;
}

export function buildYouTubeThumbnailUrl(videoId: string): string {
  return `https://i.ytimg.com/vi/${encodeURIComponent(videoId)}/hqdefault.jpg`;
}

export function getTalkEntryTypeLabel(entryType: TalkEntryType): string {
  return entryType === 'INVITED_TALK' ? 'Invited Talk' : 'Lecture';
}
