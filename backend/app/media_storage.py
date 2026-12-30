from pathlib import Path
from urllib.parse import urlsplit

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.config import get_settings


class MediaStorageError(RuntimeError):
    pass


def _r2_client():
    settings = get_settings()
    required = {
        "R2_ACCOUNT_ID": settings.r2_account_id,
        "R2_BUCKET_NAME": settings.r2_bucket_name,
        "R2_ACCESS_KEY_ID": settings.r2_access_key_id,
        "R2_SECRET_ACCESS_KEY": settings.r2_secret_access_key,
        "R2_PUBLIC_BASE_URL": settings.r2_public_base_url,
    }
    missing = [name for name, value in required.items() if not value.strip()]
    if missing:
        raise MediaStorageError(
            "R2 storage is selected but these backend settings are missing: "
            + ", ".join(missing)
        )

    public_url = urlsplit(settings.r2_public_base_url)
    if public_url.scheme != "https" or not public_url.netloc or public_url.query or public_url.fragment:
        raise MediaStorageError("R2_PUBLIC_BASE_URL must be an HTTPS public bucket URL or custom domain")

    return boto3.client(
        "s3",
        endpoint_url=f"https://{settings.r2_account_id}.r2.cloudflarestorage.com",
        region_name="auto",
        aws_access_key_id=settings.r2_access_key_id,
        aws_secret_access_key=settings.r2_secret_access_key,
    )


def store_media_object(bucket: str, filename: str, content: bytes, content_type: str) -> str:
    settings = get_settings()
    if settings.media_storage_backend == "r2":
        try:
            _r2_client().put_object(
                Bucket=settings.r2_bucket_name,
                Key=f"{bucket}/{filename}",
                Body=content,
                ContentType=content_type,
                CacheControl="public, max-age=31536000, immutable",
            )
        except (BotoCoreError, ClientError) as exc:
            raise MediaStorageError("Could not upload the image to R2") from exc
        return f"{settings.r2_public_base_url.rstrip('/')}/{bucket}/{filename}"

    if settings.media_storage_backend != "local":
        raise MediaStorageError("Unsupported media storage backend")

    destination = Path(settings.media_dir).resolve() / bucket / filename
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
    except OSError as exc:
        raise MediaStorageError("Could not save the image to local media storage") from exc
    return f"{settings.public_media_url.rstrip('/')}/{bucket}/{filename}"


def delete_media_object(bucket: str, filename: str) -> None:
    if not filename or "/" in filename or "\\" in filename:
        raise MediaStorageError("Invalid media object name")

    settings = get_settings()
    if settings.media_storage_backend == "r2":
        try:
            _r2_client().delete_object(
                Bucket=settings.r2_bucket_name,
                Key=f"{bucket}/{filename}",
            )
        except (BotoCoreError, ClientError) as exc:
            raise MediaStorageError("Could not delete the image from R2") from exc
        return

    destination = Path(settings.media_dir).resolve() / bucket / filename
    try:
        destination.unlink(missing_ok=True)
    except OSError as exc:
        raise MediaStorageError("Could not delete the image from local media storage") from exc


def delete_media_object_for_url(image_url: str, bucket: str) -> None:
    settings = get_settings()
    base_url = (
        settings.r2_public_base_url
        if settings.media_storage_backend == "r2"
        else settings.public_media_url
    ).rstrip("/")
    prefix = f"{base_url}/{bucket}/"
    if not image_url.startswith(prefix):
        return

    filename = image_url[len(prefix):]
    if filename and "/" not in filename and "\\" not in filename:
        delete_media_object(bucket, filename)
