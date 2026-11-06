"""ROI filtering on detection bboxes (worker helpers)."""

from worker.utils import filter_detections_by_roi

FRAME = (480, 640, 3)  # H, W, C style shape[0], shape[1] used in filter


def test_filter_roi_rect_keeps_center_inside() -> None:
    cfg = {"roi_rect": {"x": 0.5, "y": 0.5, "w": 0.5, "h": 0.5}}
    # bbox [x1,y1,x2,y2] pixels; center (550, 250) -> nx≈0.86, ny≈0.52 inside [0.5–1]×[0.5–1]
    dets = [{"bbox": [500, 200, 600, 300], "label": "in"}]
    out = filter_detections_by_roi(dets, FRAME, cfg)
    assert len(out) == 1


def test_filter_roi_rect_drops_outside() -> None:
    cfg = {"roi_rect": {"x": 0.0, "y": 0.0, "w": 0.3, "h": 0.3}}
    dets = [{"bbox": [500, 400, 600, 470], "label": "out"}]
    out = filter_detections_by_roi(dets, FRAME, cfg)
    assert out == []


def test_filter_roi_polygon_triangle() -> None:
    cfg = {
        "roi_polygon": [
            {"x": 0.0, "y": 0.0},
            {"x": 1.0, "y": 0.0},
            {"x": 0.5, "y": 1.0},
        ],
    }
    dets = [
        {"bbox": [300, 200, 340, 240], "label": "c"}
    ]  # center 320/640=0.5, 220/480≈0.46 — inside triangle lower region
    out = filter_detections_by_roi(dets, FRAME, cfg)
    assert len(out) == 1
