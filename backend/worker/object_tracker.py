"""Lightweight per-pipeline object tracker for smooth bounding-box overlays.

The inference loop runs AI at ``ai_fps`` (e.g. 5) while frames stream at
``target_fps`` (e.g. 15). Without tracking, the same raw bbox is repeated for a
few frames and then *jumps* to the next detection — boxes look jittery and never
"follow" the object between inferences.

This tracker keeps a **stable integer id** for each object across frames using
greedy IoU matching. Bounding boxes are sent at AI rate with minimal server-side
smoothing (default none); the frontend overlay interpolates each track smoothly
toward its latest target between inferences.

The module is pure-Python / NumPy-free so it imports cheaply and is unit
testable without the heavy worker dependencies (Ultralytics / InsightFace).
"""

from __future__ import annotations

from typing import Any

# A track that is not re-matched for this many *updates* is dropped. Detections
# only refresh at ``ai_fps`` so a small value keeps stale boxes from lingering.
DEFAULT_MAX_AGE = 5

# IoU below this is treated as "different object" during matching.
DEFAULT_IOU_THRESHOLD = 0.3

# When strict matching fails (YOLO jitter), reuse an orphaned track above this IoU
# so the client does not briefly draw two boxes for the same object at startup.
SOFT_IOU_REUSE = 0.12

# EMA factor applied to matched tracks (0 = frozen, 1 = no smoothing). Default
# 1.0 — the browser overlay owns temporal smoothing; double-smoothing adds lag.
DEFAULT_SMOOTHING = 1.0


def _iou(
    a: tuple[float, float, float, float], b: tuple[float, float, float, float]
) -> float:
    """Intersection-over-union of two ``(x1, y1, x2, y2)`` boxes."""
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1 = max(ax1, bx1)
    iy1 = max(ay1, by1)
    ix2 = min(ax2, bx2)
    iy2 = min(ay2, by2)
    iw = max(0.0, ix2 - ix1)
    ih = max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0.0:
        return 0.0
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    denom = area_a + area_b - inter
    if denom <= 0.0:
        return 0.0
    return inter / denom


def _detection_identity_key(det: dict[str, Any]) -> str | None:
    """A stable identity hint that should never share a track with others.

    Known faces keep their own track per matched user so two people swapping
    places do not inherit each other's id/label.
    """
    uid = det.get("matched_user_id")
    if uid:
        return f"user:{uid}"
    return None


class _Track:
    __slots__ = (
        "age",
        "box",
        "color",
        "confidence",
        "id",
        "identity",
        "kalman",
        "kind",
        "label",
        "predicted_box",
    )

    def __init__(
        self,
        track_id: int,
        box: tuple[float, float, float, float],
        det: dict[str, Any],
        kind: str,
        color: str,
    ) -> None:
        self.id = track_id
        self.box = box
        self.label = str(det.get("label") or "")
        self.confidence = _as_float(det.get("confidence"))
        self.kind = kind
        self.color = color
        self.age = 0
        self.identity = _detection_identity_key(det)
        self.kalman = BoundingBoxKalman(box)
        self.predicted_box = box


def _as_float(v: Any) -> float | None:
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _bbox_tuple(det: dict[str, Any]) -> tuple[float, float, float, float] | None:
    bbox = det.get("bbox")
    if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
        return None
    try:
        x1, y1, x2, y2 = (
            float(bbox[0]),
            float(bbox[1]),
            float(bbox[2]),
            float(bbox[3]),
        )
    except (TypeError, ValueError):
        return None
    if x2 < x1:
        x1, x2 = x2, x1
    if y2 < y1:
        y1, y2 = y2, y1
    return (x1, y1, x2, y2)


