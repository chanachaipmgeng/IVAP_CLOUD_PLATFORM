"""Redis job payloads shared by the API and the vision workers.

``version`` is optional. Payloads written before this field existed are version 1.
Consumers must keep accepting a missing ``version``.
"""

from __future__ import annotations

from typing import Any, TypedDict

TASK_QUEUE_KEY = "ai_vision:task_queue"
TRAINING_QUEUE_KEY = "ai_vision:training_queue"
FACE_ENROLL_QUEUE_KEY = "ai_vision:face_enroll_queue"

SUPPORTED_JOB_VERSION = 1


class PipelineStartJob(TypedDict, total=False):
    version: int
    action: str
    pipeline_id: str
    company_id: str
    camera_id: str
    camera_stream_url: str
    camera_protocol: str
    model_type: str
    model_path: str
    ai_config: dict[str, Any]


class PipelineStopJob(TypedDict, total=False):
    version: int
    action: str
    pipeline_id: str


class CameraPreviewJob(TypedDict, total=False):
    version: int
    action: str
    preview_session_id: str
    stream_url: str
    camera_protocol: str


class FaceEnrollJob(TypedDict, total=False):
    version: int
    job_id: str
    user_id: str
    company_id: str
    image_path: str


class TrainJob(TypedDict, total=False):
    version: int
    action: str
    job_id: str
    company_id: str
    dataset_id: str
    base_model: str
    config: dict[str, Any]
    resume: bool


def job_version(payload: dict[str, Any]) -> int:
    """Return the payload version. A missing field is version 1."""
    raw = payload.get("version", SUPPORTED_JOB_VERSION)
    try:
        return int(raw)
    except (TypeError, ValueError):
        return SUPPORTED_JOB_VERSION


def job_version_supported(payload: dict[str, Any]) -> bool:
    """True for current payloads and for messages that omit ``version``."""
    return job_version(payload) == SUPPORTED_JOB_VERSION
