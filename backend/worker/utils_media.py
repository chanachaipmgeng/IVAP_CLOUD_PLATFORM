"""FPS limiting, frame ring buffer, and clip writing for the AI worker."""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import time

import cv2
import numpy as np

logger = logging.getLogger(__name__)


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
