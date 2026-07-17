/** Live hub section routes (not a pipeline UUID stream). */
const LIVE_HUB_SEGMENTS = new Set(['overview', 'wall', 'playback']);

/** ``/app/live/{pipelineId}`` — single-pipeline stream (sidebar highlights Pipelines). */
export function isLivePipelineStreamUrl(url: string): boolean {
  const path = url.split('?')[0];
  const m = path.match(/^\/app\/live\/([^/]+)$/);
  if (!m) return false;
  return !LIVE_HUB_SEGMENTS.has(m[1]);
}

/** Live monitor hub pages (overview / wall / playback). */
export function isLiveHubSectionUrl(url: string): boolean {
  const path = url.split('?')[0];
  if (path === '/app/live') return true;
  const m = path.match(/^\/app\/live\/([^/]+)$/);
  return m !== null && LIVE_HUB_SEGMENTS.has(m[1]);
}
