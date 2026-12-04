from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator, Protocol, runtime_checkable


@dataclass
class WordTimestamp:
    word: str
    start_ms: int
    end_ms: int


@dataclass
class TTSChunk:
    audio: bytes
    sample_rate: int
    words: list[WordTimestamp] = field(default_factory=list)
    is_final: bool = False


@dataclass
class STTResult:
    text: str
    language: str | None = None
    confidence: float | None = None


@dataclass
class ParsedBlock:
    type: str  # heading | paragraph | table | figure | chart | text
    text: str
    page_number: int = 1
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class ParseResult:
    blocks: list[ParsedBlock]
    page_count: int
    status: str = "ok"
    warning: str | None = None


@runtime_checkable
class Captioner(Protocol):
    def caption(self, image_path: Path, *, verbosity: str = "detailed") -> str: ...

    def caption_batch(self, image_paths: list[Path], *, verbosity: str = "detailed") -> list[str]: ...


@runtime_checkable
class OCREngine(Protocol):
    def extract(self, image_path: Path) -> str: ...

    def extract_batch(self, image_paths: list[Path]) -> list[str]: ...


@runtime_checkable
class DocumentParser(Protocol):
    def parse(self, path: Path) -> ParseResult: ...

    def parse_page(self, path: Path, page_number: int) -> ParseResult: ...


@runtime_checkable
class STT(Protocol):
    def transcribe(self, audio_path: Path) -> STTResult: ...

    def stream_transcribe(self, pcm_chunks: Iterator[bytes], sample_rate: int = 16000) -> STTResult: ...


@runtime_checkable
class TTS(Protocol):
    def synthesize(self, text: str, *, voice: str | None = None, session_id: str | None = None) -> Path: ...

    def synthesize_stream(
        self, text: str, *, voice: str | None = None, session_id: str | None = None
    ) -> Iterator[TTSChunk]: ...


@runtime_checkable
class LLM(Protocol):
    def complete(self, prompt: str, *, context: str | None = None, max_tokens: int = 256) -> str: ...

    def rewrite_query(self, question: str, conversation: list[dict[str, str]]) -> str: ...
