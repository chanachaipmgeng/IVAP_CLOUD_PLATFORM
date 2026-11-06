"""MediaMTX RTSP publisher — push annotated frames จาก pipeline ออกไปยัง MediaMTX
เพื่อให้ frontend ใช้ WebRTC (WHEP) ต่อได้.

Architecture:
    pipeline_runner (annotated np.ndarray)
        ─→ MediaMTXPublisher.write_frame()
            ─→ stdin ของ ffmpeg subprocess
                ─→ RTSP publish ไปที่ rtsp://mediamtx:8554/{pipeline_id}
                    ─→ MediaMTX rebroadcast เป็น WebRTC / HLS / RTSP read

ทำไมใช้ ffmpeg subprocess แทน PyAV/aiortc:
    * ffmpeg มีอยู่แล้วใน Dockerfile.worker (ใช้ write clip MP4)
    * NVENC (h264_nvenc) ใช้งานง่ายผ่าน ffmpeg flag
    * latency ของ pipe + RTSP < 300ms — เพียงพอสำหรับ Live monitoring
    * ไม่ต้องเพิ่ม dependency aiortc/pyav (ช่วงเปิดตัวลด blast radius)

Feature flag (ปิดเป็นค่าเริ่มต้น):
    ENABLE_MEDIAMTX_PUBLISH=1  → เปิด
    MEDIAMTX_RTSP_URL=rtsp://mediamtx:8554   (default)
    MEDIAMTX_ENCODER=h264_nvenc|libx264|auto (default auto = ลอง NVENC ก่อน fallback libx264)
    MEDIAMTX_BITRATE=2500k                     (default)
    MEDIAMTX_PIX_FMT=yuv420p                  (default)
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import threading
from typing import IO

import numpy as np

logger = logging.getLogger(__name__)


def is_publish_enabled() -> bool:
    return os.environ.get("ENABLE_MEDIAMTX_PUBLISH", "0") == "1"


def _rtsp_base() -> str:
    return os.environ.get("MEDIAMTX_RTSP_URL", "rtsp://mediamtx:8554").rstrip("/")


def _select_encoder() -> str:
    requested = os.environ.get("MEDIAMTX_ENCODER", "auto").strip().lower()
    if requested and requested != "auto":
        return requested
    # ตรวจว่ามี h264_nvenc ใน ffmpeg encoder list หรือไม่ (ห่อ try เพราะอาจไม่มี ffmpeg)
    if not shutil.which("ffmpeg"):
        return "libx264"
    try:
        # S607: ffmpeg is deliberately resolved from PATH (shutil.which above);
        # the install location differs per image (apt vs. static build).
        out = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],  # noqa: S607
            capture_output=True,
            text=True,
            timeout=5,
        )
        if "h264_nvenc" in out.stdout:
            return "h264_nvenc"
    except Exception:
        pass
    return "libx264"


class MediaMTXPublisher:
    """ส่งเฟรม BGR (np.ndarray) เข้าไปยัง MediaMTX ผ่าน RTSP publish."""

    def __init__(
        self,
        pipeline_id: str,
        width: int,
        height: int,
        fps: float = 15.0,
    ):
        self.pipeline_id = pipeline_id
        self.width = int(width)
        self.height = int(height)
        self.fps = max(1.0, float(fps))
        self._proc: subprocess.Popen[bytes] | None = None
        self._stdin: IO[bytes] | None = None
        self._lock = threading.Lock()
        self._stop = False
        self._stderr_drainer: threading.Thread | None = None

    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._proc is not None and self._proc.poll() is None

    def start(self) -> bool:
        """Start the ffmpeg subprocess. Returns True if running."""
        if not is_publish_enabled():
            logger.debug(
                "MediaMTX publish disabled — skip start (pipeline=%s)", self.pipeline_id
            )
            return False
        if not shutil.which("ffmpeg"):
            logger.warning(
                "ffmpeg not found — MediaMTX publish disabled (pipeline=%s)",
                self.pipeline_id,
            )
            return False
        if self.is_running:
            return True

        encoder = _select_encoder()
        bitrate = os.environ.get("MEDIAMTX_BITRATE", "2500k")
        pix_fmt = os.environ.get("MEDIAMTX_PIX_FMT", "yuv420p")
        rtsp_url = f"{_rtsp_base()}/{self.pipeline_id}"

        # Input: raw BGR24 from stdin; Output: RTSP via TCP transport
        # -preset ultrafast/p4 ลด latency; -tune zerolatency บน libx264; NVENC ใช้ low-latency preset
        cmd: list[str] = [
            "ffmpeg",
            "-loglevel",
            "warning",
            "-fflags",
            "+genpts",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            f"{self.width}x{self.height}",
            "-r",
            str(self.fps),
            "-i",
            "-",
            "-c:v",
            encoder,
        ]
        if encoder == "h264_nvenc":
            cmd += [
                "-preset",
                "p4",
                "-tune",
                "ll",
                "-rc",
                "cbr",
                "-b:v",
                bitrate,
                "-bf",
                "0",
            ]
        else:  # libx264 / fallback
            cmd += [
                "-preset",
                "ultrafast",
                "-tune",
                "zerolatency",
                "-b:v",
                bitrate,
                "-bf",
                "0",
            ]
        cmd += [
            "-pix_fmt",
            pix_fmt,
            "-g",
            str(int(self.fps * 2)),  # GOP ~2s
            "-f",
            "rtsp",
            "-rtsp_transport",
            "tcp",
            rtsp_url,
        ]

        logger.info(
            "Starting MediaMTX publisher: pipeline=%s url=%s encoder=%s %dx%d@%.1f",
            self.pipeline_id,
            rtsp_url,
            encoder,
            self.width,
            self.height,
            self.fps,
        )
        try:
            # S603: argv list, no shell; cmd is assembled from code constants and
            # numeric frame geometry, so there is no shell-injection surface.
            self._proc = subprocess.Popen(  # noqa: S603
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                bufsize=0,
            )
            self._stdin = self._proc.stdin
        except Exception:
            logger.exception(
                "Failed to spawn ffmpeg for MediaMTX publish (pipeline=%s)",
                self.pipeline_id,
            )
            self._proc = None
            self._stdin = None
            return False

        self._stop = False
        self._stderr_drainer = threading.Thread(
            target=self._drain_stderr,
            name=f"mediamtx-stderr-{self.pipeline_id}",
            daemon=True,
        )
        self._stderr_drainer.start()
        return True

    def _drain_stderr(self) -> None:
        """ดูด stderr ของ ffmpeg เพื่อไม่ให้ pipe เต็มและบล็อก subprocess."""
        proc = self._proc
        if proc is None or proc.stderr is None:
            return
        try:
            for line in iter(proc.stderr.readline, b""):
                if self._stop:
                    break
                msg = line.decode("utf-8", errors="ignore").strip()
                if msg:
                    # ลด log spam: เฉพาะ error/warning ที่แท้จริง
                    lower = msg.lower()
                    if "error" in lower or "failed" in lower:
                        logger.warning("[mediamtx %s] %s", self.pipeline_id, msg)
        except Exception:
            pass

    def write_frame(self, frame: np.ndarray) -> bool:
        """เขียนเฟรม BGR เข้า ffmpeg stdin. คืน False หาก publisher ตาย."""
        if not self.is_running or self._stdin is None:
            return False
        # ปรับขนาดเฟรมเป็น (height, width) ที่ตั้งไว้ตอน start ถ้าจำเป็น
        if frame.shape[0] != self.height or frame.shape[1] != self.width:
            import cv2  # local import เพื่อหลีกเลี่ยง dependency loop ระดับ module

            frame = cv2.resize(frame, (self.width, self.height))
        try:
            self._stdin.write(frame.tobytes())
            return True
        except (BrokenPipeError, ValueError):
            logger.warning(
                "MediaMTX publisher pipe broken (pipeline=%s) — stopping",
                self.pipeline_id,
            )
            self.stop()
            return False
        except Exception:
            logger.exception(
                "MediaMTX publisher write error (pipeline=%s)", self.pipeline_id
            )
            return False

    def stop(self) -> None:
        with self._lock:
            self._stop = True
            proc = self._proc
            self._proc = None
            self._stdin = None
        if proc is None:
            return
        try:
            if proc.stdin:
                try:
                    proc.stdin.close()
                except Exception:
                    pass
            try:
                proc.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    proc.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    proc.kill()
        except Exception:
            logger.exception(
                "MediaMTX publisher stop error (pipeline=%s)", self.pipeline_id
            )


def create_publisher_if_enabled(
    pipeline_id: str,
    width: int,
    height: int,
    fps: float = 15.0,
) -> MediaMTXPublisher | None:
    """Convenience: คืน publisher ถ้า env flag เปิด, มิฉะนั้นคืน None ให้ caller ไม่ต้อง branch."""
    if not is_publish_enabled():
        return None
    pub = MediaMTXPublisher(pipeline_id, width, height, fps)
    if not pub.start():
        return None
    return pub
