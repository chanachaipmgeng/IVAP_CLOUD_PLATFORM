"""Dataset path/zip helpers — pure unit coverage (no GPU / heavy I/O beyond tmp)."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest

from app.core.exceptions import BadRequestException
from app.services import dataset_service as ds


def test_destination_under_root_rejects_escape(tmp_path: Path):
    root = str(tmp_path / "ds")
    Path(root).mkdir()
    ok = ds._destination_under_root(root, "images/a.jpg")
    assert ok is not None and ok.endswith("a.jpg")
    assert ds._destination_under_root(root, "../outside.txt") is None
    assert ds._destination_under_root(root, "..\\..\\etc\\passwd") is None


def test_single_wrapper_prefix_rules():
    assert ds._single_wrapper_prefix([]) == ""
    assert ds._single_wrapper_prefix(["__MACOSX/foo", "train/img.jpg"]) == ""
    assert (
        ds._single_wrapper_prefix(["bundle/train/a.jpg", "bundle/data.yaml"])
        == "bundle/"
    )
    assert ds._single_wrapper_prefix(["train/a.jpg", "train/b.jpg"]) == ""
    assert ds._single_wrapper_prefix(["a/x", "b/y"]) == ""


def test_dataset_zip_max_bytes_label(monkeypatch):
    monkeypatch.setattr(ds, "DATASET_ZIP_MAX_BYTES", 3 * 1024 * 1024 * 1024)
    assert "GB" in ds.dataset_zip_max_bytes_label()
    monkeypatch.setattr(ds, "DATASET_ZIP_MAX_BYTES", 50 * 1024 * 1024)
    assert ds.dataset_zip_max_bytes_label() == "50 MB"


def test_count_images_and_normalize_yaml(tmp_path: Path):
    (tmp_path / "images").mkdir()
    (tmp_path / "images" / "a.jpg").write_bytes(b"x")
    (tmp_path / "images" / "b.txt").write_bytes(b"x")
    mac = tmp_path / "__MACOSX" / "images"
    mac.mkdir(parents=True)
    (mac / "c.jpg").write_bytes(b"x")
    assert ds._count_images_under(str(tmp_path)) == 1

    yaml_path = tmp_path / "data.yaml"
    yaml_path.write_text(
        "train: ../train/images\nval: ../valid/images\npath: /abs\n",
        encoding="utf-8",
    )
    ds._normalize_roboflow_yaml_under(str(tmp_path))
    text = yaml_path.read_text(encoding="utf-8")
    assert "train: train/" in text
    assert "val: valid/" in text
    assert "path:" not in text


def test_extract_yolo_zip_bytes_valid_and_unsafe(tmp_path: Path, monkeypatch):
    root = tmp_path / "out"
    root.mkdir()

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("pack/images/a.jpg", b"img")
        zf.writestr("pack/data.yaml", "train: ../train/\n")
    n = ds.extract_yolo_zip_bytes(str(root), buf.getvalue())
    assert n >= 1
    assert (root / "images" / "a.jpg").exists()

    with pytest.raises(BadRequestException):
        ds.extract_yolo_zip_bytes(str(root), b"")

    monkeypatch.setattr(ds, "DATASET_ZIP_MAX_BYTES", 10)
    with pytest.raises(BadRequestException):
        ds.extract_yolo_zip_bytes(str(root), buf.getvalue())

    with pytest.raises(BadRequestException):
        ds.extract_yolo_zip_bytes(str(root), b"not-a-zip")

    bad = io.BytesIO()
    with zipfile.ZipFile(bad, "w") as zf:
        zf.writestr("../escape.jpg", b"x")
    with pytest.raises(BadRequestException):
        ds.extract_yolo_zip_bytes(str(root), bad.getvalue())
