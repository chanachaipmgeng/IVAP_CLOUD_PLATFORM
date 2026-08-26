/**
 * Max concurrent live JPEG/WebRTC players in multi-slot UIs
 * (pipelines grid, Command Center sidebar, Video Wall).
 * Extra slots should use still previews to avoid WS fanout storms.
 */
export const MAX_CONCURRENT_LIVE_PLAYERS = 4;

/** Indices of filled wall slots that may mount a live player (first N by order). */
export function liveSlotIndices(
  slotIds: readonly string[],
  max: number = MAX_CONCURRENT_LIVE_PLAYERS,
): Set<number> {
  const filled: number[] = [];
  slotIds.forEach((id, idx) => {
    if (id && String(id).trim()) filled.push(idx);
  });
  return new Set(filled.slice(0, max));
}
