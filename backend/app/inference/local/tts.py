from __future__ import annotations

import struct
import wave
from pathlib import Path
from typing import Iterator
from uuid import uuid4

from app.inference.ports import TTSChunk, WordTimestamp
from app.services.tts import wav_duration_ms


class LocalTTS:
    def __init__(self, voice_dir: Path, voice_name: str, audio_dir: Path):
        self.voice_dir = Path(voice_dir)
        self.voice_name = voice_name
        self.audio_dir = Path(audio_dir)
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        self._voice = None
        self._speaker_id = 0
        self._load()

    def _load(self) -> None:
        onnx = self.voice_dir / f"{self.voice_name}.onnx"
        cfg = self.voice_dir / f"{self.voice_name}.onnx.json"
        if not onnx.exists() or not cfg.exists():
            return
        try:
            from piper import PiperVoice

            self._voice = PiperVoice.load(str(onnx), config_path=str(cfg))
        except Exception:  # noqa: BLE001
            self._voice = None

    def synthesize(self, text: str, *, voice: str | None = None, session_id: str | None = None) -> Path:
        voice_name = voice or self.voice_name
        if voice and voice != self.voice_name:
            # Attempt alternate voice; fall back silently.
            alt = self.voice_dir / f"{voice}.onnx"
            if alt.exists():
                try:
                    from piper import PiperVoice

                    self._voice = PiperVoice.load(str(alt), config_path=str(alt.with_suffix(".onnx.json")))
                    self.voice_name = voice
                except Exception:  # noqa: BLE001
                    pass
        filename = f"{session_id or 'clip'}_{uuid4().hex[:10]}.wav"
        out_path = self.audio_dir / filename
        if self._voice is None:
            self._write_silence(out_path, duration_s=max(1.0, len(text.split()) * 0.35))
        else:
            with wave.open(str(out_path), "wb") as wav_file:
                try:
                    self._voice.synthesize(text, wav_file, speaker_id=self._speaker_id)
                except TypeError:
                    self._voice.synthesize(text, wav_file)
        return out_path

    def synthesize_stream(
        self, text: str, *, voice: str | None = None, session_id: str | None = None
    ) -> Iterator[TTSChunk]:
        path = self.synthesize(text, voice=voice, session_id=session_id)
        duration = wav_duration_ms(path)
        words = text.split()
        words_ts: list[WordTimestamp] = []
        if words:
            step = max(1, duration // len(words))
            cursor = 0
            for w in words:
                words_ts.append(WordTimestamp(word=w, start_ms=cursor, end_ms=cursor + step))
                cursor += step
        audio = path.read_bytes()
        # Chunk into ~200ms frames of PCM after WAV header (44 bytes typical)
        header = audio[:44]
        pcm = audio[44:]
        sample_rate = 22050
        try:
            with wave.open(str(path), "rb") as wf:
                sample_rate = wf.getframerate() or 22050
        except Exception:  # noqa: BLE001
            pass
        frame = sample_rate * 2 // 5  # ~200ms mono 16-bit
        offset = 0
        first = True
        while offset < len(pcm):
            piece = pcm[offset : offset + frame]
            offset += frame
            chunk_audio = (header + piece) if first else piece
            first = False
            yield TTSChunk(
                audio=chunk_audio,
                sample_rate=sample_rate,
                words=words_ts if offset >= len(pcm) else [],
                is_final=offset >= len(pcm),
            )
        if not pcm:
            yield TTSChunk(audio=audio, sample_rate=sample_rate, words=words_ts, is_final=True)

    def _write_silence(self, path: Path, duration_s: float = 1.0, rate: int = 22050) -> None:
        nframes = int(duration_s * rate)
        with wave.open(str(path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(rate)
            wf.writeframes(b"\x00\x00" * nframes)
