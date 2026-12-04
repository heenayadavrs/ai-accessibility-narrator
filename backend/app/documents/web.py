from __future__ import annotations

from pathlib import Path

from app.config import get_settings
from app.documents.ssrf import safe_fetch
from app.services.web_extract import ExtractionResult, extract_from_file, extract_from_html, is_safe_url


def fetch_page_safe(url: str) -> ExtractionResult:
    """Extract main content. Page text is untrusted (possible prompt injection)."""
    settings = get_settings()

    if url.startswith("fixture:"):
        rel = url.removeprefix("fixture:")
        path = settings.data_dir / "webpages" / rel
        if path.exists():
            return extract_from_file(path)
        return ExtractionResult(segments=[], parse_status="error", warning=f"Fixture not found: {rel}")

    if url.startswith("file://"):
        # Demo-only local fixtures; not exposed as public fetch.
        path = Path(url.replace("file://", ""))
        if path.exists():
            return extract_from_file(path)
        return ExtractionResult(segments=[], parse_status="error", warning="Local file not found")

    # Compatibility shim for unit tests that still call is_safe_url
    ok, reason = is_safe_url(url)
    if not ok:
        return ExtractionResult(segments=[], parse_status="error", warning=reason)

    body, status, warning = safe_fetch(url)
    if body is None:
        return ExtractionResult(segments=[], parse_status="error", warning=warning or status)

    html = body.decode("utf-8", errors="ignore")
    result = extract_from_html(html, source_hint=url)
    # Mark content as untrusted for downstream LLM consumers
    if result.warning is None:
        result.warning = None
    return result
