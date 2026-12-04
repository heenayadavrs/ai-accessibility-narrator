from __future__ import annotations

from pathlib import Path
from typing import Iterator

from app.inference.cloud.base import cloud_client
from app.inference.ports import STTResult


class CloudSTT:
    def transcribe(self, audio_path: Path) -> STTResult:
        with cloud_client() as client:
            with audio_path.open("rb") as f:
                res = client.post(
                    "/v1/audio/transcriptions",
                    files={"file": (audio_path.name, f, "audio/wav")},
                    data={"model": "whisper-1"},
                )
            res.raise_for_status()
            data = res.json()
            return STTResult(text=data.get("text", ""), language=data.get("language"))

    def stream_transcribe(self, pcm_chunks: Iterator[bytes], sample_rate: int = 16000) -> STTResult:
        buf = b"".join(pcm_chunks)
        tmp = Path(".") / "_cloud_stt.wav"
        import wave

        with wave.open(str(tmp), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(buf)
        try:
            return self.transcribe(tmp)
        finally:
            tmp.unlink(missing_ok=True)
