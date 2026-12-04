from __future__ import annotations

from functools import lru_cache

from app.config import get_settings
from app.logging_setup import get_logger

log = get_logger("minio")


@lru_cache
def get_minio():
    settings = get_settings()
    try:
        from minio import Minio

        client = Minio(
            settings.minio_endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_secure,
        )
        if not client.bucket_exists(settings.minio_bucket):
            client.make_bucket(settings.minio_bucket)
        return client
    except Exception as exc:  # noqa: BLE001
        log.info("minio_unavailable", error=type(exc).__name__)
        return None


def put_bytes(key: str, data: bytes, content_type: str = "application/octet-stream") -> str | None:
    client = get_minio()
    if client is None:
        return None
    settings = get_settings()
    from io import BytesIO

    client.put_object(settings.minio_bucket, key, BytesIO(data), length=len(data), content_type=content_type)
    return f"s3://{settings.minio_bucket}/{key}"
