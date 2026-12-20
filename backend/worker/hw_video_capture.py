"""Backward-compatible alias. Implementation: ``ivap_vision.hw_video_capture``."""

import sys

import ivap_vision.hw_video_capture as _impl

sys.modules[__name__] = _impl
