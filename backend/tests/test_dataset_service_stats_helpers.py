"""Dataset label/stats filesystem helpers."""

from __future__ import annotations

from pathlib import Path

from app.services import dataset_service as ds


def test_write_yolo_label_and_stats(tmp_path: Path):
    img = tmp_path / "images" / "a.jpg"
    img.parent.mkdir(parents=True)
    img.write_bytes(b"x")
    ds._write_yolo_label_file(
        str(img),
        [
            {"class_id": 0, "bbox": [0.1, 0.2, 0.3, 0.4]},
            {"class_id": 1, "bbox": [0.5, 0.5, 0.1, 0.1]},
            {"class_id": "bad", "bbox": [0, 0, 1]},
        ],
    )
    lab = img.with_suffix(".txt")
    assert lab.exists()
    text = lab.read_text(encoding="utf-8")
    assert text.startswith("0 ")

    (tmp_path / "train" / "images").mkdir(parents=True)
    (tmp_path / "train" / "images" / "t.jpg").write_bytes(b"1")
    (tmp_path / "val" / "images").mkdir(parents=True)
    (tmp_path / "val" / "images" / "v.png").write_bytes(b"1")
    assert ds._count_split_under(str(tmp_path), "train") == 1
    assert ds._count_split_under(str(tmp_path), "val") >= 1
    assert ds._count_split_under(str(tmp_path), "missing") == 0

    dist = ds._class_distribution_under(str(tmp_path))
    assert dist[0] >= 1
    assert dist[1] >= 1

    (tmp_path / "data.yaml").write_text(
        "names: [person, helmet]\nnc: 2\n", encoding="utf-8"
    )
    names = ds._read_class_names(str(tmp_path))
    assert names == ["person", "helmet"]
    ds._write_yolo_label_file("", [])  # no-op
