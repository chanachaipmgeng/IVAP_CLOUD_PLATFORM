"""Backward-compatible alias. Implementation: ``ivap_vision.inference_batcher``."""

import sys

import ivap_vision.inference_batcher as _impl

sys.modules[__name__] = _impl
