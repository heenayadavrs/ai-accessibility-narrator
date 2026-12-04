from __future__ import annotations

import shutil
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from app.config import get_settings
from app.privacy.keys import KeyManager


def save_upload(file: UploadFile, *, user_id: str | None = None, encrypt: bool = False) -> Path:
    settings = get_settings()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    suffix = Path(file.filename or "upload.bin").suffix or ".bin"
    path = settings.upload_dir / f"{uuid4()}{suffix}"
    with path.open("wb") as out:
        shutil.copyfileobj(file.file, out)
    if encrypt and user_id:
        enc = KeyManager().encrypt_file(user_id, path)
        path.unlink(missing_ok=True)
        return enc
    return path
