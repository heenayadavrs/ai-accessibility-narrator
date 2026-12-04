from __future__ import annotations

from pathlib import Path
from typing import Iterator

from app.inference.ports import STTResult


class LocalSTT:
    """Local STT with optional faster-whisper; falls back to empty / file-name stub."""

    def __init__(self, model_id: str):
        self.model_id = model_id
        self._model = None
        try:
            from faster_whisper import WhisperModel  # type: ignore

            self._model = WhisperModel(model_id.replace("faster-whisper-", ""), device="cpu")
        except Exception:  # noqa: BLE001
            self._model = None

    def transcribe(self, audio_path: Path) -> STTResult:
        if self._model is None:
            # VAD/STT unavailable: return empty so callers can fall back to typed ask.
            return STTResult(text="", language="en", confidence=0.0)
        segments, info = self._model.transcribe(str(audio_path), vad_filter=True)
        text = " ".join(s.text.strip() for s in segments).strip()
        return STTResult(text=text, language=getattr(info, "language", "en"), confidence=None)

    def stream_transcribe(self, pcm_chunks: Iterator[bytes], sample_rate: int = 16000) -> STTResult:
        # Buffer then transcribe; true streaming requires a heavier pipeline.
        buf = b"".join(pcm_chunks)
        if not buf:
            return STTResult(text="", language="en")
        tmp = Path("/tmp") if Path("/tmp").exists() else Path(".")
        path = tmp / "stt_stream.wav"
        import wave

        with wave.open(str(path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(buf)
        return self.transcribe(path)
