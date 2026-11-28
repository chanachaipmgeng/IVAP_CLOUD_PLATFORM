"""Hardware-accelerated video capture wrapper — PyAV + NVDEC + OpenCV fallback.

Goal: ลดการใช้ CPU สำหรับการถอดรหัสเฟรม RTSP/RTMP เมื่อ worker ทำงานบน GPU
(NVDEC ผ่าน FFmpeg `h264_cuvid` / `hevc_cuvid`). หากไม่มี PyAV หรือ HW decode
ใช้งานไม่ได้ → ตกกลับไปใช้ OpenCV `cv2.VideoCapture` แบบเดิม.

Feature flag:
    ENABLE_HW_DECODE=1            → ลองใช้ PyAV + CUDA hwaccel
    HW_DECODE_DEVICE=cuda         → device สำหรับ hwaccel (default cuda)
    HW_DECODE_RTSP_TRANSPORT=tcp  → default tcp (กันข้อมูลขาด)

Interface:
    cap = open_capture(stream_url, protocol)
    if not cap.isOpened(): ...
    ok, frame = cap.read()  # frame: BGR np.ndarray
    cap.release()

  รองรับ `set(CAP_PROP_BUFFERSIZE, 1)` (no-op สำหรับ PyAV — PyAV ไม่มี internal buffer)
"""

from __future__ import annotations

import contextlib
import logging
import os
import time
from collections.abc import Callable
from typing import Any

import cv2

logger = logging.getLogger(__name__)


def is_hw_decode_enabled() -> bool:
    return os.environ.get("ENABLE_HW_DECODE", "0") == "1"


def _hw_decode_device() -> str:
    return os.environ.get("HW_DECODE_DEVICE", "cuda")


class _OpenCVCaptureAdapter:
    """Thin wrapper รอบ cv2.VideoCapture — เก็บ interface ให้สอดคล้องกับ PyAVCapture."""

    def __init__(self, cap: cv2.VideoCapture):
        self._cap = cap

    def isOpened(self) -> bool:
        return self._cap.isOpened()

    def read(self) -> tuple[bool, Any]:
        return self._cap.read()

    def release(self) -> None:
        self._cap.release()

    def set(self, prop: int, value: float) -> bool:
        try:
            return bool(self._cap.set(prop, value))
        except Exception:
            return False

    # passthrough properties
    @property
    def cv_capture(self) -> cv2.VideoCapture:
        return self._cap


class PyAVCapture:
    """PyAV-based capture พร้อม hwaccel option. รูปแบบเฟรมเอาต์พุต: BGR (เพื่อเข้ากันได้กับ OpenCV pipeline เดิม)."""

    def __init__(
        self, url: str, hwaccel: str | None = "cuda", rtsp_transport: str = "tcp"
    ):
        self._url = url
        self._hwaccel = hwaccel
        self._rtsp_transport = rtsp_transport
        self._container: Any = None
        self._stream: Any = None
        self._iter: Any = None

    def open(self) -> bool:
        try:
            import av  # type: ignore
        except Exception:
            logger.info("PyAV not installed — falling back to OpenCV")
            return False

        options: dict[str, str] = {}
        url_lower = self._url.lower()
        if url_lower.startswith(("rtsp://",)):
            options["rtsp_transport"] = self._rtsp_transport
            options["stimeout"] = "5000000"  # 5s connect timeout (microseconds)
        if self._hwaccel:
            options["hwaccel"] = self._hwaccel

        try:
            self._container = av.open(self._url, options=options)
        except Exception as e:
            logger.warning(
                "PyAV failed to open %s with hwaccel=%s: %s — fallback to OpenCV",
                self._url,
                self._hwaccel,
                e,
            )
            self._container = None
            return False

        try:
            self._stream = next(s for s in self._container.streams if s.type == "video")
        except StopIteration:
            logger.warning("PyAV no video stream in %s", self._url)
            self._container.close()
            self._container = None
            return False

        # ลด latency: ปิด threading frame buffering ที่ไม่จำเป็น
        with contextlib.suppress(Exception):
            self._stream.thread_type = "AUTO"

        self._iter = self._container.decode(self._stream)
        return True

    def isOpened(self) -> bool:
        return self._container is not None and self._stream is not None

    def read(self) -> tuple[bool, Any]:
        if self._iter is None:
            return False, None
        try:
            frame = next(self._iter)
        except StopIteration:
            return False, None
        except Exception:
            # decode error เดี่ยว — caller จะลองอีกครั้ง
            return False, None
        try:
            ndarray = frame.to_ndarray(format="bgr24")
        except Exception:
            return False, None
        return True, ndarray

    def release(self) -> None:
        self._iter = None
        self._stream = None
        if self._container is not None:
            with contextlib.suppress(Exception):
                self._container.close()
            self._container = None

    def set(self, prop: int, value: float) -> bool:
        # PyAV ไม่มี buffer setting; no-op สำหรับ compatibility
        return True


