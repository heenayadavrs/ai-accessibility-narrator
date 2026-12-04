from __future__ import annotations

import threading
from collections import OrderedDict
from typing import Any, Callable

from app.config import get_settings
from app.logging_setup import get_logger

log = get_logger("inference.registry")


class LRUCache:
    def __init__(self, capacity: int):
        self.capacity = max(1, capacity)
        self._data: OrderedDict[str, Any] = OrderedDict()
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> Any | None:
        with self._lock:
            if key not in self._data:
                self.misses += 1
                return None
            self._data.move_to_end(key)
            self.hits += 1
            return self._data[key]

    def put(self, key: str, value: Any) -> None:
        with self._lock:
            if key in self._data:
                self._data.move_to_end(key)
            self._data[key] = value
            while len(self._data) > self.capacity:
                evicted, _ = self._data.popitem(last=False)
                log.info("model_evicted", key=evicted)

    def stats(self) -> dict[str, int]:
        with self._lock:
            return {
                "size": len(self._data),
                "capacity": self.capacity,
                "hits": self.hits,
                "misses": self.misses,
            }


class ModelRegistry:
    """Lazy-loading model registry with LRU eviction."""

    def __init__(self, capacity: int | None = None):
        settings = get_settings()
        self._cache = LRUCache(capacity or settings.model_cache_size)
        self._factories: dict[str, Callable[[], Any]] = {}
        self._lock = threading.Lock()

    def register(self, key: str, factory: Callable[[], Any]) -> None:
        self._factories[key] = factory

    def get(self, key: str) -> Any:
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        with self._lock:
            cached = self._cache.get(key)
            if cached is not None:
                return cached
            if key not in self._factories:
                raise KeyError(f"Unknown model key: {key}")
            log.info("model_load_start", key=key)
            instance = self._factories[key]()
            self._cache.put(key, instance)
            log.info("model_load_done", key=key)
            return instance

    def cache_stats(self) -> dict[str, int]:
        return self._cache.stats()


_registry: ModelRegistry | None = None
_registry_lock = threading.Lock()


def get_registry() -> ModelRegistry:
    global _registry
    if _registry is None:
        with _registry_lock:
            if _registry is None:
                _registry = ModelRegistry()
                _register_defaults(_registry)
    return _registry


def _register_defaults(registry: ModelRegistry) -> None:
    settings = get_settings()

    def local_captioner():
        from app.inference.local.captioner import LocalCaptioner

        return LocalCaptioner(settings.caption_model_id)

    def local_ocr():
        from app.inference.local.ocr import LocalOCR

        return LocalOCR()

    def local_parser():
        from app.inference.local.document_parser import LocalDocumentParser

        return LocalDocumentParser()

    def local_tts():
        from app.inference.local.tts import LocalTTS

        return LocalTTS(
            voice_dir=settings.piper_voice_dir,
            voice_name=settings.piper_voice_name,
            audio_dir=settings.audio_dir,
        )

    def local_stt():
        from app.inference.local.stt import LocalSTT

        return LocalSTT(settings.stt_model_id)

    def local_llm():
        from app.inference.local.llm import LocalLLM

        return LocalLLM(settings.local_llm_model_id)

    def cloud_captioner():
        from app.inference.cloud.captioner import CloudCaptioner

        return CloudCaptioner()

    def cloud_ocr():
        from app.inference.cloud.ocr import CloudOCR

        return CloudOCR()

    def cloud_parser():
        from app.inference.cloud.document_parser import CloudDocumentParser

        return CloudDocumentParser()

    def cloud_tts():
        from app.inference.cloud.tts import CloudTTS

        return CloudTTS()

    def cloud_stt():
        from app.inference.cloud.stt import CloudSTT

        return CloudSTT()

    def cloud_llm():
        from app.inference.cloud.llm import CloudLLM

        return CloudLLM()

    registry.register("local:captioner", local_captioner)
    registry.register("local:ocr", local_ocr)
    registry.register("local:document_parser", local_parser)
    registry.register("local:tts", local_tts)
    registry.register("local:stt", local_stt)
    registry.register("local:llm", local_llm)
    registry.register("cloud:captioner", cloud_captioner)
    registry.register("cloud:ocr", cloud_ocr)
    registry.register("cloud:document_parser", cloud_parser)
    registry.register("cloud:tts", cloud_tts)
    registry.register("cloud:stt", cloud_stt)
    registry.register("cloud:llm", cloud_llm)


def resolve(capability: str, mode: str | None = None):
    settings = get_settings()
    m = (mode or settings.runtime_mode or "local").lower()
    if m not in {"local", "cloud"}:
        m = "local"
    return get_registry().get(f"{m}:{capability}")
