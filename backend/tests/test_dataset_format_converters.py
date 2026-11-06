"""Dataset format converters — COCO/VOC/labelme/CVAT round-trips (pure bytes)."""

from __future__ import annotations

import io
import json
import zipfile

import pytest

from app.services.dataset_format_converters import (
    ConvertedAnnotation,
    convert_coco_to_yolo,
    convert_cvat_to_yolo,
    convert_from_yolo,
    convert_labelme_to_yolo,
    convert_to_yolo,
    convert_voc_to_yolo,
    convert_yolo_to_coco,
    convert_yolo_to_voc,
)


def _coco_json() -> bytes:
    return json.dumps(
        {
            "categories": [{"id": 1, "name": "person"}],
            "images": [{"id": 1, "file_name": "a.jpg", "width": 100, "height": 50}],
            "annotations": [
                {"id": 1, "image_id": 1, "category_id": 1, "bbox": [10, 5, 20, 10]}
            ],
        }
    ).encode()


def test_coco_to_yolo_and_back():
    result = convert_coco_to_yolo(_coco_json())
    assert result.classes == ["person"]
    assert len(result.images) == 1
    ann = result.images[0].annotations[0]
    assert ann["label"] == "person"
    assert pytest.approx(ann["bbox"][0], rel=1e-3) == 0.1

    raw = convert_yolo_to_coco(result.images, result.classes)
    back = json.loads(raw)
    assert back["categories"][0]["name"] == "person"
    assert len(back["annotations"]) == 1


def test_coco_from_zip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("annotations.json", _coco_json())
    result = convert_to_yolo("coco", buf.getvalue())
    assert result.classes == ["person"]


def test_voc_roundtrip():
    xml = """<?xml version="1.0"?>
    <annotation>
      <filename>b.jpg</filename>
      <size><width>200</width><height>100</height><depth>3</depth></size>
      <object>
        <name>helmet</name>
        <bndbox><xmin>10</xmin><ymin>20</ymin><xmax>50</xmax><ymax>80</ymax></bndbox>
      </object>
    </annotation>"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("Annotations/b.xml", xml)
    result = convert_voc_to_yolo(buf.getvalue())
    assert result.classes == ["helmet"]
    assert result.images[0].image_relpath == "b.jpg"

    exported = convert_yolo_to_voc(result.images, result.classes)
    assert zipfile.is_zipfile(io.BytesIO(exported))

    with pytest.raises(ValueError):
        convert_voc_to_yolo(b"not-zip")


def test_labelme_and_cvat():
    labelme = {
        "imagePath": "c.jpg",
        "imageWidth": 100,
        "imageHeight": 100,
        "shapes": [
            {
                "label": "vest",
                "points": [[10, 10], [40, 10], [40, 40], [10, 40]],
            }
        ],
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("c.json", json.dumps(labelme))
    lm = convert_labelme_to_yolo(buf.getvalue())
    assert lm.classes == ["vest"]

    cvat = b"""<?xml version="1.0"?>
    <annotations>
      <meta><task><labels><label><name>person</name></label></labels></task></meta>
      <image id="0" name="d.jpg" width="100" height="50">
        <box label="person" xtl="10" ytl="5" xbr="30" ybr="25"/>
      </image>
    </annotations>"""
    cv = convert_cvat_to_yolo(cvat)
    assert "person" in cv.classes
    assert len(cv.images) == 1

    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w") as zf:
        zf.writestr("annotations.xml", cvat)
    assert convert_to_yolo("cvat", zbuf.getvalue()).images


def test_convert_dispatch_and_export():
    with pytest.raises(ValueError):
        convert_to_yolo("unknown", b"{}")
    with pytest.raises(ValueError):
        convert_from_yolo("yolo", [], [])

    images = [
        ConvertedAnnotation(
            image_relpath="a.jpg",
            annotations=[{"class_id": 0, "label": "p", "bbox": [0.1, 0.1, 0.2, 0.2]}],
            width=100,
            height=100,
        )
    ]
    raw, mime = convert_from_yolo("coco", images, ["p"])
    assert mime == "application/json"
    assert json.loads(raw)["categories"][0]["name"] == "p"
    raw2, mime2 = convert_from_yolo("voc", images, ["p"])
    assert mime2 == "application/zip"
    assert zipfile.is_zipfile(io.BytesIO(raw2))


def test_coco_missing_payload():
    with pytest.raises(ValueError):
        convert_coco_to_yolo(b"not-json")
