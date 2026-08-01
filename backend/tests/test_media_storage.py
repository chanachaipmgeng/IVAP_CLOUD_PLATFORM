"""Media storage abstraction — local disk + S3 (mocked boto3)."""

from unittest.mock import MagicMock

import pytest

from app.services.media_storage import (
    LocalMediaStorage,
    S3MediaStorage,
    StoredObject,
    get_media_storage,
)


# ── local backend ──


def test_local_save_returns_public_path_and_writes_file(monkeypatch, tmp_path):
    monkeypatch.setenv("COMPANY_LOGO_DIR", str(tmp_path))
    store = LocalMediaStorage()

    url = store.save("company_logos", "acme_ab12.png", b"PNGDATA")

    assert url == "/company-logos/acme_ab12.png"
    assert (tmp_path / "acme_ab12.png").read_bytes() == b"PNGDATA"


def test_local_delete(monkeypatch, tmp_path):
    monkeypatch.setenv("TENANT_SOUND_DIR", str(tmp_path))
    store = LocalMediaStorage()
    store.save("tenant_sounds", "s1.mp3", b"ID3")

    assert store.delete("tenant_sounds", "s1.mp3") is True
    assert store.delete("tenant_sounds", "s1.mp3") is False  # already gone


def test_unknown_category_rejected():
    with pytest.raises(ValueError, match="unknown media category"):
        LocalMediaStorage().public_url("bogus", "x")


# ── s3 key layout ──


def test_s3_key_includes_prefix_and_category(monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "MEDIA_S3_PREFIX", "media", raising=False)
    assert StoredObject("clips", "c1.mp4").s3_key == "media/clips/c1.mp4"

    monkeypatch.setattr(get_settings(), "MEDIA_S3_PREFIX", "", raising=False)
    assert StoredObject("clips", "c1.mp4").s3_key == "clips/c1.mp4"


# ── s3 backend (boto3 mocked) ──


@pytest.fixture
def s3_env(monkeypatch):
    from app.core.config import get_settings

    s = get_settings()
    monkeypatch.setattr(s, "MEDIA_S3_BUCKET", "ivap-media", raising=False)
    monkeypatch.setattr(s, "MEDIA_S3_PREFIX", "media", raising=False)
    monkeypatch.setattr(s, "MEDIA_S3_PRESIGN_TTL_SECONDS", 900, raising=False)
    return s


def test_s3_save_puts_object_with_expected_key(s3_env, monkeypatch):
    client = MagicMock()
    store = S3MediaStorage()
    monkeypatch.setattr(store, "_client", lambda: client)

    store.save("snapshots", "evt_1.jpg", b"JPEGDATA")

    client.put_object.assert_called_once()
    kwargs = client.put_object.call_args.kwargs
    assert kwargs["Bucket"] == "ivap-media"
    assert kwargs["Key"] == "media/snapshots/evt_1.jpg"
    assert kwargs["Body"] == b"JPEGDATA"


def test_s3_public_url_is_presigned(s3_env, monkeypatch):
    client = MagicMock()
    client.generate_presigned_url.return_value = "https://minio/ivap-media/media/clips/c1.mp4?sig=..."
    store = S3MediaStorage()
    monkeypatch.setattr(store, "_client", lambda: client)

    url = store.public_url("clips", "c1.mp4")

    assert url.startswith("https://")
    params = client.generate_presigned_url.call_args
    assert params.args[0] == "get_object"
    assert params.kwargs["Params"] == {"Bucket": "ivap-media", "Key": "media/clips/c1.mp4"}
    assert params.kwargs["ExpiresIn"] == 900


def test_s3_bucket_required(s3_env, monkeypatch):
    monkeypatch.setattr(s3_env, "MEDIA_S3_BUCKET", "", raising=False)
    store = S3MediaStorage()
    monkeypatch.setattr(store, "_client", lambda: MagicMock())
    with pytest.raises(RuntimeError, match="MEDIA_S3_BUCKET"):
        store.save("clips", "c1.mp4", b"x")


# ── factory ──


def test_factory_selects_backend(monkeypatch):
    from app.core.config import get_settings

    get_media_storage.cache_clear()
    monkeypatch.setattr(get_settings(), "MEDIA_STORAGE_BACKEND", "local", raising=False)
    assert isinstance(get_media_storage(), LocalMediaStorage)

    get_media_storage.cache_clear()
    monkeypatch.setattr(get_settings(), "MEDIA_STORAGE_BACKEND", "s3", raising=False)
    assert isinstance(get_media_storage(), S3MediaStorage)

    get_media_storage.cache_clear()
    monkeypatch.setattr(get_settings(), "MEDIA_STORAGE_BACKEND", "nope", raising=False)
    with pytest.raises(ValueError, match="must be 'local' or 's3'"):
        get_media_storage()
    get_media_storage.cache_clear()