class KalmanFilter1D:
    __slots__ = ("p_vv", "p_xv", "p_xx", "v", "x")

    def __init__(self, init_x: float):
        self.x = init_x
        self.v = 0.0
        self.p_xx = 10.0
        self.p_vv = 10.0
        self.p_xv = 0.0

    def predict(self) -> float:
        self.x += self.v
        self.p_xx += 2 * self.p_xv + self.p_vv + 1.0  # Q_x = 1.0
        self.p_xv += self.p_vv
        self.p_vv += 0.1  # Q_v = 0.1
        return self.x

    def update(self, z: float, r: float = 10.0):
        y = z - self.x
        s = self.p_xx + r
        k_x = self.p_xx / s
        k_v = self.p_xv / s

        self.x += k_x * y
        self.v += k_v * y

        p_xx_new = (1.0 - k_x) * self.p_xx
        p_xv_new = (1.0 - k_x) * self.p_xv
        p_vv_new = self.p_vv - k_v * self.p_xv

        self.p_xx = p_xx_new
        self.p_xv = p_xv_new
        self.p_vv = p_vv_new


class BoundingBoxKalman:
    __slots__ = ("kf_cx", "kf_cy", "kf_h", "kf_w")

    def __init__(self, box: tuple[float, float, float, float]):
        x1, y1, x2, y2 = box
        self.kf_cx = KalmanFilter1D((x1 + x2) / 2.0)
        self.kf_cy = KalmanFilter1D((y1 + y2) / 2.0)
        self.kf_w = KalmanFilter1D(x2 - x1)
        self.kf_h = KalmanFilter1D(y2 - y1)

    def predict(self) -> tuple[float, float, float, float]:
        cx = self.kf_cx.predict()
        cy = self.kf_cy.predict()
        w = max(1.0, self.kf_w.predict())
        h = max(1.0, self.kf_h.predict())
        return (cx - w / 2.0, cy - h / 2.0, cx + w / 2.0, cy + h / 2.0)

    def update(self, box: tuple[float, float, float, float], r: float = 10.0):
        x1, y1, x2, y2 = box
        self.kf_cx.update((x1 + x2) / 2.0, r)
        self.kf_cy.update((y1 + y2) / 2.0, r)
        self.kf_w.update(x2 - x1, r)
        self.kf_h.update(y2 - y1, r)

    def get_box(self) -> tuple[float, float, float, float]:
        cx = self.kf_cx.x
        cy = self.kf_cy.x
        w = max(1.0, self.kf_w.x)
        h = max(1.0, self.kf_h.x)
        return (cx - w / 2.0, cy - h / 2.0, cx + w / 2.0, cy + h / 2.0)


def classify_detection(det: dict[str, Any]) -> tuple[str, str]:
    """Return ``(kind, hex_color)`` mirroring the worker's box-color logic.

    Faces are green (known) / red (unknown); other objects use an optional
    ``annotation_style`` override (``_override_bgr``) or a neutral cyan accent
    that matches the Cyber SOC theme.
    """
    label = str(det.get("label") or "")
    if label.startswith("face"):
        if det.get("matched_user"):
            return "face_known", "#22c55e"  # green
        return "face_unknown", "#ef4444"  # red
    ob = det.get("_override_bgr")
    if isinstance(ob, (list, tuple)) and len(ob) == 3:
        try:
            b, g, r = int(ob[0]), int(ob[1]), int(ob[2])
            return "object", f"#{r:02x}{g:02x}{b:02x}"
        except (TypeError, ValueError):
            pass
    return "object", "#22d3ee"  # cyan accent (theme default)


