import base64
import logging
import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from functools import lru_cache
from typing import Any

import cv2

logger = logging.getLogger(__name__)
import numpy as np
from PIL import Image, ImageDraw, ImageFont


@lru_cache(maxsize=16)
def _load_annotation_font(font_path: str, font_size: int) -> ImageFont.FreeTypeFont:
    """Cache the overlay font per (path, size).

    ``draw_bounding_boxes`` runs in the realtime loop; loading the TTF from disk
    on every frame (across every pipeline) is needless I/O + parse. The set of
    sizes is tiny (a handful of frame resolutions), so an LRU cache collapses it
    to one load per size.
    """
    try:
        return ImageFont.truetype(font_path, font_size)
    except Exception:
        return ImageFont.load_default()


def frame_to_bytes(frame: np.ndarray, quality: int = 80) -> bytes:
    _, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return buffer.tobytes()


def frame_to_base64(frame: np.ndarray) -> str:
    return base64.b64encode(frame_to_bytes(frame)).decode("utf-8")


def _pick_box_color(
    det: dict[str, Any], default: tuple[int, int, int]
) -> tuple[int, int, int]:
    """Green for known faces, red for unknown, default for other detections."""
    label = det.get("label", "")
    if not label.startswith("face"):
        return default
    if det.get("matched_user"):
        return (0, 220, 0)  # green – known
    return (0, 0, 220)  # red – unknown


def _box_color_for_det(
    det: dict[str, Any],
    default: tuple[int, int, int],
) -> tuple[int, int, int]:
    """
    Face detections always use known/unknown face colors. Other classes may use
    ``_override_bgr`` from ``apply_annotation_overrides`` / ``annotation_style``.
    """
    label = str(det.get("label") or "")
    if label.startswith("face"):
        return _pick_box_color(det, default)
    ob = det.get("_override_bgr")
    if ob is not None and isinstance(ob, (list, tuple)) and len(ob) == 3:
        try:
            return (int(ob[0]), int(ob[1]), int(ob[2]))
        except (TypeError, ValueError):
            pass
    return _pick_box_color(det, default)


