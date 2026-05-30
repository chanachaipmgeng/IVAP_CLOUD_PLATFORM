import { PipelineResponse } from '../models';

/** Whether the smooth client bbox overlay should render for a pipeline live view. */
export function pipelineBboxOverlayEnabled(
  pipeline: PipelineResponse | null | undefined,
  clientFeatureOn: boolean,
  streamMode: 'websocket' | 'webrtc' = 'websocket',
): boolean {
  if (streamMode !== 'websocket' || !clientFeatureOn) {
    return false;
  }
  return pipeline?.ai_config?.['bbox_overlay'] !== false;
}
