"""Worker utils — thin re-export facade (split into annotation/detection/media/schedule)."""

from __future__ import annotations

from worker.utils_annotation import (  # noqa: F401
    _annotation_font,
    _box_color_for_det,
    _load_annotation_font,
    _pick_box_color,
    apply_annotation_overrides,
    draw_bounding_boxes,
    frame_to_base64,
    frame_to_bytes,
)
from worker.utils_detection import (  # noqa: F401
    _EVENT_TYPE_CODE_DENY,
    _EVENT_TYPE_CODE_RE,
    _bbox_center_normalized,
    _event_label_filter,
    _event_label_key,
    _object_label_allows_event,
    _per_algorithm_event_thresholds,
    crop_frame_around_bbox,
    derive_non_face_event_type,
    detections_triggering_event,
    filter_detections_by_labels,
    filter_detections_by_roi,
    offset_detection_bboxes,
    pick_best_bbox_for_crop,
    point_in_polygon,
    should_trigger_event,
)
from worker.utils_media import (  # noqa: F401
    FPSLimiter,
    FrameRingBuffer,
    _normalize_clip_frames,
    _write_clip_ffmpeg,
    write_clip,
)
from worker.utils_schedule import is_within_schedule

__all__ = [
    "FPSLimiter",
    "FrameRingBuffer",
    "apply_annotation_overrides",
    "crop_frame_around_bbox",
    "derive_non_face_event_type",
    "detections_triggering_event",
    "draw_bounding_boxes",
    "filter_detections_by_labels",
    "filter_detections_by_roi",
    "frame_to_base64",
    "frame_to_bytes",
    "is_within_schedule",
    "offset_detection_bboxes",
    "pick_best_bbox_for_crop",
    "point_in_polygon",
    "should_trigger_event",
    "write_clip",
]
