"""Phase 3.8 — dataset format converters (COCO / CVAT / VOC / labelme).

Each ``convert_*_to_yolo`` function takes the *raw bytes* of an uploaded ZIP
or single JSON/XML manifest and yields a list of
``(image_relpath, annotations_yolo, width, height)`` tuples plus a class list.
The caller is responsible for materialising those into ``DatasetImage`` rows
and copying images into the dataset storage tree.

The export counterparts take a list of ``DatasetImage`` rows + class list
and return the raw bytes (ZIP / JSON / XML) of the target format.

Implementations intentionally cover the common subset of each spec — they
focus on bounding box detection annotations (the most common use case for
ingest into YOLO retraining). Segmentation masks / polygons are accepted at
import but flattened to their axis-aligned bounding box.
"""

from __future__ import annotations

import io
import json
import logging
import os
import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class ConvertedAnnotation:
    image_relpath: str
    annotations: list[dict]  # YOLO-normalized [{class_id, label, bbox: [x,y,w,h]}]
    width: int | None = None
    height: int | None = None
    image_bytes: bytes | None = None


@dataclass
class ConvertResult:
    images: list[ConvertedAnnotation] = field(default_factory=list)
    classes: list[str] = field(default_factory=list)


# ── COCO ─────────────────────────────────────────────────────────────────────


def convert_coco_to_yolo(raw: bytes) -> ConvertResult:
    """Convert a COCO JSON manifest (or ZIP containing one) to YOLO-normalized."""
    payload = _read_json_from_archive(raw, suffix=".json")
    if payload is None:
        raise ValueError("No COCO JSON payload found")

    cats = {int(c["id"]): str(c["name"]) for c in payload.get("categories", [])}
    cat_order = sorted(cats.keys())
    class_list = [cats[c] for c in cat_order]
    cat_idx = {cid: i for i, cid in enumerate(cat_order)}

    images = {int(i["id"]): i for i in payload.get("images", [])}
    by_image: dict[int, list[dict]] = {}
    for ann in payload.get("annotations", []):
        img_id = int(ann.get("image_id", -1))
        if img_id < 0:
            continue
        img = images.get(img_id)
        if img is None:
            continue
        w = float(img.get("width") or 0)
        h = float(img.get("height") or 0)
        if w <= 0 or h <= 0:
            continue
        bbox = ann.get("bbox") or []
        if len(bbox) != 4:
            continue
        x, y, bw, bh = [float(v) for v in bbox]
        cid = cat_idx.get(int(ann.get("category_id", -1)))
        if cid is None:
            continue
        by_image.setdefault(img_id, []).append(
            {
                "class_id": cid,
                "label": cats.get(int(ann["category_id"]), str(cid)),
                "bbox": [x / w, y / h, bw / w, bh / h],
            }
        )

    out = ConvertResult(classes=class_list)
    for img_id, img in images.items():
        out.images.append(
            ConvertedAnnotation(
                image_relpath=str(img.get("file_name") or f"image_{img_id}.jpg"),
                annotations=by_image.get(img_id, []),
                width=int(img.get("width") or 0) or None,
                height=int(img.get("height") or 0) or None,
            )
        )
    return out


def convert_yolo_to_coco(
    images: list[ConvertedAnnotation], classes: list[str]
) -> bytes:
    """Serialize YOLO-normalized annotations back into a COCO JSON payload."""
    coco = {
        "images": [],
        "annotations": [],
        "categories": [
            {"id": i, "name": name, "supercategory": "none"}
            for i, name in enumerate(classes)
        ],
    }
    next_ann_id = 1
    for idx, img in enumerate(images, start=1):
        w = img.width or 0
        h = img.height or 0
        coco["images"].append(
            {
                "id": idx,
                "file_name": img.image_relpath,
                "width": w,
                "height": h,
            }
        )
        for ann in img.annotations:
            bbox = ann.get("bbox") or []
            if len(bbox) != 4 or not w or not h:
                continue
            x, y, bw, bh = [float(v) for v in bbox]
            coco["annotations"].append(
                {
                    "id": next_ann_id,
                    "image_id": idx,
                    "category_id": int(ann.get("class_id", 0)),
                    "bbox": [x * w, y * h, bw * w, bh * h],
                    "area": (bw * w) * (bh * h),
                    "iscrowd": 0,
                }
            )
            next_ann_id += 1
    return json.dumps(coco, indent=2).encode("utf-8")


# ── Pascal VOC ──────────────────────────────────────────────────────────────


