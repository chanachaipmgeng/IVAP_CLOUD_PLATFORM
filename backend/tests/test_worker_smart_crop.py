"""Smart-crop helpers on full-frame vs crop coordinates."""

import numpy as np

from worker.utils import (
    crop_frame_around_bbox,
    offset_detection_bboxes,
    pick_best_bbox_for_crop,
)


def test_pick_best_bbox_prefers_higher_confidence() -> None:
    dets = [
        {"label": "person", "confidence": 0.5, "bbox": [0, 0, 10, 10]},
        {"label": "person", "confidence": 0.9, "bbox": [100, 100, 200, 200]},
    ]
    b = pick_best_bbox_for_crop(dets, {"person"})
    assert b == [100.0, 100.0, 200.0, 200.0]


def test_crop_and_offset_round_trip() -> None:
    frame = np.zeros((100, 200, 3), dtype=np.uint8)
    bbox = [80.0, 40.0, 120.0, 60.0]
    crop, (ox, oy) = crop_frame_around_bbox(frame, bbox, 0.1)
    assert crop.shape[0] > 0 and crop.shape[1] > 0
    dets = [{"bbox": [5.0, 5.0, 15.0, 15.0], "label": "x"}]
    offset_detection_bboxes(dets, ox, oy)
    assert len(dets[0]["bbox"]) == 4
