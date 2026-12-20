"""Backward-compatible alias. Implementation: ``ivap_vision.training_cuda_guard``."""

import sys

import ivap_vision.training_cuda_guard as _impl

sys.modules[__name__] = _impl
