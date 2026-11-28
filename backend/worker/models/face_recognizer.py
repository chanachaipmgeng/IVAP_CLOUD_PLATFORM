"""Backward-compatible alias. Implementation: ``ivap_vision.models.face_recognizer``."""

import sys

import ivap_vision.models.face_recognizer as _impl

sys.modules[__name__] = _impl
