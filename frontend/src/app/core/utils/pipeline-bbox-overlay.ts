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
