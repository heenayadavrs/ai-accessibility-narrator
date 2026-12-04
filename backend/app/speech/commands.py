from __future__ import annotations

import re
from typing import Any


COMMANDS = [
    (re.compile(r"^\s*(next|skip)\s*$", re.I), "next"),
    (re.compile(r"^\s*(previous|back|prev)\s*$", re.I), "previous"),
    (re.compile(r"^\s*(repeat|again)\s*$", re.I), "repeat"),
    (re.compile(r"^\s*read\s+headings?\s*$", re.I), "read_headings"),
    (re.compile(r"^\s*jump\s+to\s+(?:section\s+)?(.+)$", re.I), "jump"),
    (re.compile(r"^\s*pause\s*$", re.I), "pause"),
    (re.compile(r"^\s*(stop|cancel)\s*$", re.I), "stop"),
    (re.compile(r"^\s*describe\s+now\s*$", re.I), "describe_now"),
]


def match_command(text: str) -> dict[str, Any] | None:
    raw = text.strip()
    if not raw:
        return None
    # Explicit ask prefix routes to LLM
    if re.match(r"^\s*ask\s*[:\s]", raw, re.I):
        return {"action": "ask", "text": re.sub(r"^\s*ask\s*[:\s]+", "", raw, flags=re.I).strip()}
    for pattern, action in COMMANDS:
        m = pattern.match(raw)
        if m:
            out: dict[str, Any] = {"action": action}
            if action == "jump":
                out["target"] = m.group(1).strip()
            return out
    return {"action": "ask", "text": raw}
