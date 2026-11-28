"""Backward-compatible alias. Implementation: ``ivap_vision.yolo_train_runner``."""

import sys

import ivap_vision.yolo_train_runner as _impl

sys.modules[__name__] = _impl