def convert_voc_to_yolo(raw: bytes) -> ConvertResult:
    """Convert a ZIP of Pascal VOC ``Annotations/*.xml`` files to YOLO."""
    if not zipfile.is_zipfile(io.BytesIO(raw)):
        raise ValueError("VOC import requires a ZIP archive")
    classes: list[str] = []
    cls_idx: dict[str, int] = {}
    out = ConvertResult()
    with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
        for member in zf.infolist():
            if member.is_dir() or not member.filename.endswith(".xml"):
                continue
            try:
                # S314: ElementTree never resolves external entities and expat
                # (>=2.4.1, bundled with py3.12) bounds entity expansion.
                xml_doc = ET.fromstring(zf.read(member))  # noqa: S314
            except ET.ParseError:
                continue
            filename = (xml_doc.findtext("filename") or "").strip()
            size = xml_doc.find("size")
            w = int(size.findtext("width", "0")) if size is not None else 0
            h = int(size.findtext("height", "0")) if size is not None else 0
            anns: list[dict] = []
            for obj in xml_doc.findall("object"):
                name = (obj.findtext("name") or "").strip()
                bnd = obj.find("bndbox")
                if not name or bnd is None or not w or not h:
                    continue
                x1 = float(bnd.findtext("xmin", "0"))
                y1 = float(bnd.findtext("ymin", "0"))
                x2 = float(bnd.findtext("xmax", "0"))
                y2 = float(bnd.findtext("ymax", "0"))
                if x2 <= x1 or y2 <= y1:
                    continue
                if name not in cls_idx:
                    cls_idx[name] = len(classes)
                    classes.append(name)
                anns.append(
                    {
                        "class_id": cls_idx[name],
                        "label": name,
                        "bbox": [x1 / w, y1 / h, (x2 - x1) / w, (y2 - y1) / h],
                    }
                )
            out.images.append(
                ConvertedAnnotation(
                    image_relpath=filename,
                    annotations=anns,
                    width=w or None,
                    height=h or None,
                )
            )
    out.classes = classes
    return out