def apply_annotation_overrides(
    detections: list[dict[str, Any]],
    ai_config: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """
    Copy detections and apply ``ai_config.annotation_style`` (by_algorithm_code, by_label).
    Face-tagged detections are unchanged (worker keeps face color logic).
    """
    if not detections:
        return []
    if not ai_config:
        return [dict(d) for d in detections]
    style = ai_config.get("annotation_style")
    if not style or not isinstance(style, dict):
        return [dict(d) for d in detections]
    by_label = style.get("by_label") or {}
    by_code = style.get("by_algorithm_code") or {}
    if not isinstance(by_label, dict):
        by_label = {}
    if not isinstance(by_code, dict):
        by_code = {}
    by_label_ci: dict[str, Any] = {
        k.casefold(): v for k, v in by_label.items() if isinstance(k, str) and k.strip()
    }
    out: list[dict[str, Any]] = []
    for d in detections:
        d2 = dict(d)
        label = str(d2.get("label") or "")
        if label.startswith("face"):
            out.append(d2)
            continue
        spec = None
        ac = d2.get("algorithm_code")
        if isinstance(ac, str) and ac in by_code:
            spec = by_code[ac]
        elif label and label in by_label:
            spec = by_label[label]
        elif label:
            spec = by_label_ci.get(label.casefold())
        if spec and isinstance(spec, dict):
            lab = spec.get("label")
            if isinstance(lab, str) and lab:
                d2["label"] = lab
            bgr = spec.get("bgr")
            if isinstance(bgr, (list, tuple)) and len(bgr) == 3:
                try:
                    d2["_override_bgr"] = (int(bgr[0]), int(bgr[1]), int(bgr[2]))
                except (TypeError, ValueError):
                    pass
        out.append(d2)
    return out


def _annotation_font(
    frame_h: int,
    frame_w: int,
) -> tuple[float, int, int]:
    """
    Scale label font with frame size. Fixed 0.6 is unreadable on 1080p+;
    also bump stroke so thin anti-aliased text stays legible.
    """
    m = min(frame_h, frame_w) if frame_h > 0 and frame_w > 0 else 640
    scale = 0.38 * (m / 256.0)
    font_scale = max(0.55, min(1.25, float(scale)))
    font_thickness = max(1, min(3, round(font_scale * 1.6)))
    pad = max(4, int(3 + font_scale * 2))
    return font_scale, font_thickness, pad


def draw_bounding_boxes(
    frame: np.ndarray,
    detections: list[dict[str, Any]],
    box_color: tuple[int, int, int] = (0, 255, 0),
    thickness: int = 2,
) -> np.ndarray:
    if not detections:
        return frame.copy()

    fh, fw = int(frame.shape[0]), int(frame.shape[1])
    font_scale, _, vpad = _annotation_font(fh, fw)

    # วาดเฉพาะกรอบด้วย cv2 เพราะเร็วและเส้นคมชัดกว่า
    annotated = frame.copy()
    line_type = cv2.LINE_AA
    for det in detections:
        bbox = det.get("bbox", [])
        if len(bbox) != 4:
            continue
        x1, y1, x2, y2 = [int(c) for c in bbox]
        x1, y1, x2, y2 = max(0, x1), max(0, y1), min(fw - 1, x2), min(fh - 1, y2)
        color = _box_color_for_det(det, box_color)
        cv2.rectangle(
            annotated, (x1, y1), (x2, y2), color, thickness, lineType=line_type
        )

    # เปลี่ยน array เป็น PIL Image (RGB) เพื่อใช้วาด Text ภาษาไทย
    image = Image.fromarray(cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(image)

    # โหลดฟอนต์ (ขนาดประมาณ 14-24 ตามขนาด frame)
    font_size = max(14, int(22 * font_scale))
    font_path = os.path.join(os.path.dirname(__file__), "NotoSansThai-Regular.ttf")
    font = _load_annotation_font(font_path, font_size)

    for det in detections:
        label = det.get("label", "")
        confidence = det.get("confidence")
        if confidence is not None:
            label = f"{label} {confidence:.0%}" if label else f"{confidence:.0%}"

        if not label:
            continue

        bbox = det.get("bbox", [])
        if len(bbox) != 4:
            continue
        x1, y1, x2, y2 = [int(c) for c in bbox]
        x1, y1, x2, y2 = max(0, x1), max(0, y1), min(fw - 1, x2), min(fh - 1, y2)
        color = _box_color_for_det(det, box_color)

        # PIL ใช้สีแบบ RGB (โค้ดเดิม cv2 ใช้ BGR)
        color_rgb = (color[2], color[1], color[0])

        text_bbox = draw.textbbox((0, 0), label, font=font)
        tw = text_bbox[2] - text_bbox[0]
        th = text_bbox[3] - text_bbox[1]

        label_h = th + vpad * 2
        if y1 >= label_h:
            bg_y1, bg_y2 = y1 - label_h, y1
            text_y = y1 - th - vpad + 1  # ขยับลงมา 1px ให้พอดีกรอบ
        else:
            bg_y1, bg_y2 = y2, y2 + label_h
            text_y = y2 + vpad - 1

        x_text = min(max(0, x1 + 2), max(0, fw - 3))
        bg_x2 = min(fw - 1, x1 + tw + 2 * vpad)
        bg_y1 = max(0, min(bg_y1, fh - 1))
        bg_y2 = max(0, min(bg_y2, fh - 1))

        if bg_y2 < bg_y1:
            bg_y1, bg_y2 = bg_y2, bg_y1

        # วาดพื้นหลังป้าย
        draw.rectangle([x1, bg_y1, bg_x2, bg_y2], fill=color_rgb)

        # วาดขอบดำบางๆ รอบตัวหนังสือ (Stroke text)
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            draw.text((x_text + ox, text_y + oy), label, fill=(0, 0, 0), font=font)
        draw.text((x_text, text_y), label, fill=(255, 255, 255), font=font)

    return cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)


_EVENT_TYPE_CODE_DENY = frozenset({"primary", "unknown"})
_EVENT_TYPE_CODE_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]{0,126}$")


def derive_non_face_event_type(
    detections: list[dict[str, Any]],
    model_type: str,
) -> str:
    """Use algorithm_code from the strongest non-face detection when safe; else ``{model_type}_detection``."""
    if not detections:
        return f"{model_type}_detection"
    non_face = [
        d for d in detections if not str(d.get("label") or "").startswith("face")
    ]
    pool = non_face if non_face else detections
    best = max(pool, key=lambda d: float(d.get("confidence") or 0))
    code = best.get("algorithm_code")
    if (
        isinstance(code, str)
        and code not in _EVENT_TYPE_CODE_DENY
        and _EVENT_TYPE_CODE_RE.match(code)
    ):
        return code
    return f"{model_type}_detection"