class ObjectTracker:
    """Greedy IoU tracker assigning stable ids; optional EMA (default off)."""

    def __init__(
        self,
        max_age: int = DEFAULT_MAX_AGE,
        iou_threshold: float = DEFAULT_IOU_THRESHOLD,
        smoothing: float = DEFAULT_SMOOTHING,
    ) -> None:
        self._tracks: list[_Track] = []
        self._next_id = 1
        self._max_age = max(1, int(max_age))
        self._iou_threshold = float(iou_threshold)
        self._smoothing = min(1.0, max(0.05, float(smoothing)))

    def update(self, detections: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Match ``detections`` to existing tracks and return active tracks.

        Each returned dict contains: ``id`` (int), ``bbox`` (pixel
        ``[x1, y1, x2, y2]`` smoothed), ``label``, ``confidence``, ``kind`` and
        ``color`` (hex). Coordinates stay in source-frame pixels — the metadata
        builder normalizes them against the frame size.
        """
        dets: list[tuple[tuple[float, float, float, float], dict[str, Any]]] = []
        for det in detections or []:
            box = _bbox_tuple(det)
            if box is None:
                continue
            dets.append((box, det))

        # Age every track up-front; matched ones reset to 0 below.
        for tr in self._tracks:
            tr.age += 1
            tr.predicted_box = tr.kalman.predict()

        used_tracks: set[int] = set()
        matched_det_idx: set[int] = set()

        # Build candidate (iou, det_idx, track) pairs and match greedily by IoU.
        candidates: list[tuple[float, int, _Track]] = []
        for di, (box, det) in enumerate(dets):
            ident = _detection_identity_key(det)
            for tr in self._tracks:
                # Identity-locked tracks (known faces) only match same identity.
                if tr.identity is not None or ident is not None:
                    if tr.identity != ident:
                        continue
                iou = _iou(box, tr.predicted_box)
                if iou >= self._iou_threshold or (
                    ident is not None and tr.identity == ident
                ):
                    candidates.append((iou, di, tr))
        candidates.sort(key=lambda c: c[0], reverse=True)

        for _score, di, tr in candidates:
            if di in matched_det_idx or tr.id in used_tracks:
                continue
            matched_det_idx.add(di)
            used_tracks.add(tr.id)
            box, det = dets[di]
            self._apply_smoothed(tr, box, det)

        # Unmatched detections: try soft-reuse of an orphaned track before minting a new id.
        for di, (box, det) in enumerate(dets):
            if di in matched_det_idx:
                continue
            best_tr: _Track | None = None
            best_iou = 0.0
            for tr in self._tracks:
                if tr.id in used_tracks:
                    continue
                iou = _iou(box, tr.predicted_box)
                if iou > best_iou:
                    best_iou = iou
                    best_tr = tr
            if best_tr is not None and best_iou >= SOFT_IOU_REUSE:
                matched_det_idx.add(di)
                used_tracks.add(best_tr.id)
                self._apply_smoothed(best_tr, box, det)
                continue
            kind, color = classify_detection(det)
            tr = _Track(self._next_id, box, det, kind, color)
            self._next_id += 1
            self._tracks.append(tr)
            used_tracks.add(tr.id)

        # Drop tracks unseen for too long.
        self._tracks = [t for t in self._tracks if t.age <= self._max_age]

        return [
            {
                "id": t.id,
                "bbox": [t.box[0], t.box[1], t.box[2], t.box[3]],
                "label": t.label,
                "confidence": t.confidence,
                "kind": t.kind,
                "color": t.color,
            }
            for t in self._tracks
            if t.age == 0
        ]

    def _apply_smoothed(
        self,
        tr: _Track,
        box: tuple[float, float, float, float],
        det: dict[str, Any],
    ) -> None:
        # map smoothing factor to measurement noise R
        # higher smoothing (e.g. 0.1) -> higher R (trust prediction more)
        # lower smoothing (e.g. 1.0) -> lower R (trust measurement more)
        r = max(1.0, 50.0 * (1.0 - self._smoothing))
        tr.kalman.update(box, r=r)
        tr.box = tr.kalman.get_box()
        tr.age = 0
        tr.label = str(det.get("label") or tr.label)
        conf = _as_float(det.get("confidence"))
        if conf is not None:
            tr.confidence = conf
        tr.kind, tr.color = classify_detection(det)
        tr.identity = _detection_identity_key(det) or tr.identity


def build_detection_metadata(
    tracks: list[dict[str, Any]],
    frame_w: int,
    frame_h: int,
    *,
    timestamp: float,
    baked: bool = False,
    pipeline_id: str | None = None,
    model_type: str | None = None,
    ai_snapshot: bool = True,
) -> dict[str, Any]:
    """Build the compact, normalized JSON payload streamed to the frontend.

    Boxes are normalized to ``0..1`` as ``x``/``y`` (top-left) + ``w``/``h`` so
    the client can map them onto the rendered (letterboxed) video regardless of
    display size. ``baked`` tells the client whether boxes are already drawn on
    the JPEG (so it should not double-draw the overlay).
    """
    w = float(frame_w) if frame_w else 0.0
    h = float(frame_h) if frame_h else 0.0
    boxes: list[dict[str, Any]] = []
    if w > 0 and h > 0:
        for t in tracks:
            x1, y1, x2, y2 = t["bbox"]
            nx = max(0.0, min(1.0, x1 / w))
            ny = max(0.0, min(1.0, y1 / h))
            nw = max(0.0, min(1.0, (x2 - x1) / w))
            nh = max(0.0, min(1.0, (y2 - y1) / h))
            if nw <= 0.0 or nh <= 0.0:
                continue
            box: dict[str, Any] = {
                "id": int(t["id"]),
                "x": round(nx, 5),
                "y": round(ny, 5),
                "w": round(nw, 5),
                "h": round(nh, 5),
                "label": t.get("label") or "",
                "kind": t.get("kind") or "object",
                "color": t.get("color") or "#22d3ee",
            }
            conf = t.get("confidence")
            if conf is not None:
                box["conf"] = round(float(conf), 4)
            boxes.append(box)
    payload: dict[str, Any] = {
        "w": int(frame_w),
        "h": int(frame_h),
        "ts": round(float(timestamp), 3),
        "baked": bool(baked),
        "stream_clean": not bool(baked),
        "boxes": boxes,
    }
    if pipeline_id:
        payload["pipeline_id"] = str(pipeline_id)
    if model_type:
        payload["model_type"] = str(model_type)
    payload["ai_snapshot"] = bool(ai_snapshot)
    return payload


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, v))


def compute_track_velocities(
    prev_payload: dict[str, Any] | None,
    prev_ts: float,
    new_payload: dict[str, Any],
    new_ts: float,
) -> dict[int, dict[str, float]]:
    """Normalized bbox velocity (units per second) from consecutive AI snapshots."""
    if not prev_payload or prev_ts <= 0 or new_ts <= prev_ts:
        return {}
    dt = max(0.04, new_ts - prev_ts)
    prev_by_id = {int(b["id"]): b for b in prev_payload.get("boxes", []) if "id" in b}
    velocities: dict[int, dict[str, float]] = {}
    for box in new_payload.get("boxes", []):
        bid = int(box["id"])
        old = prev_by_id.get(bid)
        if old is None:
            continue
        velocities[bid] = {
            "vx": (float(box["x"]) - float(old["x"])) / dt,
            "vy": (float(box["y"]) - float(old["y"])) / dt,
            "vw": (float(box["w"]) - float(old["w"])) / dt,
            "vh": (float(box["h"]) - float(old["h"])) / dt,
        }
    return velocities


def extrapolate_metadata_payload(
    base_payload: dict[str, Any],
    base_ts: float,
    now: float,
    velocities: dict[int, dict[str, float]],
    *,
    max_dt: float = 0.5,
) -> dict[str, Any]:
    """Linearly advance boxes from the last AI snapshot toward ``now``."""
    dt = min(max_dt, max(0.0, now - base_ts))
    new_boxes: list[dict[str, Any]] = []
    for box in base_payload.get("boxes", []):
        bid = int(box["id"])
        v = velocities.get(bid, {})
        x = float(box["x"]) + v.get("vx", 0.0) * dt
        y = float(box["y"]) + v.get("vy", 0.0) * dt
        w = float(box["w"]) + v.get("vw", 0.0) * dt
        h = float(box["h"]) + v.get("vh", 0.0) * dt
        nb = dict(box)
        nb["x"] = round(_clamp01(x), 5)
        nb["y"] = round(_clamp01(y), 5)
        nb["w"] = round(max(0.01, min(1.0, w)), 5)
        nb["h"] = round(max(0.01, min(1.0, h)), 5)
        new_boxes.append(nb)
    return {
        **base_payload,
        "ts": round(float(now), 3),
        "boxes": new_boxes,
    }
