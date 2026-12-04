"""Local mode must make zero outbound network calls during inference."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.inference.local.llm import LocalLLM
from app.inference.local.ocr import LocalOCR
from app.speech.commands import match_command


def test_local_llm_no_network(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("outbound network attempted")

    monkeypatch.setattr("socket.socket", boom)
    llm = LocalLLM("stub")
    assert "evidence" in llm.complete("color?").lower() or "document" in llm.complete("x", context="Blue car").lower()
    assert "Blue" in llm.complete("what color", context="Blue car on street.")


def test_local_ocr_no_http(monkeypatch, tmp_path):
    def boom(*a, **k):
        raise AssertionError("http attempted")

    monkeypatch.setattr("httpx.Client", boom)
    monkeypatch.setattr("httpx.AsyncClient", boom)
    # OCR may use tesseract locally; should not use httpx
    img = tmp_path / "blank.png"
    from PIL import Image

    Image.new("RGB", (16, 16), color=(255, 255, 255)).save(img)
    text = LocalOCR().extract(img)
    assert isinstance(text, str)


def test_registry_local_keys():
    from app.inference.registry import get_registry

    reg = get_registry()
    llm = reg.get("local:llm")
    out = llm.complete("hi", context="Hello world")
    assert isinstance(out, str) and len(out) > 0 


def test_command_grammar():
    assert match_command("next")["action"] == "next"
    assert match_command("jump to section Intro")["target"].lower().startswith("intro")
    assert match_command("What color is it?")["action"] == "ask"