def open_capture(stream_url: str, protocol: str | None) -> Any:
    """Open stream with HW decode when env flag enabled and URL is RTSP/RTMP/HTTP.

    คืน object ที่มี ``isOpened()``, ``read()``, ``release()``, ``set()`` เหมือน cv2.VideoCapture
    เพื่อให้ pipeline_runner ใช้ได้โดยไม่ต้องแก้ logic หลัก.
    """
    proto = (protocol or "rtsp").lower()
    url = (stream_url or "").strip()
    url_l = url.lower()

    # file:// หรือ local path → ใช้ OpenCV เดิม (PyAV ก็ทำได้แต่ไม่ได้ประโยชน์ HW มาก)
    if proto == "file" or (url.startswith("/") and os.path.isfile(url)):
        cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
        if not cap.isOpened():
            cap.release()
            cap = cv2.VideoCapture(url)
        return _OpenCVCaptureAdapter(cap)

    # ลอง PyAV+HW decode ก่อนถ้า flag เปิด
    if is_hw_decode_enabled() and url_l.startswith(
        ("rtsp://", "rtmp://", "http://", "https://")
    ):
        rtsp_transport = os.environ.get("HW_DECODE_RTSP_TRANSPORT", "tcp")
        pyav_cap = PyAVCapture(
            url, hwaccel=_hw_decode_device(), rtsp_transport=rtsp_transport
        )
        if pyav_cap.open():
            # อ่านเฟรมแรกเพื่อยืนยันว่าใช้งานได้จริง (NVDEC อาจ fail กลับมาเป็น decode error)
            t0 = time.monotonic()
            ok = False
            while time.monotonic() - t0 < 3.0:
                ok, _ = pyav_cap.read()
                if ok:
                    break
            if ok:
                # PyAV ไม่มี API ให้ rewind; เปิดใหม่เพื่อให้เฟรมแรกของ caller ไม่หาย
                pyav_cap.release()
                pyav_cap = PyAVCapture(
                    url, hwaccel=_hw_decode_device(), rtsp_transport=rtsp_transport
                )
                if pyav_cap.open():
                    logger.info(
                        "HW decode enabled via PyAV+%s for %s", _hw_decode_device(), url
                    )
                    return pyav_cap
            else:
                pyav_cap.release()
                logger.info(
                    "PyAV opened but no frame in 3s — fallback OpenCV for %s", url
                )

    # Fallback: OpenCV FFmpeg
    if url_l.startswith(("http://", "https://", "rtsp://", "rtmp://")):
        cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
        if not cap.isOpened():
            cap.release()
            cap = cv2.VideoCapture(url)
        return _OpenCVCaptureAdapter(cap)
    return _OpenCVCaptureAdapter(cv2.VideoCapture(url))


def open_capture_prime(
    stream_url: str,
    protocol: str | None,
    prime_timeout_sec: float,
    stop_requested: Callable[[], bool],
) -> Any | None:
    """Open a capture and, for RTSP/RTMP, drain until the first decoded frame.

    Runs in a worker thread — uses ``time.sleep``, not ``asyncio.sleep``.
    Shared by pipeline ingest and the no-AI camera preview.
    """
    cap = open_capture(stream_url, protocol)
    if not cap.isOpened():
        return None
    url_l = (stream_url or "").lower()
    proto_l = str(protocol or "").lower()
    if url_l.startswith(("rtsp://", "rtmp://")) or proto_l in ("rtsp", "rtmp"):
        with contextlib.suppress(Exception):
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        deadline = time.monotonic() + max(0.5, prime_timeout_sec)
        while time.monotonic() < deadline:
            if stop_requested():
                cap.release()
                return None
            ret_pr, _fr = cap.read()
            if ret_pr:
                break
            time.sleep(0.02)
    return cap
