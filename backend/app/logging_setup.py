from __future__ import annotations

import logging
import sys

import structlog

from app.config import get_settings

# Fields that must never appear in logs
_REDACT_KEYS = frozenset(
    {
        "image",
        "image_bytes",
        "audio_bytes",
        "transcript",
        "page_text",
        "content",
        "raw_html",
        "prompt",
        "file_bytes",
        "encryption_key",
        "api_key",
    }
)


def _redact(_, __, event_dict: dict) -> dict:
    for key in list(event_dict.keys()):
        if key.lower() in _REDACT_KEYS or key.lower().endswith("_bytes"):
            event_dict[key] = "[redacted]"
    return event_dict


def configure_logging() -> None:
    settings = get_settings()
    shared = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        _redact,
        structlog.processors.StackInfoRenderer(),
    ]
    if settings.log_json:
        renderer: structlog.types.Processor = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer()

    structlog.configure(
        processors=[*shared, structlog.processors.format_exc_info, renderer],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=True,
    )
    logging.basicConfig(level=logging.INFO)


def get_logger(name: str | None = None):
    return structlog.get_logger(name)
