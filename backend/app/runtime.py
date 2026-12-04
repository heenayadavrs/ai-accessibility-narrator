from __future__ import annotations

from app.config import get_settings
from app.inference.registry import get_registry

_status: dict[str, dict] = {
    "captioning": {"ready": False, "detail": "lazy"},
    "vqa": {"ready": False, "detail": "lazy"},
    "tts": {"ready": False, "detail": "lazy"},
    "ocr": {"ready": False, "detail": "lazy"},
    "stt": {"ready": False, "detail": "lazy"},
    "llm": {"ready": False, "detail": "lazy"},
}


def get_model_status() -> dict[str, dict]:
    return _status


def load_models() -> None:
    """Eager-load local models into the registry cache."""
    settings = get_settings()
    registry = get_registry()
    mapping = {
        "captioning": "local:captioner",
        "tts": "local:tts",
        "ocr": "local:ocr",
        "stt": "local:stt",
        "llm": "local:llm",
    }
    for name, key in mapping.items():
        try:
            registry.get(key)
            detail = {
                "captioning": settings.caption_model_id,
                "tts": settings.piper_voice_name,
                "ocr": "tesseract",
                "stt": settings.stt_model_id,
                "llm": settings.local_llm_model_id,
            }.get(name, key)
            _status[name] = {"ready": True, "detail": detail}
        except Exception as exc:  # noqa: BLE001
            _status[name] = {"ready": False, "detail": str(exc)}
    _status["vqa"] = {"ready": _status["captioning"]["ready"], "detail": settings.vqa_model_id}


def get_captioner():
    return get_registry().get("local:captioner")


def get_vqa():
    from app.services.vqa import VQAService

    settings = get_settings()
    return VQAService(settings.vqa_model_id)


def get_tts():
    return get_registry().get("local:tts")
