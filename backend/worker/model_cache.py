"""Backward-compatible alias. Implementation: ``ivap_vision.model_cache``."""

import sys

import ivap_vision.model_cache as _impl

sys.modules[__name__] = _impl