def filter_detections_by_labels(
    detections: list[dict[str, Any]],
    labels: list[str] | None,
) -> list[dict[str, Any]]:
    """Keep only detections whose label is in ``labels`` (case-insensitive)."""
    if not labels:
        return detections
    allowed = {_event_label_key(str(x)) for x in labels if str(x).strip()}
    if not allowed:
        return detections
    return [
        d for d in detections if _event_label_key(str(d.get("label") or "")) in allowed
    ]


def _per_algorithm_event_thresholds(ai_config: dict[str, Any]) -> dict[str, float]:
    """Map ``algorithm_code`` -> ``event_threshold`` from ``ai_config.models[]``."""
    out: dict[str, float] = {}
    for m in ai_config.get("models") or []:
        if not isinstance(m, dict):
            continue
        code = m.get("algorithm_code")
        et = m.get("event_threshold")
        if not isinstance(code, str) or not code.strip() or et is None:
            continue
        try:
            val = float(et)
        except (TypeError, ValueError):
            continue
        if 0 < val <= 1:
            out[code.strip()] = val
    return out


def _bbox_center_normalized(
    bbox: list[Any], frame_w: int, frame_h: int
) -> tuple[float, float] | None:
    if len(bbox) != 4 or frame_w <= 0 or frame_h <= 0:
        return None
    x1, y1, x2, y2 = (float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]))
    cx = (x1 + x2) * 0.5 / frame_w
    cy = (y1 + y2) * 0.5 / frame_h
    return cx, cy


def pick_best_bbox_for_crop(
    detections: list[dict[str, Any]],
    labels: set[str],
) -> list[float] | None:
    """Pick highest-confidence detection whose ``label`` is in ``labels``."""
    best_bbox: list[float] | None = None
    best_conf = -1.0
    for d in detections:
        lab = str(d.get("label") or "")
        if lab not in labels:
            continue
        bbox = d.get("bbox")
        if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
            continue
        try:
            conf = float(d.get("confidence") or 0)
        except (TypeError, ValueError):
            conf = 0.0
        if conf > best_conf:
            best_conf = conf
            best_bbox = [float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])]
    return best_bbox


def crop_frame_around_bbox(
    frame: np.ndarray,
    bbox: list[float],
    padding_frac: float,
) -> tuple[np.ndarray, tuple[float, float]]:
    """Crop ``frame`` around ``bbox`` with relative padding; return patch and (off_x, off_y) in full frame."""
    if frame is None or frame.size == 0:
        return frame, (0.0, 0.0)
    h, w = int(frame.shape[0]), int(frame.shape[1])
    x1, y1, x2, y2 = (int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3]))
    bw = max(1, x2 - x1)
    bh = max(1, y2 - y1)
    pad_x = int(bw * padding_frac)
    pad_y = int(bh * padding_frac)
    nx1 = max(0, x1 - pad_x)
    ny1 = max(0, y1 - pad_y)
    nx2 = min(w, x2 + pad_x)
    ny2 = min(h, y2 + pad_y)
    if nx2 <= nx1 + 2 or ny2 <= ny1 + 2:
        return frame, (0.0, 0.0)
    crop = frame[ny1:ny2, nx1:nx2]
    if crop.size == 0:
        return frame, (0.0, 0.0)
    return crop, (float(nx1), float(ny1))


def offset_detection_bboxes(
    detections: list[dict[str, Any]],
    off_x: float,
    off_y: float,
) -> None:
    """Translate bbox coordinates from a crop back to full-frame pixels (in place)."""
    if off_x == 0.0 and off_y == 0.0:
        return
    for d in detections:
        bbox = d.get("bbox")
        if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
            continue
        d["bbox"] = [
            float(bbox[0]) + off_x,
            float(bbox[1]) + off_y,
            float(bbox[2]) + off_x,
            float(bbox[3]) + off_y,
        ]


def point_in_polygon(px: float, py: float, vertices: list[tuple[float, float]]) -> bool:
    """Ray casting; vertices normalized 0–1."""
    n = len(vertices)
    if n < 3:
        return False
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = vertices[i]
        xj, yj = vertices[j]
        if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (
            yj - yi + 1e-18
        ) + xi:
            inside = not inside
        j = i
    return inside


