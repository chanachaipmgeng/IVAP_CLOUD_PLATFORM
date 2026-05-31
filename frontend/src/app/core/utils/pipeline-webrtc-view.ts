import { PipelineResponse } from '../models';

/** True when the camera uses browser ingest (webcam on this machine). */
export function isBrowserCameraPipeline(
  pipeline: PipelineResponse | null | undefined,
): boolean {
  if (!pipeline) {
    return false;
  }
  const proto = (pipeline.camera_protocol ?? '').toLowerCase();
  if (proto === 'browser') {
    return true;
  }
  return (pipeline.camera_stream_url ?? '').toLowerCase().trim().startsWith('browser://');
}

/**
 * WebRTC/WHEP is for worker → MediaMTX RTSP paths only.
 * Browser webcam pipelines must stay on WebSocket canvas + inline ingest.
 */
export function pipelineSupportsWebRtcView(
  pipeline: PipelineResponse | null | undefined,
  mediamtxPublishEnabled: boolean,
): boolean {
  if (!mediamtxPublishEnabled || !pipeline) {
    return false;
  }
  // Previously restricted browser webcam to WebSocket only, but WebRTC is fully supported 
  // via the worker's MediaMTXPublisher.
  return true;
}
 
