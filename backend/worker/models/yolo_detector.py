"""Backward-compatible alias. Implementation: ``ivap_vision.models.yolo_detector``."""

import sys

import ivap_vision.models.yolo_detector as _impl

sys.modules[__name__] = _impl
