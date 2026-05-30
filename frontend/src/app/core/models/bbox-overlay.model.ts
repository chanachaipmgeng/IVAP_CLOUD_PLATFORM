/**
 * Per-frame detection metadata for the smooth, client-rendered bounding-box
 * overlay. Sent by the worker on ``ai_vision:stream_meta:{pipeline_id}`` and
 * forwarded on ``/ws/stream/{pipeline_id}`` (text sidecar) or legacy
 * ``/ws/detections/{pipeline_id}``.
 *
 * Coordinates are normalized ``0..1`` against the source frame (top-left ``x``/
 * ``y`` + ``w``/``h``) so the overlay maps them onto the rendered, letterboxed
 * video regardless of display size.
 */
export interface BboxOverlayBox {
  /** Stable track id used to interpolate (grow/shrink/move) across frames. */
  id: number;
  x: number;
  y: number;
  w: number;
  h: number;
  label?: string;
  conf?: number;
  /** ``face_known`` | ``face_unknown`` | ``object`` */
  kind?: string;
  /** Hex color (e.g. ``#22c55e``). */
  color?: string;
}

export interface BboxOverlayFrame {
  /** Source frame width in pixels. */
  w: number;
  /** Source frame height in pixels. */
  h: number;
  /** Worker timestamp (epoch seconds). */
  ts: number;
  /** Whether the JPEG already has boxes drawn (overlay should stay hidden). */
  baked: boolean;
  /** Worker streams a clean JPEG (``bbox_overlay`` mode). */
  stream_clean?: boolean;
  /** Owning pipeline — client ignores metadata for other pipelines. */
  pipeline_id?: string;
  /** Primary model type for this pipeline (e.g. ``yolov8``, ``insightface``). */
  model_type?: string;
  /** True when boxes come from a fresh AI inference (not server-side extrapolation). */
  ai_snapshot?: boolean;
  boxes: BboxOverlayBox[];
}