def filter_detections_by_roi(
    detections: list[dict[str, Any]],
    frame_shape: tuple[int, ...],
    ai_config: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Keep detections whose bbox center lies inside ``roi_polygon`` or ``roi_rect`` (normalized)."""
    if not detections or not ai_config:
        return detections
    h, w = int(frame_shape[0]), int(frame_shape[1])
    poly_raw = ai_config.get("roi_polygon")
    rect = ai_config.get("roi_rect")
    if poly_raw and isinstance(poly_raw, list) and len(poly_raw) >= 3:
        verts: list[tuple[float, float]] = []
        for p in poly_raw:
            if isinstance(p, dict) and "x" in p and "y" in p:
                verts.append((float(p["x"]), float(p["y"])))
        if len(verts) < 3:
            return detections

        def inside(det: dict[str, Any]) -> bool:
            bbox = det.get("bbox", [])
            c = _bbox_center_normalized(bbox, w, h)
            if c is None:
                return False
            return point_in_polygon(c[0], c[1], verts)

        return [d for d in detections if inside(d)]
    if rect and isinstance(rect, dict):
        try:
            rx, ry, rw, rh = (
                float(rect["x"]),
                float(rect["y"]),
                float(rect["w"]),
                float(rect["h"]),
            )
        except (KeyError, TypeError, ValueError):
            return detections

        def inside_r(det: dict[str, Any]) -> bool:
            bbox = det.get("bbox", [])
            c = _bbox_center_normalized(bbox, w, h)
            if c is None:
                return False
            cx, cy = c
            return rx <= cx <= rx + rw and ry <= cy <= ry + rh

        return [d for d in detections if inside_r(d)]
    return detections


def _event_label_key(raw: str) -> str:
    """Case-insensitive key for YOLO / PPE class names; strip whitespace."""
    return (raw or "").strip().casefold()


def _event_label_filter(
    config: dict[str, Any],
) -> tuple[str, set[str] | None]:
    """
    Returns (mode, set_or_none). ``set_or None`` is None = no object-label filtering (``any``).
    ``include`` / ``exclude`` use a non-empty set of casefolded keys.
    """
    mode = str(config.get("event_label_mode") or "any").lower()
    if mode not in ("include", "exclude"):
        return ("any", None)
    raw = config.get("event_labels")
    if not isinstance(raw, list) or not raw:
        return ("any", None)
    keys: set[str] = set()
    for item in raw:
        if isinstance(item, str) and item.strip():
            keys.add(_event_label_key(item))
    if not keys:
        return ("any", None)
    return (mode, keys)


def _object_label_allows_event(
    raw_label: str,
    mode: str,
    keys: set[str] | None,
) -> bool:
    """For non-``face*`` detections: apply ``event_label_mode`` + ``event_labels`` when set."""
    if mode == "any" or keys is None:
        return True
    k = _event_label_key(str(raw_label))
    if not k and mode == "include":
        return False
    if not k and mode == "exclude":
        return True
    if mode == "include":
        return k in keys
    if mode == "exclude":
        return k not in keys
    return True


def should_trigger_event(
    detections: list[dict[str, Any]],
    ai_config: dict[str, Any] | None,
) -> bool:
    return bool(detections_triggering_event(detections, ai_config))


def detections_triggering_event(
    detections: list[dict[str, Any]],
    ai_config: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Detections that pass confidence + label filters for event emission."""
    if not detections:
        return []

    config = ai_config or {}
    default_threshold = float(config.get("event_threshold", 0.5))
    per_algo = _per_algorithm_event_thresholds(config)
    alert_mode = config.get("face_alert_mode", "all")
    label_mode, label_keys = _event_label_filter(config)

    out: list[dict[str, Any]] = []
    for det in detections:
        conf = det.get("confidence", 0)
        acode = det.get("algorithm_code")
        threshold = default_threshold
        if isinstance(acode, str) and acode in per_algo:
            threshold = per_algo[acode]
        if conf < threshold:
            continue

        label = det.get("label", "")
        if str(label).startswith("face"):
            if alert_mode == "unknown_only" and det.get("matched_user"):
                continue
            if alert_mode == "known_only" and not det.get("matched_user"):
                continue
            out.append(det)
            continue

        if not _object_label_allows_event(str(label), label_mode, label_keys):
            continue
        out.append(det)

    return out


class FPSLimiter:
    def __init__(self, target_fps: int = 30):
        self._interval = 1.0 / target_fps
        self._last_time = 0.0

    def should_process(self) -> bool:
        now = time.monotonic()
        if now - self._last_time >= self._interval:
            self._last_time = now
            return True
        return False


class FrameRingBuffer:
    """Fixed-size ring buffer that stores the last *N* frames for clip recording.

    Pre-event frames are always kept so that when a detection triggers,
    the clip includes context before and after the moment of detection.
    """

    def __init__(self, max_seconds: float = 5.0, fps: int = 10):
        self._max_len = max(int(max_seconds * fps), 1)
        self._fps = fps
        self._frames: list[np.ndarray] = []

    @property
    def fps(self) -> int:
        return self._fps

    def push(self, frame: np.ndarray) -> None:
        self._frames.append(frame)
        if len(self._frames) > self._max_len:
            self._frames.pop(0)

    def get_frames(self) -> list[np.ndarray]:
        return list(self._frames)

    def clear(self) -> None:
        self._frames.clear()


def _normalize_clip_frames(frames: list[np.ndarray]) -> list[np.ndarray] | None:
    """Same H×W, BGR uint8, even width/height (many MP4 encoders reject odd sizes). Returns None if unusable."""
    out: list[np.ndarray] = []
    for i, f in enumerate(frames):
        if f is None or not hasattr(f, "shape") or len(f.shape) < 2:
            logger.warning("write_clip: skip invalid frame index=%s", i)
            continue
        g = np.ascontiguousarray(f, dtype=np.uint8)
        if g.ndim == 2:
            g = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)
        elif g.shape[2] == 4:
            g = cv2.cvtColor(g, cv2.COLOR_BGRA2BGR)
        elif g.shape[2] != 3:
            logger.warning(
                "write_clip: skip unsupported channels=%s at index=%s", g.shape[2], i
            )
            continue
        h, w = g.shape[:2]
        if h < 2 or w < 2:
            continue
        h2, w2 = (h // 2) * 2, (w // 2) * 2
        if (h2, w2) != (h, w):
            g = cv2.resize(g, (w2, h2), interpolation=cv2.INTER_AREA)
        if not out:
            out.append(g)
        else:
            th, tw = out[0].shape[:2]
            if (g.shape[0], g.shape[1]) != (th, tw):
                g = cv2.resize(g, (tw, th), interpolation=cv2.INTER_AREA)
            out.append(g)
    return out or None


def _write_clip_ffmpeg(frames: list[np.ndarray], part_path: str, fps: int) -> bool:
    """Encode BGR frames to MP4 via ffmpeg CLI (OpenCV VideoWriter often has no codec in headless images)."""
    ff = shutil.which("ffmpeg")
    if not ff:
        logger.warning(
            "write_clip: ffmpeg not found in PATH; cannot encode clip %s", part_path
        )
        return False
    h, w = frames[0].shape[:2]
    frame_bytes = b"".join(
        np.ascontiguousarray(f, dtype=np.uint8).tobytes() for f in frames
    )
    exp_len = len(frames) * w * h * 3
    if len(frame_bytes) != exp_len:
        logger.warning(
            "write_clip: ffmpeg raw length mismatch expected=%d got=%d (w=%d h=%d n=%d)",
            exp_len,
            len(frame_bytes),
            w,
            h,
            len(frames),
        )
        return False

    # Popen + streaming stdin can deadlock or BrokenPipe if ffmpeg exits early; use single input blob.
    # Try libx264 first, then mpeg4 (often available when x264 is stripped from distro ffmpeg).
    encodings: list[tuple[str, list[str]]] = [
        (
            "libx264",
            [
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-preset",
                "veryfast",
                "-movflags",
                "+faststart",
            ],
        ),
        ("mpeg4", ["-c:v", "mpeg4", "-pix_fmt", "yuv420p", "-q:v", "8"]),
    ]
    for name, enc_args in encodings:
        try:
            if os.path.isfile(part_path):
                os.unlink(part_path)
        except OSError:
            pass
        cmd = [
            ff,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-pixel_format",
            "bgr24",
            "-video_size",
            f"{w}x{h}",
            "-framerate",
            str(fps),
            "-i",
            "-",
            *enc_args,
            # ชื่อไฟล์เป็น ``*.mp4.part`` — suffix ไม่ใช่ ``.mp4`` ต้องบังคับ muxer
            "-f",
            "mp4",
            part_path,
        ]
        try:
            # S603: argv list, no shell; cmd is built from code constants, frame
            # geometry and a server-generated output path.
            r = subprocess.run(  # noqa: S603
                cmd,
                input=frame_bytes,
                capture_output=True,
                timeout=180,
                check=False,
            )
        except subprocess.TimeoutExpired:
            logger.warning(
                "write_clip: ffmpeg timeout encoder=%s path=%s", name, part_path
            )
            try:
                if os.path.isfile(part_path):
                    os.unlink(part_path)
            except OSError:
                pass
            continue
        except Exception:
            logger.exception(
                "write_clip: ffmpeg run failed encoder=%s path=%s", name, part_path
            )
            try:
                if os.path.isfile(part_path):
                    os.unlink(part_path)
            except OSError:
                pass
            continue
        if (
            r.returncode == 0
            and os.path.isfile(part_path)
            and os.path.getsize(part_path) > 0
        ):
            logger.debug(
                "write_clip: ffmpeg ok encoder=%s path=%s bytes=%d",
                name,
                part_path,
                len(frame_bytes),
            )
            return True
        err = (r.stderr or b"").decode(errors="replace").strip()
        logger.info(
            "write_clip: ffmpeg encoder=%s exit=%s path=%s stderr=%s",
            name,
            r.returncode,
            part_path,
            err[:1200],
        )
        try:
            if os.path.isfile(part_path):
                os.unlink(part_path)
        except OSError:
            pass
    return False


def write_clip(frames: list[np.ndarray], path: str, fps: int = 10) -> bool:
    """Write frames as MP4. Uses a ``.part`` file then ``os.replace`` so other processes never read a half-written file."""
    if not frames:
        logger.warning("write_clip: empty frame list path=%s", path)
        return False
    normalized = _normalize_clip_frames(frames)
    if not normalized:
        logger.warning(
            "write_clip: no valid frames after normalize path=%s (input_len=%d)",
            path,
            len(frames),
        )
        return False

    part_path = f"{path}.part"
    try:
        if os.path.isfile(part_path):
            os.unlink(part_path)
    except OSError:
        pass

    h, w = normalized[0].shape[:2]
    fourcc_candidates = ("mp4v", "avc1", "X264")
    writer: cv2.VideoWriter | None = None
    ok = False
    opened_with: str | None = None
    try:
        for tag in fourcc_candidates:
            fourcc = cv2.VideoWriter_fourcc(*tag)
            writer = cv2.VideoWriter(part_path, fourcc, float(fps), (w, h))
            if writer.isOpened():
                opened_with = tag
                for f in normalized:
                    writer.write(f)
                ok = True
                break
            if writer is not None:
                writer.release()
                writer = None
    except Exception:
        logger.exception("write_clip: exception while writing path=%s", path)
        ok = False
    finally:
        if writer is not None:
            writer.release()

    if not ok:
        logger.info(
            "write_clip: OpenCV VideoWriter unavailable path=%s size=%dx%d fps=%s n_frames=%d; trying ffmpeg",
            path,
            w,
            h,
            fps,
            len(normalized),
        )
        try:
            if os.path.isfile(part_path):
                os.unlink(part_path)
        except OSError:
            pass
        ok = _write_clip_ffmpeg(normalized, part_path, fps)

    if not ok:
        logger.warning(
            "write_clip: failed path=%s size=%dx%d fps=%s n_frames=%d (opencv fourcc=%s, ffmpeg fallback)",
            path,
            w,
            h,
            fps,
            len(normalized),
            fourcc_candidates,
        )
        try:
            if os.path.isfile(part_path):
                os.unlink(part_path)
        except OSError:
            pass
        return False

    try:
        os.replace(part_path, path)
    except OSError as e:
        logger.warning("write_clip: os.replace failed path=%s err=%s", path, e)
        try:
            if os.path.isfile(part_path):
                os.unlink(part_path)
        except OSError:
            pass
        return False
    if opened_with is None:
        logger.info(
            "write_clip: ok (ffmpeg) path=%s frames=%d fps=%d",
            path,
            len(normalized),
            fps,
        )
    else:
        logger.debug(
            "write_clip: ok path=%s fourcc=%s frames=%d",
            path,
            opened_with,
            len(normalized),
        )
    return True


def is_within_schedule(schedule_config: dict | None) -> bool:
    """
    Check if the current server time is within the allowed AI schedule.
    Schedule object: { enabled: bool, days: list[str], time_start: str, time_end: str }
    """
    if not schedule_config or not schedule_config.get("enabled"):
        return True

    days = schedule_config.get("days", [])
    if not days:
        return True

    now = datetime.now()
    current_day = now.strftime("%a")  # "Mon", "Tue", ...
    if current_day not in days:
        return False

    t_start = schedule_config.get("time_start", "00:00")
    t_end = schedule_config.get("time_end", "23:59")

    current_time_str = now.strftime("%H:%M")
    return t_start <= current_time_str <= t_end
