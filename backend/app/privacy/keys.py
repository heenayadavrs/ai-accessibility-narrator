from __future__ import annotations

import base64
import hashlib
from pathlib import Path

from cryptography.fernet import Fernet

from app.config import get_settings


class KeyManager:
    """Per-user key abstraction derived from a master key (dev: settings)."""

    def __init__(self, master_key: str | None = None):
        settings = get_settings()
        self._master = (master_key or settings.encryption_master_key).encode("utf-8")

    def user_key(self, user_id: str) -> bytes:
        digest = hashlib.sha256(self._master + b":" + user_id.encode("utf-8")).digest()
        return base64.urlsafe_b64encode(digest)

    def fernet(self, user_id: str) -> Fernet:
        return Fernet(self.user_key(user_id))

    def encrypt_bytes(self, user_id: str, data: bytes) -> bytes:
        return self.fernet(user_id).encrypt(data)

    def decrypt_bytes(self, user_id: str, token: bytes) -> bytes:
        return self.fernet(user_id).decrypt(token)

    def encrypt_file(self, user_id: str, path: Path, out_path: Path | None = None) -> Path:
        dest = out_path or path.with_suffix(path.suffix + ".enc")
        dest.write_bytes(self.encrypt_bytes(user_id, path.read_bytes()))
        return dest

    def decrypt_file(self, user_id: str, path: Path, out_path: Path) -> Path:
        out_path.write_bytes(self.decrypt_bytes(user_id, path.read_bytes()))
        return out_path
