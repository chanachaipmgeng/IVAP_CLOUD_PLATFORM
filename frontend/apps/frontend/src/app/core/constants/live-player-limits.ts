/**
 * Max concurrent live JPEG/WebRTC players in multi-slot UIs
 * (pipelines grid, Command Center sidebar, Video Wall).
 * Extra slots should use still previews to avoid WS fanout storms.
 */
export const MAX_CONCURRENT_LIVE_PLAYERS = 4;
