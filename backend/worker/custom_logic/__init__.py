"""Phase 3.3 — ``custom_logic`` plug-in registry.

Roughly thirty entries in the seeded algorithm catalog don't own their own
weight file (`model_type="custom_logic"`); instead they are **post-processing
rules** that run on the previous cascade step's detections. Before Phase 3.3
these algorithms were dormant — the worker simply returned `[]` for every
`custom_logic` step.

This module exposes a tiny registry (`register_custom_logic` / `evaluate`)
that the worker can call from inside the cascade loop. Each plug-in receives:

* ``frame`` — the BGR numpy frame (for line-crossing / zone overlay if needed)
* ``previous_detections`` — the detections produced by the prior cascade step
* ``state`` — a per-pipeline scratch dict the plug-in can use to remember
  things across frames (last seen track positions, dwell timers, …)
* ``config`` — the cascade row's ``ai_config`` (zones, thresholds, …)

Plug-ins return a list of synthesised detections that the rest of the pipeline
treats the same as YOLO outputs — they show up in events, on-frame overlays,
and the spatial heatmap.

Phase 3.4 adds object-tracker IDs which a handful of the plug-ins use
(loitering / dwell_time); those plug-ins gracefully degrade to per-frame
behaviour when ``track_id`` is missing.
"""

from __future__ import annotations

from . import builtin  # noqa: F401  (side-effect import to register built-ins)
from .base import (
    CUSTOM_LOGIC_REGISTRY,
    CustomLogicHandler,
    CustomLogicSignature,
    evaluate,
    list_handlers,
    register_custom_logic,
)

__all__ = [
    "CUSTOM_LOGIC_REGISTRY",
    "CustomLogicHandler",
    "CustomLogicSignature",
    "evaluate",
    "list_handlers",
    "register_custom_logic",
]
