from __future__ import annotations

import re

# Prefer Piper voices when available; fall back to default English.
VOICE_MAP = {
    "en": "en_US-libritts-high",
    "es": "es_ES-sharvard-medium",
    "de": "de_DE-thorsten-medium",
    "fr": "fr_FR-siwis-medium",
}
FALLBACK_VOICE = "en_US-libritts-high"


def detect_language(text: str) -> str:
    # Lightweight heuristic; no outbound calls.
    if re.search(r"[áéíóúñ¿¡]", text, re.I):
        return "es"
    if re.search(r"[äöüß]", text, re.I):
        return "de"
    if re.search(r"[àâçéèêëîïôùûü]", text, re.I):
        return "fr"
    return "en"


def voice_for_language(lang: str, available: set[str] | None = None) -> str:
    voice = VOICE_MAP.get(lang, FALLBACK_VOICE)
    if available is not None and voice not in available:
        return FALLBACK_VOICE
    return voice
