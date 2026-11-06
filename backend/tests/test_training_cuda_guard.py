"""Tests for training CUDA VRAM guard helpers."""

from worker.training_cuda_guard import (
    cuda_training_failure_hint,
    is_cuda_device,
    is_cuda_training_failure,
)


def test_is_cuda_device():
    assert is_cuda_device("cuda:0")
    assert is_cuda_device("cuda")
    assert is_cuda_device(0)
    assert not is_cuda_device("cpu")
    assert not is_cuda_device(-1)


def test_is_cuda_training_failure():
    class AcceleratorError(RuntimeError):
        pass

    assert is_cuda_training_failure(AcceleratorError("CUDA error: unknown error"))
    assert is_cuda_training_failure(RuntimeError("CUDA out of memory"))
    assert not is_cuda_training_failure(ValueError("bad data"))


def test_hint_mentions_worker():
    assert (
        "stop worker" in cuda_training_failure_hint().lower()
        or "stop" in cuda_training_failure_hint().lower()
    )
