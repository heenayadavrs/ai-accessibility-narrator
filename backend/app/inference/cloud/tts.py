from __future__ import annotations

from pathlib import Path
from typing import Iterator
from uuid import uuid4

from app.config import get_settings
from app.inference.cloud.base import cloud_client
from app.inference.local.tts import LocalTTS
from app.inference.ports import TTSChunk


class CloudTTS:
    def __init__(self):
        settings = get_settings()
        self._fallback = LocalTTS(
            voice_dir=settings.piper_voice_dir,
            voice_name=settings.piper_voice_name,
            audio_dir=settings.audio_dir,
        )

    def synthesize(self, text: str, *, voice: str | None = None, session_id: str | None = None) -> Path:
        settings = get_settings()
        try:
            with cloud_client() as client:
                res = client.post(
                    "/v1/audio/speech",
                    json={"model": "tts-1", "input": text, "voice": voice or "alloy"},
                )
                res.raise_for_status()
                out = settings.audio_dir / f"{session_id or 'clip'}_{uuid4().hex[:10]}.mp3"
                out.write_bytes(res.content)
                return out
        except Exception:  # noqa: BLE001
            return self._fallback.synthesize(text, voice=voice, session_id=session_id)

    def synthesize_stream(
        self, text: str, *, voice: str | None = None, session_id: str | None = None
    ) -> Iterator[TTSChunk]:
        path = self.synthesize(text, voice=voice, session_id=session_id)
        yield from self._fallback.synthesize_stream(text, voice=voice, session_id=session_id)
        _ = path
