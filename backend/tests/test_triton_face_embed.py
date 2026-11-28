"""Tests for the InsightFace-via-Triton path (INFERENCE_BACKEND=triton).

ครอบคลุม:
* preprocess ``face_embed_blob`` ต้องตรงกับ ArcFaceONNX.get_feat (swapRB + mean/std 127.5)
* ``predict_face_embeddings_sync`` คืน None เมื่อ flag ปิด / client ไม่พร้อม
* ``FaceRecognizer`` — Triton path (detect local → embed ผ่าน Triton), fallback ไป
  recognition model local เมื่อ Triton ล่ม และใช้ ``FaceAnalysis.get`` เมื่อ flag ปิด

ไม่ต้องมี insightface / tritonclient จริง — ใช้ fake objects + monkeypatch.
"""

from __future__ import annotations

import numpy as np
import pytest

from worker import triton_client
from worker.models.face_recognizer import FaceRecognizer

# ── Fakes ──────────────────────────────────────────────────────────────────


class _FakeDetModel:
    """SCRFD-like: detect() คืน (bboxes (N,5), kpss (N,5,2))."""

    def __init__(self, n_faces: int = 1, with_kps: bool = True) -> None:
        self.n_faces = n_faces
        self.with_kps = with_kps

    def detect(self, img, max_num=0, metric="default"):
        bboxes = np.array(
            [
                [10.0 * i, 10.0, 120.0 + 10.0 * i, 140.0, 0.9 - 0.1 * i]
                for i in range(self.n_faces)
            ],
            dtype=np.float32,
        ).reshape(self.n_faces, 5)
        kpss = (
            np.zeros((self.n_faces, 5, 2), dtype=np.float32) if self.with_kps else None
        )
        return bboxes, kpss


class _FakeRecModel:
    """ArcFaceONNX-like: get_feat(crops) คืน (N, 512)."""

    def __init__(self, fill: float = 2.0) -> None:
        self.fill = fill
        self.calls = 0

    def get_feat(self, crops):
        self.calls += 1
        return np.full((len(crops), 512), self.fill, dtype=np.float32)


class _FakeFace:
    def __init__(self) -> None:
        self.bbox = np.array([1.0, 2.0, 3.0, 4.0])
        self.det_score = 0.8
        self.embedding = np.full(512, 7.0, dtype=np.float32)


class _FakeApp:
    """FaceAnalysis-like."""

    def __init__(self, det_model, rec_model) -> None:
        self.det_model = det_model
        self.models = {"recognition": rec_model} if rec_model is not None else {}
        self.get_calls = 0

    def get(self, img, max_num=0):
        self.get_calls += 1
        return [_FakeFace()]


def _make_recognizer(n_faces: int = 1, with_kps: bool = True, rec_fill: float = 2.0):
    fr = FaceRecognizer()
    rec = _FakeRecModel(fill=rec_fill)
    fr._app = _FakeApp(_FakeDetModel(n_faces=n_faces, with_kps=with_kps), rec)
    return fr, rec


@pytest.fixture()
def _patch_align(monkeypatch):
    """ข้าม insightface.utils.face_align (ไม่มีบน host) — คืน crop 112x112 เปล่า."""
    monkeypatch.setattr(
        FaceRecognizer,
        "_align_face",
        staticmethod(lambda frame, kps: np.zeros((112, 112, 3), dtype=np.uint8)),
    )


FRAME = np.zeros((64, 64, 3), dtype=np.uint8)


# ── face_embed_blob preprocess ─────────────────────────────────────────────


def test_face_embed_blob_matches_arcface_preprocess():
    cv2 = pytest.importorskip("cv2")
    assert cv2 is not None
    rng = np.random.default_rng(42)
    crop = rng.integers(0, 256, size=(112, 112, 3), dtype=np.uint8)

    blob = triton_client.face_embed_blob([crop, crop])

    assert blob.shape == (2, 3, 112, 112)
    assert blob.dtype == np.float32
    # swapRB: channel 0 ของ blob = ช่อง R (BGR index 2), normalize (x-127.5)/127.5
    expected_r = (crop[:, :, 2].astype(np.float32) - 127.5) / 127.5
    np.testing.assert_allclose(blob[0, 0], expected_r, rtol=1e-5)
    expected_b = (crop[:, :, 0].astype(np.float32) - 127.5) / 127.5
    np.testing.assert_allclose(blob[0, 2], expected_b, rtol=1e-5)


# ── predict_face_embeddings_sync guards ────────────────────────────────────


def test_face_embeddings_sync_none_when_disabled(monkeypatch):
    monkeypatch.setenv("INFERENCE_BACKEND", "local")
    crop = np.zeros((112, 112, 3), dtype=np.uint8)
    assert triton_client.predict_face_embeddings_sync([crop]) is None


