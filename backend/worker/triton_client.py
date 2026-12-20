"""Backward-compatible alias. Implementation: ``ivap_vision.triton_client``."""

import sys

import ivap_vision.triton_client as _impl

sys.modules[__name__] = _impl
