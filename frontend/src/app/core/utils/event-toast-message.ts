import { resolveApiMediaUrl } from './api-media-url';

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function escapeHtmlAttr(text: string): string {
  return escapeHtml(text).replace(/`/g, '&#96;');
}

/** Derive `/snapshots/{stem}_thumb.{ext}` from a snapshot path (matches backend). */
export function thumbnailPathForSnapshot(snapshotUrl: string | null | undefined): string | null {
  if (!snapshotUrl?.startsWith('/snapshots/')) return null;
  const name = snapshotUrl.slice('/snapshots/'.length);
  if (!name) return null;
  const dot = name.lastIndexOf('.');
  const thumbName =
    dot > 0 ? `${name.slice(0, dot)}_thumb.${name.slice(dot + 1)}` : `${name}_thumb.jpg`;
  return `/snapshots/${thumbName}`;
}

export function resolveEventSnapshotThumbUrl(
  snapshotUrl: string | null | undefined,
  snapshotThumbnailUrl?: string | null,
): string | null {
  const explicit = resolveApiMediaUrl(snapshotThumbnailUrl);
  if (explicit) return explicit;
  const thumbPath = thumbnailPathForSnapshot(snapshotUrl);
  return thumbPath ? resolveApiMediaUrl(thumbPath) : null;
}

export function resolveEventSnapshotFullUrl(snapshotUrl: string | null | undefined): string | null {
  return resolveApiMediaUrl(snapshotUrl);
}

export interface DetectionToastMessageParts {
  cameraLine: string;
  typeLine?: string;
  hintLine: string;
  snapshotUrl?: string | null;
  snapshotThumbnailUrl?: string | null;
  snapshotAlt: string;
}

/** HTML body for ngx-toastr detection alerts (`enableHtml: true`). */
export function buildDetectionToastHtml(parts: DetectionToastMessageParts): string {
  const thumb = resolveEventSnapshotThumbUrl(parts.snapshotUrl, parts.snapshotThumbnailUrl);
  const full = resolveEventSnapshotFullUrl(parts.snapshotUrl);
  const imgSrc = thumb || full;

  let mediaHtml = '';
  if (imgSrc) {
    const src = escapeHtmlAttr(imgSrc);
    const alt = escapeHtmlAttr(parts.snapshotAlt);
    const fallback =
      thumb && full && thumb !== full
        ? ` onerror="this.onerror=null;this.src='${escapeHtmlAttr(full)}';"`
        : '';
    mediaHtml = `<div class="cyber-toast-event-media"><img class="cyber-toast-event-thumb" src="${src}" alt="${alt}" loading="lazy" decoding="async"${fallback} /></div>`;
  }

  const lines: string[] = [];
  lines.push(
    `<p class="cyber-toast-event-line cyber-toast-event-line--camera">${escapeHtml(parts.cameraLine)}</p>`,
  );
  if (parts.typeLine?.trim()) {
    lines.push(
      `<p class="cyber-toast-event-line cyber-toast-event-line--type">${escapeHtml(parts.typeLine)}</p>`,
    );
  }
  lines.push(
    `<p class="cyber-toast-event-line cyber-toast-event-line--hint">${escapeHtml(parts.hintLine)}</p>`,
  );

  return `<div class="cyber-toast-event">${mediaHtml}<div class="cyber-toast-event-copy">${lines.join('')}</div></div>`;
}

export function detectionToastHasMedia(parts: Pick<DetectionToastMessageParts, 'snapshotUrl' | 'snapshotThumbnailUrl'>): boolean {
  return !!(resolveEventSnapshotThumbUrl(parts.snapshotUrl, parts.snapshotThumbnailUrl) ||
    resolveEventSnapshotFullUrl(parts.snapshotUrl));
}
