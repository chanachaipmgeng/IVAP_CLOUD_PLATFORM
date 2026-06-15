import { PipelineResponse } from '../models';

/**
 * Whether the smooth client bbox overlay should render for a pipeline live view.
 *
 * Renders in BOTH stream modes: the media-player wires `app-bbox-overlay` over
 * the WS canvas (multiplexed metadata) AND over the WebRTC native video
 * (`/ws/detections` + `webrtc-video-surface` dimensions for letterbox sync).
 * `streamMode` is kept for call-site compatibility but no longer gates rendering.
 */
export function pipelineBboxOverlayEnabled(
  pipeline: PipelineResponse | null | undefined,
  clientFeatureOn: boolean,
  _streamMode: 'websocket' | 'webrtc' = 'websocket',
): boolean {
  return !!clientFeatureOn && !!pipeline;
}

/** Default delay (ms) applied to the bbox overlay metadata in WebRTC mode. */
export const DEFAULT_WEBRTC_OVERLAY_DELAY_MS = 400;

/**
 * Delay (ms) to hold detection metadata before drawing it over the WebRTC video,
 * compensating for WebRTC's extra video latency so the box tracks the *displayed*
 * (delayed) frame. Per-pipeline override via `ai_config.webrtc_overlay_delay_ms`;
 * falls back to {@link DEFAULT_WEBRTC_OVERLAY_DELAY_MS}. Clamped to [0, 2000].
 */
export function webrtcOverlayDelayMs(
  pipeline: PipelineResponse | null | undefined,
): number {
  const raw = (pipeline?.ai_config as Record<string, unknown> | undefined)?.[
    'webrtc_overlay_delay_ms'
  ];
  const n = typeof raw === 'number' ? raw : Number(raw);
  return Number.isFinite(n) && n >= 0
    ? Math.min(2000, n)
    : DEFAULT_WEBRTC_OVERLAY_DELAY_MS;
}
