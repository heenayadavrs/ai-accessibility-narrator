from __future__ import annotations

import httpx

from app.config import get_settings
from app.errors import AppError


def cloud_client() -> httpx.Client:
    settings = get_settings()
    if not settings.cloud_api_base or not settings.cloud_api_key:
        raise AppError(
            "cloud_not_configured",
            "Cloud inference is not configured",
            status_code=503,
        )
    return httpx.Client(
        base_url=settings.cloud_api_base.rstrip("/"),
        headers={"Authorization": f"Bearer {settings.cloud_api_key}"},
        timeout=60.0,
    )
