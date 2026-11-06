import base64
import logging
import os
from functools import lru_cache
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger(__name__)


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
