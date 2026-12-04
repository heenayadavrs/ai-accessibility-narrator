"""Large documents: process page-by-page without holding all pages in memory."""

from __future__ import annotations

from pathlib import Path


def test_parse_page_isolation(tmp_path):
    """Parser should accept a single page request without loading narrations for all pages."""
    # Create a tiny multi-page PDF if pymupdf is available
    try:
        import fitz
    except Exception:
        return
    path = tmp_path / "multi.pdf"
    doc = fitz.open()
    for i in range(5):
        page = doc.new_page()
        page.insert_text((72, 72), f"Page {i + 1} heading about accessibility")
    doc.save(str(path))
    doc.close()

    from app.inference.local.document_parser import LocalDocumentParser

    parser = LocalDocumentParser()
    page1 = parser.parse_page(path, 1)
    assert page1.page_count == 5
    assert any("Page 1" in b.text for b in page1.blocks)
    # Page 1 result should not include later page text
    assert not any("Page 5" in b.text for b in page1.blocks)
