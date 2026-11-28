"""Backward-compatible alias. Implementation: ``ivap_vision.torch_device``."""

import sys

import ivap_vision.torch_device as _impl

sys.modules[__name__] = _impl
