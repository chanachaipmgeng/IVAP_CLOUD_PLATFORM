"""Backward-compatible alias. Implementation: ``ivap_vision.adapters.yolo_detection_adapter``."""

import sys

import ivap_vision.adapters.yolo_detection_adapter as _impl

sys.modules[__name__] = _impl
