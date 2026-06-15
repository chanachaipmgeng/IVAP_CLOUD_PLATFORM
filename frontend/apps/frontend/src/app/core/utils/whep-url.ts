/**
 * Same-origin WHEP URL for MediaMTX (proxied as ``/mediamtx/`` in dev + nginx).
 * Avoids cross-origin fetch to port 8889 from ``ng serve`` / HTTPS frontends.
 */
export function buildPipelineWhepUrl(pipelineId: string): string {
  const id = (pipelineId ?? '').trim();
  if (!id) {
    return '';
  }
  if (typeof globalThis.location === 'undefined') {
    return `http://localhost:8889/${id}/whep`;
  }
  const encoded = encodeURIComponent(id);
  return `${globalThis.location.origin}/mediamtx/${encoded}/whep`;
}
