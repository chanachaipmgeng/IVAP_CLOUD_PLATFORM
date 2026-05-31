import { PipelineResponse } from '../models';

/** Whether the smooth client bbox overlay should render for a pipeline live view. */
export function pipelineBboxOverlayEnabled(
  pipeline: PipelineResponse | null | undefined,
  clientFeatureOn: boolean,
  streamMode: 'websocket' | 'webrtc' = 'websocket',
): boolean {
  return streamMode === 'websocket' && !!clientFeatureOn && !!pipeline;
}