def convert_yolo_to_voc(images: list[ConvertedAnnotation], classes: list[str]) -> bytes:
    """Serialize YOLO-normalized annotations into a ZIP of VOC XML files."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for img in images:
            w = img.width or 0
            h = img.height or 0
            doc = ET.Element("annotation")
            ET.SubElement(doc, "filename").text = img.image_relpath
            size = ET.SubElement(doc, "size")
            ET.SubElement(size, "width").text = str(w)
            ET.SubElement(size, "height").text = str(h)
            ET.SubElement(size, "depth").text = "3"
            for ann in img.annotations:
                bbox = ann.get("bbox") or []
                if len(bbox) != 4 or not w or not h:
                    continue
                x, y, bw, bh = [float(v) for v in bbox]
                obj = ET.SubElement(doc, "object")
                cid = int(ann.get("class_id", 0))
                ET.SubElement(obj, "name").text = (
                    classes[cid] if 0 <= cid < len(classes) else str(cid)
                )
                bnd = ET.SubElement(obj, "bndbox")
                ET.SubElement(bnd, "xmin").text = f"{x * w:.1f}"
                ET.SubElement(bnd, "ymin").text = f"{y * h:.1f}"
                ET.SubElement(bnd, "xmax").text = f"{(x + bw) * w:.1f}"
                ET.SubElement(bnd, "ymax").text = f"{(y + bh) * h:.1f}"
            xml_bytes = ET.tostring(doc, encoding="utf-8", xml_declaration=True)
            stem = os.path.splitext(os.path.basename(img.image_relpath))[0] or "image"
            zf.writestr(f"Annotations/{stem}.xml", xml_bytes)
    return buf.getvalue()


# ── labelme (JSON per image) ────────────────────────────────────────────────


def convert_labelme_to_yolo(raw: bytes) -> ConvertResult:
    if not zipfile.is_zipfile(io.BytesIO(raw)):
        raise ValueError("labelme import requires a ZIP archive")
    classes: list[str] = []
    cls_idx: dict[str, int] = {}
    out = ConvertResult()
    with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
        for member in zf.infolist():
            if not member.filename.endswith(".json"):
                continue
            try:
                doc = json.loads(zf.read(member))
            except (ValueError, json.JSONDecodeError):
                continue
            w = int(doc.get("imageWidth") or 0)
            h = int(doc.get("imageHeight") or 0)
            if not w or not h:
                continue
            filename = (
                doc.get("imagePath") or os.path.splitext(member.filename)[0] + ".jpg"
            )
            anns: list[dict] = []
            for shape in doc.get("shapes", []):
                label = (shape.get("label") or "").strip()
                points = shape.get("points") or []
                if not label or not points:
                    continue
                xs = [float(p[0]) for p in points if len(p) >= 2]
                ys = [float(p[1]) for p in points if len(p) >= 2]
                if not xs or not ys:
                    continue
                x1, y1, x2, y2 = min(xs), min(ys), max(xs), max(ys)
                if label not in cls_idx:
                    cls_idx[label] = len(classes)
                    classes.append(label)
                anns.append(
                    {
                        "class_id": cls_idx[label],
                        "label": label,
                        "bbox": [x1 / w, y1 / h, (x2 - x1) / w, (y2 - y1) / h],
                    }
                )
            out.images.append(
                ConvertedAnnotation(
                    image_relpath=filename,
                    annotations=anns,
                    width=w,
                    height=h,
                )
            )
    out.classes = classes
    return out


# ── CVAT (XML 1.1 dump) ─────────────────────────────────────────────────────


_CVAT_XML_NAME = re.compile(r"annotations\.xml$", re.IGNORECASE)


def convert_cvat_to_yolo(raw: bytes) -> ConvertResult:
    xml_doc = _extract_cvat_xml(raw)
    if xml_doc is None:
        raise ValueError("CVAT import requires annotations.xml")
    # S314: see convert_voc_to_yolo — stdlib ElementTree + expat>=2.4.1 is safe here.
    root = ET.fromstring(xml_doc)  # noqa: S314
    classes: list[str] = []
    cls_idx: dict[str, int] = {}
    for label in root.findall("./meta/task/labels/label/name"):
        text = (label.text or "").strip()
        if text and text not in cls_idx:
            cls_idx[text] = len(classes)
            classes.append(text)
    out = ConvertResult(classes=classes)
    for image in root.findall("./image"):
        name = image.get("name") or ""
        w = int(image.get("width") or 0)
        h = int(image.get("height") or 0)
        anns: list[dict] = []
        for box in image.findall("box"):
            label = box.get("label") or ""
            try:
                x1 = float(box.get("xtl", "0"))
                y1 = float(box.get("ytl", "0"))
                x2 = float(box.get("xbr", "0"))
                y2 = float(box.get("ybr", "0"))
            except ValueError:
                continue
            if w <= 0 or h <= 0 or x2 <= x1 or y2 <= y1:
                continue
            if label not in cls_idx:
                cls_idx[label] = len(classes)
                classes.append(label)
            anns.append(
                {
                    "class_id": cls_idx[label],
                    "label": label,
                    "bbox": [x1 / w, y1 / h, (x2 - x1) / w, (y2 - y1) / h],
                }
            )
        out.images.append(
            ConvertedAnnotation(
                image_relpath=name,
                annotations=anns,
                width=w or None,
                height=h or None,
            )
        )
    out.classes = classes
    return out


# ── Dispatch + helpers ──────────────────────────────────────────────────────


SUPPORTED_IMPORT_FORMATS = {"coco", "voc", "labelme", "cvat", "yolo"}
SUPPORTED_EXPORT_FORMATS = {"coco", "voc", "yolo"}


def convert_to_yolo(format_name: str, raw: bytes) -> ConvertResult:
    fmt = (format_name or "").lower().strip()
    if fmt == "coco":
        return convert_coco_to_yolo(raw)
    if fmt == "voc":
        return convert_voc_to_yolo(raw)
    if fmt == "labelme":
        return convert_labelme_to_yolo(raw)
    if fmt == "cvat":
        return convert_cvat_to_yolo(raw)
    raise ValueError(f"Unsupported import format: {format_name}")


def convert_from_yolo(
    format_name: str,
    images: list[ConvertedAnnotation],
    classes: list[str],
) -> tuple[bytes, str]:
    """Return ``(bytes, mime_type)`` for the requested export format."""
    fmt = (format_name or "").lower().strip()
    if fmt == "coco":
        return convert_yolo_to_coco(images, classes), "application/json"
    if fmt == "voc":
        return convert_yolo_to_voc(images, classes), "application/zip"
    raise ValueError(f"Unsupported export format: {format_name}")


def _read_json_from_archive(raw: bytes, *, suffix: str) -> dict | None:
    if zipfile.is_zipfile(io.BytesIO(raw)):
        with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
            for m in zf.infolist():
                if m.filename.endswith(suffix):
                    return json.loads(zf.read(m))
        return None
    try:
        return json.loads(raw)
    except (ValueError, json.JSONDecodeError):
        return None


def _extract_cvat_xml(raw: bytes) -> bytes | None:
    if zipfile.is_zipfile(io.BytesIO(raw)):
        with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
            for m in zf.infolist():
                if _CVAT_XML_NAME.search(m.filename):
                    return zf.read(m)
        return None
    if raw[:5] == b"<?xml":
        return raw
    return None
