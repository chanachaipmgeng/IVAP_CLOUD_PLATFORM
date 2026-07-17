/** Matches backend ``browser://{uuid}`` camera stream_url. */

const BROWSER_PREFIX = 'browser://';

export function parseBrowserFeedId(streamUrl: string | null | undefined): string | null {
  if (!streamUrl) return null;
  const s = streamUrl.trim();
  if (!s.toLowerCase().startsWith(BROWSER_PREFIX)) return null;
  const rest = s.slice(BROWSER_PREFIX.length).trim();
  if (!/^[0-9a-f-]{36}$/i.test(rest)) return null;
  return rest;
}

export function browserIngestPath(feedId: string): string {
  return `/app/cameras/ingest/${feedId}`;
}
