"""Tests for YOLO device resolution when PyTorch lacks the host GPU arch."""

import sys
from unittest.mock import MagicMock, patch


def test_effective_yolo_device_cpu_requested():
    from worker.torch_device import effective_yolo_device

    assert effective_yolo_device("cpu") == "cpu"
    assert effective_yolo_device("") == "cpu"


def test_effective_yolo_device_cuda_when_arch_matches():
    mock_torch = MagicMock()
    mock_torch.cuda.is_available.return_value = True
    mock_torch.cuda.get_device_capability.return_value = (8, 9)
    mock_torch.cuda.get_device_name.return_value = "RTX 4090"
    mock_torch.cuda.get_arch_list.return_value = ["sm_50", "sm_89", "sm_90"]

    with patch.dict("sys.modules", {"torch": mock_torch}):
        sys.modules.pop("worker.torch_device", None)
        from importlib import reload

        import worker.torch_device as td

        reload(td)
        assert td.effective_yolo_device("cuda:0") == "cuda:0"


def test_effective_yolo_device_cuda_fallback_when_arch_missing():
    mock_torch = MagicMock()
    mock_torch.cuda.is_available.return_value = True
    mock_torch.cuda.get_device_capability.return_value = (12, 0)
    mock_torch.cuda.get_device_name.return_value = "RTX 5050"
    mock_torch.cuda.get_arch_list.return_value = ["sm_50", "sm_60", "sm_90"]

    with patch.dict("sys.modules", {"torch": mock_torch}):
        sys.modules.pop("worker.torch_device", None)
        from importlib import reload

        import worker.torch_device as td

        reload(td)
        assert td.effective_yolo_device("cuda:0") == "cpu"
        calls_after_first = mock_torch.cuda.get_arch_list.call_count
        assert td.effective_yolo_device("cuda:0") == "cpu"
        assert mock_torch.cuda.get_arch_list.call_count == calls_after_first
