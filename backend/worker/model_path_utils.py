"""Backward-compatible alias. Implementation: ``ivap_vision.model_path_utils``."""

import sys

import ivap_vision.model_path_utils as _impl

sys.modules[__name__] = _impl