def test_face_embeddings_sync_none_when_no_crops(monkeypatch):
    monkeypatch.setenv("INFERENCE_BACKEND", "triton")
    assert triton_client.predict_face_embeddings_sync([]) is None


def test_face_embeddings_sync_none_when_client_unavailable(monkeypatch):
    monkeypatch.setenv("INFERENCE_BACKEND", "triton")
    monkeypatch.setattr(triton_client, "_get_sync_client", lambda: None)
    crop = np.zeros((112, 112, 3), dtype=np.uint8)
    assert triton_client.predict_face_embeddings_sync([crop]) is None


# ── FaceRecognizer Triton path ─────────────────────────────────────────────


def test_predict_uses_triton_embeddings(monkeypatch, _patch_align):
    monkeypatch.setenv("INFERENCE_BACKEND", "triton")
    fr, rec = _make_recognizer(n_faces=2)

    sent_crops: list = []

    def fake_embed(crops):
        sent_crops.extend(crops)
        return np.full((len(crops), 512), 5.0, dtype=np.float32)

    monkeypatch.setattr(triton_client, "predict_face_embeddings_sync", fake_embed)

    dets = fr.predict(FRAME)

    assert len(dets) == 2
    assert len(sent_crops) == 2
    for det in dets:
        assert det["label"] == "face"
        assert det["embedding"][0] == 5.0
    assert rec.calls == 0  # ไม่แตะ local rec model
    assert fr._app.get_calls == 0  # ไม่ fallback ไป FaceAnalysis.get


def test_predict_batch_batches_crops_across_frames(monkeypatch, _patch_align):
    monkeypatch.setenv("INFERENCE_BACKEND", "triton")
    fr, _ = _make_recognizer(n_faces=2)

    batch_sizes: list[int] = []

    def fake_embed(crops):
        batch_sizes.append(len(crops))
        return np.zeros((len(crops), 512), dtype=np.float32)

    monkeypatch.setattr(triton_client, "predict_face_embeddings_sync", fake_embed)

    results = fr.predict_batch([FRAME, FRAME, FRAME])

    assert len(results) == 3
    assert all(len(r) == 2 for r in results)
    # 3 เฟรม × 2 หน้า = 6 crops ต้องรวมเป็น call เดียว (true batching)
    assert batch_sizes == [6]


def test_predict_falls_back_to_local_rec_when_triton_down(monkeypatch, _patch_align):
    monkeypatch.setenv("INFERENCE_BACKEND", "triton")
    fr, rec = _make_recognizer(n_faces=1, rec_fill=3.5)
    monkeypatch.setattr(
        triton_client, "predict_face_embeddings_sync", lambda crops: None
    )

    dets = fr.predict(FRAME)

    assert len(dets) == 1
    assert dets[0]["embedding"][0] == 3.5
    assert rec.calls == 1
    assert fr._app.get_calls == 0  # ไม่ต้อง detect ซ้ำผ่าน FaceAnalysis.get


def test_get_embedding_via_triton_picks_best_face(monkeypatch, _patch_align):
    monkeypatch.setenv("INFERENCE_BACKEND", "triton")
    fr, _ = _make_recognizer(n_faces=2)

    def fake_embed(crops):
        out = np.zeros((len(crops), 512), dtype=np.float32)
        for i in range(len(crops)):
            out[i] = float(i + 1)
        return out

    monkeypatch.setattr(triton_client, "predict_face_embeddings_sync", fake_embed)

    emb = fr.get_embedding(FRAME)

    assert isinstance(emb, np.ndarray)
    assert emb.shape == (512,)
    # หน้าแรกมี det_score สูงสุด (0.9) → embedding = 1.0
    assert emb[0] == 1.0


def test_local_path_used_when_flag_disabled(monkeypatch):
    monkeypatch.setenv("INFERENCE_BACKEND", "local")
    fr, rec = _make_recognizer()

    dets = fr.predict(FRAME)

    assert fr._app.get_calls == 1
    assert rec.calls == 0
    assert len(dets) == 1
    assert dets[0]["embedding"][0] == 7.0  # จาก _FakeFace


def test_triton_path_exception_falls_back_to_face_analysis(monkeypatch):
    monkeypatch.setenv("INFERENCE_BACKEND", "triton")
    fr, _ = _make_recognizer()

    def boom(frame, kps):
        raise RuntimeError("align failed")

    monkeypatch.setattr(FaceRecognizer, "_align_face", staticmethod(boom))

    dets = fr.predict(FRAME)

    assert fr._app.get_calls == 1  # fallback ทั้ง path
    assert len(dets) == 1
