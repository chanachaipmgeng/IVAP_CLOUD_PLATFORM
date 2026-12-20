"""Backward-compatible alias. Implementation: ``ivap_vision.adapters.base``."""

import sys

import ivap_vision.adapters.base as _impl

sys.modules[__name__] = _impl
