"""Phase 3.1 — Pluggable inference adapter registry.

This file defines the abstract :class:`BaseInferenceAdapter` interface that all
runtime backends (YOLO detection / pose / segmentation, InsightFace, ONNX,
custom logic, …) must implement, plus the ``register_adapter`` decorator and a
small set of helpers used by ``pipeline_runner`` and ``inference_batcher``.

Why an adapter registry?
~~~~~~~~~~~~~~~~~~~~~~~~

Before Phase 3.1, the worker had three places that branched on ``model_type``:

* ``pipeline_runner._load_single_model`` — to construct the right model object
* ``inference_batcher._process_batch`` — to call the right ``predict_batch``
* ``app.utils.pipeline_ai_config.ALLOWED_MODEL_TYPES`` — to validate config

Every new model architecture required edits in **three** spots and an Angular
``mat-select`` update. The registry centralises this: an adapter declares the
types it handles via ``register_adapter(*types)`` and the runtime simply asks
``get_adapter_class(model_type)`` for the right class.

Adapters are intentionally **stateless about the framework** — they hold a
``model`` instance internally (lazily loaded) and expose ``predict`` /
``predict_batch`` / ``unload`` plus an optional ``release`` callback used by
the existing model-cache reference-counting in ``model_cache.py``.
"""

from __future__ import annotations

import importlib
import logging
import threading
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any, ClassVar

import numpy as np

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AdapterDescriptor:
    """Lightweight metadata about an adapter — what the API can expose."""

    code: str
    label: str
    file_extensions: tuple[str, ...] = ()
    default_config: dict[str, Any] = field(default_factory=dict)
    output_schema_version: int = 1
    description: str | None = None
    supports_batching: bool = True


class BaseInferenceAdapter(ABC):
    """Contract every inference backend must satisfy.

    Subclasses MUST set :attr:`supported_model_types` (a class-level set of
    string aliases — e.g. ``{"yolov8", "yolo", "object_detection"}``) and
    optionally :attr:`descriptors` (one :class:`AdapterDescriptor` per type
    they want surfaced in the API).
    """

    supported_model_types: ClassVar[set[str]] = set()
    output_schema_version: ClassVar[int] = 1
    descriptors: ClassVar[tuple[AdapterDescriptor, ...]] = ()

    def __init__(
        self,
        *,
        model_path: str | None = None,
        device: str = "cuda:0",
        config: dict[str, Any] | None = None,
    ) -> None:
        self._model_path = model_path
        self._device = device
        self._config: dict[str, Any] = dict(config or {})
        self._model: Any = None
        self._release: Callable[[], None] | None = None

    # ------------------------------------------------------------------ load
    @abstractmethod
    def load(self) -> None:
        """Instantiate / acquire the underlying model. Idempotent."""

    @property
    def model(self) -> Any:
        return self._model

    @property
    def release(self) -> Callable[[], None] | None:
        """Optional callback for the model-cache reference-counting layer."""
        return self._release

    # --------------------------------------------------------------- predict
    @abstractmethod
    def predict(self, frame: np.ndarray) -> list[dict[str, Any]]:
        """Run inference on a single frame. Returns a list of detection dicts."""

    def predict_batch(self, frames: list[np.ndarray]) -> list[list[dict[str, Any]]]:
        """Run inference on a batch. Default falls back to looped ``predict``.

        Override when the underlying engine has a native batch path that's
        materially faster (Ultralytics, Triton, InsightFace).
        """
        return [self.predict(f) for f in frames]

    # ---------------------------------------------------------------- unload
    def unload(self) -> None:
        """Release any GPU memory or framework state. Idempotent."""
        self._model = None
        if self._release is not None:
            try:
                self._release()
            except Exception:  # pragma: no cover - cleanup
                logger.exception("Adapter release callback raised")
        self._release = None


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

ADAPTERS: dict[str, type[BaseInferenceAdapter]] = {}
_DESCRIPTORS: list[AdapterDescriptor] = []
_LOAD_LOCK = threading.Lock()
_LOADED = False


def register_adapter(
    *model_types: str,
    descriptors: Iterable[AdapterDescriptor] | None = None,
) -> Callable[[type[BaseInferenceAdapter]], type[BaseInferenceAdapter]]:
    """Class decorator: register an adapter class for one or more model types.

    Example::

        @register_adapter("yolov8", "yolo", "object_detection")
        class YOLODetectionAdapter(BaseInferenceAdapter):
            ...
    """

    def deco(cls: type[BaseInferenceAdapter]) -> type[BaseInferenceAdapter]:
        # Allow the decorator argument to be the source of truth.
        if model_types:
            cls.supported_model_types = set(model_types) | set(
                cls.supported_model_types or set()
            )
        for t in cls.supported_model_types:
            existing = ADAPTERS.get(t)
            if existing is not None and existing is not cls:
                logger.warning(
                    "Adapter for model_type=%s already registered (%s); replacing with %s",
                    t,
                    existing.__name__,
                    cls.__name__,
                )
            ADAPTERS[t] = cls
        # Promote the decorator-supplied descriptors onto the class so callers
        # that walk ``cls.descriptors`` (e.g. ``GET /model-types``) can find them.
        if descriptors:
            cls.descriptors = tuple(descriptors)
        for desc in cls.descriptors or ():
            _DESCRIPTORS.append(desc)
        return cls

    return deco


def get_adapter_class(model_type: str) -> type[BaseInferenceAdapter] | None:
    """Resolve a model_type alias to its registered adapter class, else ``None``."""
    ensure_adapters_loaded()
    return ADAPTERS.get((model_type or "").strip().lower())


def supported_model_types() -> tuple[str, ...]:
    """Return the sorted tuple of every registered model_type alias."""
    ensure_adapters_loaded()
    return tuple(sorted(ADAPTERS.keys()))


def get_adapter_descriptors() -> list[AdapterDescriptor]:
    """Return the unique adapter descriptors (one row per descriptor code)."""
    ensure_adapters_loaded()
    seen: dict[str, AdapterDescriptor] = {}
    for d in _DESCRIPTORS:
        seen.setdefault(d.code, d)
    return list(seen.values())


def ensure_adapters_loaded() -> None:
    """Trigger one-time import of all built-in adapter modules.

    Adapter modules register themselves on import via ``@register_adapter`` — we
    do this lazily to avoid pulling Ultralytics / InsightFace into processes
    that never run inference (e.g. the API container for read-only endpoints).
    """
    global _LOADED
    if _LOADED:
        return
    with _LOAD_LOCK:
        if _LOADED:
            return
        for mod_name in (
            "worker.adapters.yolo_detection_adapter",
            "worker.adapters.insightface_adapter",
            "worker.adapters.custom_logic_adapter",
        ):
            try:
                importlib.import_module(mod_name)
            except Exception:  # pragma: no cover - adapters are best-effort
                logger.exception("Failed to import adapter module %s", mod_name)
        _LOADED = True


__all__ = [
    "ADAPTERS",
    "AdapterDescriptor",
    "BaseInferenceAdapter",
    "ensure_adapters_loaded",
    "get_adapter_class",
    "get_adapter_descriptors",
    "register_adapter",
    "supported_model_types",
]
