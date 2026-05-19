"""นับงานพื้นหลังที่อาจถือโมเดล (face enroll / playground) — ใช้กันชนกับ hot-reload แคช."""

from __future__ import annotations

import threading

_lock = threading.Lock()
_face_enroll_active = 0
_playground_active = 0


def face_enroll_job_enter() -> None:
    global _face_enroll_active
    with _lock:
        _face_enroll_active += 1


def face_enroll_job_exit() -> None:
    global _face_enroll_active
    with _lock:
        _face_enroll_active = max(0, _face_enroll_active - 1)


def playground_job_enter() -> None:
    global _playground_active
    with _lock:
        _playground_active += 1


def playground_job_exit() -> None:
    global _playground_active
    with _lock:
        _playground_active = max(0, _playground_active - 1)


def ml_background_jobs() -> dict[str, int]:
    with _lock:
        return {"face_enroll": _face_enroll_active, "playground": _playground_active}
