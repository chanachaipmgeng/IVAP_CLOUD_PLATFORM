"""Phase 3.3 — Custom-logic plug-in base contract + registry."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class CustomLogicSignature:
    """Static metadata about a custom_logic plug-in (used by the API + UI)."""

    code: str
    label: str
    description: str | None = None
    requires_tracker: bool = False
    config_schema: dict[str, Any] | None = None


# Handler signature:
#   handler(frame, previous_detections, state, config) -> list[detection]
CustomLogicHandler = Callable[
    [np.ndarray, list[dict[str, Any]], dict[str, Any], dict[str, Any]],
    list[dict[str, Any]],
]


CUSTOM_LOGIC_REGISTRY: dict[str, tuple[CustomLogicHandler, CustomLogicSignature]] = {}


def register_custom_logic(
    code: str,
    *,
    label: str | None = None,
    description: str | None = None,
    requires_tracker: bool = False,
    config_schema: dict[str, Any] | None = None,
) -> Callable[[CustomLogicHandler], CustomLogicHandler]:
    """Decorator: register a custom_logic plug-in for ``algorithm_code``.

    Example::

        @register_custom_logic("line_crossing", label="Line crossing")
        def line_crossing(frame, prev, state, cfg):
            ...
    """

    def deco(fn: CustomLogicHandler) -> CustomLogicHandler:
        sig = CustomLogicSignature(
            code=code,
            label=label or code,
            description=description,
            requires_tracker=requires_tracker,
            config_schema=config_schema,
        )
        existing = CUSTOM_LOGIC_REGISTRY.get(code)
        if existing is not None and existing[0] is not fn:
            logger.warning("Custom logic %s already registered; replacing", code)
        CUSTOM_LOGIC_REGISTRY[code] = (fn, sig)
        return fn

    return deco


def evaluate(
    algorithm_code: str,
    *,
    frame: np.ndarray,
    previous_detections: Iterable[dict[str, Any]] | None,
    state: dict[str, Any],
    config: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Dispatch to the registered handler. Returns ``[]`` when unknown."""
    entry = CUSTOM_LOGIC_REGISTRY.get(algorithm_code)
    if entry is None:
        return []
    handler, _ = entry
    try:
        return handler(
            frame, list(previous_detections or []), state, dict(config or {})
        )
    except Exception:  # pragma: no cover - never crash the pipeline on a plug-in
        logger.exception("custom_logic plug-in %s failed", algorithm_code)
        return []


def list_handlers() -> list[CustomLogicSignature]:
    """Return the metadata for every registered custom_logic plug-in."""
    return [sig for _, sig in CUSTOM_LOGIC_REGISTRY.values()]
