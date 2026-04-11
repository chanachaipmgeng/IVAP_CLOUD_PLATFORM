import base64
import io
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def encode_frame_to_base64(frame: np.ndarray) -> str:
    image = Image.fromarray(frame)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


def decode_base64_to_frame(b64_string: str) -> np.ndarray:
    image_data = base64.b64decode(b64_string)
    image = Image.open(io.BytesIO(image_data))
    return np.array(image)


def frame_to_bytes(frame: np.ndarray, fmt: str = "JPEG", quality: int = 85) -> bytes:
    image = Image.fromarray(frame)
    buffer = io.BytesIO()
    save_kwargs: dict[str, Any] = {"format": fmt}
    if fmt.upper() == "JPEG":
        save_kwargs["quality"] = quality
    image.save(buffer, **save_kwargs)
    return buffer.getvalue()


def draw_bounding_boxes(
    frame: np.ndarray,
    detections: list[dict[str, Any]],
    box_color: tuple[int, int, int] = (0, 255, 0),
    text_color: tuple[int, int, int] = (255, 255, 255),
    thickness: int = 2,
) -> np.ndarray:
    """
    Draw bounding boxes on a frame.

    Each detection dict should contain:
        - bbox: [x1, y1, x2, y2]
        - label: str (optional)
        - confidence: float (optional)
    """
    image = Image.fromarray(frame)
    draw = ImageDraw.Draw(image)

    try:
        font = ImageFont.truetype("arial.ttf", 14)
    except (OSError, IOError):
        font = ImageFont.load_default()

    for det in detections:
        bbox = det.get("bbox", [])
        if len(bbox) != 4:
            continue

        x1, y1, x2, y2 = [int(c) for c in bbox]

        for i in range(thickness):
            draw.rectangle([x1 - i, y1 - i, x2 + i, y2 + i], outline=box_color)

        label = det.get("label", "")
        confidence = det.get("confidence")
        if confidence is not None:
            label = f"{label} {confidence:.0%}" if label else f"{confidence:.0%}"

        if label:
            text_bbox = draw.textbbox((x1, y1), label, font=font)
            text_w = text_bbox[2] - text_bbox[0]
            text_h = text_bbox[3] - text_bbox[1]
            draw.rectangle(
                [x1, y1 - text_h - 4, x1 + text_w + 4, y1],
                fill=box_color,
            )
            draw.text((x1 + 2, y1 - text_h - 2), label, fill=text_color, font=font)

    return np.array(image)
