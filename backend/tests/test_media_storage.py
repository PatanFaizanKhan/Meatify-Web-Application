from types import SimpleNamespace

import pytest

import app.media_storage as media_storage


class FakeR2Client:
    def __init__(self):
        self.uploads = []
        self.deletions = []

    def put_object(self, **kwargs):
        self.uploads.append(kwargs)

    def delete_object(self, **kwargs):
        self.deletions.append(kwargs)


def _r2_settings(**overrides):
    values = {
        "media_storage_backend": "r2",
        "r2_account_id": "account123",
        "r2_bucket_name": "meatify-media",
        "r2_access_key_id": "test-access",
        "r2_secret_access_key": "test-secret",
        "r2_public_base_url": "https://media.example.com",
        "media_dir": "media",
        "public_media_url": "/media",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_r2_store_uses_private_bucket_and_public_url(monkeypatch):
    client = FakeR2Client()
    settings = _r2_settings()
    monkeypatch.setattr(media_storage, "get_settings", lambda: settings)
    monkeypatch.setattr(media_storage.boto3, "client", lambda *args, **kwargs: client)

    url = media_storage.store_media_object(
        "products",
        "image123.jpg",
        b"image-bytes",
        "image/jpeg",
    )

    assert url == "https://media.example.com/products/image123.jpg"
    assert client.uploads == [{
        "Bucket": "meatify-media",
        "Key": "products/image123.jpg",
        "Body": b"image-bytes",
        "ContentType": "image/jpeg",
        "CacheControl": "public, max-age=31536000, immutable",
    }]


def test_r2_delete_only_targets_matching_managed_media_url(monkeypatch):
    client = FakeR2Client()
    monkeypatch.setattr(media_storage, "get_settings", lambda: _r2_settings())
    monkeypatch.setattr(media_storage.boto3, "client", lambda *args, **kwargs: client)

    media_storage.delete_media_object_for_url(
        "https://media.example.com/products/image123.jpg",
        "products",
    )
    media_storage.delete_media_object_for_url(
        "https://other.example.com/products/image456.jpg",
        "products",
    )

    assert client.deletions == [{
        "Bucket": "meatify-media",
        "Key": "products/image123.jpg",
    }]


def test_r2_configuration_errors_are_explicit(monkeypatch):
    monkeypatch.setattr(
        media_storage,
        "get_settings",
        lambda: _r2_settings(r2_secret_access_key=""),
    )

    with pytest.raises(media_storage.MediaStorageError, match="R2_SECRET_ACCESS_KEY"):
        media_storage.store_media_object("products", "image123.jpg", b"bytes", "image/jpeg")


def test_local_media_store_and_delete_remains_supported(tmp_path, monkeypatch):
    settings = _r2_settings(
        media_storage_backend="local",
        media_dir=str(tmp_path),
        public_media_url="/media",
    )
    monkeypatch.setattr(media_storage, "get_settings", lambda: settings)

    url = media_storage.store_media_object(
        "products",
        "image123.jpg",
        b"image-bytes",
        "image/jpeg",
    )
    image_path = tmp_path / "products" / "image123.jpg"

    assert url == "/media/products/image123.jpg"
    assert image_path.read_bytes() == b"image-bytes"
    media_storage.delete_media_object_for_url(url, "products")
    assert not image_path.exists()
