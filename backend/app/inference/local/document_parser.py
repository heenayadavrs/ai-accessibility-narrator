from __future__ import annotations

from pathlib import Path

from app.inference.ports import ParseResult, ParsedBlock
from app.services.web_extract import extract_from_file, extract_from_html


class LocalDocumentParser:
    def parse(self, path: Path) -> ParseResult:
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            return self._parse_pdf(path)
        if suffix in {".html", ".htm"}:
            result = extract_from_file(path)
            blocks = [
                ParsedBlock(type=s.type, text=s.text, page_number=1)
                for s in result.segments
            ]
            return ParseResult(blocks=blocks, page_count=1, status=result.parse_status, warning=result.warning)
        text = path.read_text(encoding="utf-8", errors="ignore")
        return ParseResult(
            blocks=[ParsedBlock(type="paragraph", text=text[:5000], page_number=1)],
            page_count=1,
        )

    def parse_page(self, path: Path, page_number: int) -> ParseResult:
        if path.suffix.lower() != ".pdf":
            return self.parse(path)
        return self._parse_pdf(path, only_page=page_number)

    def _parse_pdf(self, path: Path, only_page: int | None = None) -> ParseResult:
        try:
            import fitz  # pymupdf
        except Exception as exc:  # noqa: BLE001
            return ParseResult(blocks=[], page_count=0, status="error", warning=f"PDF support unavailable: {exc}")

        doc = fitz.open(str(path))
        blocks: list[ParsedBlock] = []
        pages = range(doc.page_count) if only_page is None else [only_page - 1]
        for i in pages:
            if i < 0 or i >= doc.page_count:
                continue
            page = doc.load_page(i)
            page_no = i + 1
            text = page.get_text("text") or ""
            # Heuristic layout: headings = short lines in larger fonts via dict
            d = page.get_text("dict")
            tables_found = False
            for block in d.get("blocks", []):
                if block.get("type") != 0:
                    # image / figure
                    blocks.append(
                        ParsedBlock(
                            type="figure",
                            text="Figure on this page.",
                            page_number=page_no,
                            meta={"bbox": block.get("bbox")},
                        )
                    )
                    continue
                for line in block.get("lines", []):
                    spans = line.get("spans", [])
                    line_text = "".join(s.get("text", "") for s in spans).strip()
                    if not line_text:
                        continue
                    sizes = [s.get("size", 11) for s in spans]
                    avg = sum(sizes) / max(1, len(sizes))
                    btype = "heading" if avg >= 14 and len(line_text) < 120 else "paragraph"
                    # crude table detection: multiple tabs or pipes
                    if "\t" in line_text or line_text.count("|") >= 2:
                        tables_found = True
                        blocks.append(
                            ParsedBlock(
                                type="table",
                                text=line_text,
                                page_number=page_no,
                                meta={"raw": line_text},
                            )
                        )
                    else:
                        blocks.append(ParsedBlock(type=btype, text=line_text, page_number=page_no))
            if not text.strip() and not blocks:
                # OCR needed marker
                blocks.append(
                    ParsedBlock(
                        type="paragraph",
                        text="",
                        page_number=page_no,
                        meta={"needs_ocr": True},
                    )
                )
            # Chart heuristic: keywords
            lower = text.lower()
            if any(k in lower for k in ("chart", "axis", "legend", "bar graph", "line graph")):
                blocks.append(
                    ParsedBlock(
                        type="chart",
                        text=self._describe_chart(text),
                        page_number=page_no,
                    )
                )
            _ = tables_found
        page_count = doc.page_count
        doc.close()
        return ParseResult(blocks=blocks, page_count=page_count, status="ok")

    def _describe_chart(self, text: str) -> str:
        # Hedge: we only use visible text cues.
        title = "Untitled chart"
        for line in text.splitlines():
            if line.strip():
                title = line.strip()[:80]
                break
        return (
            f"Chart titled '{title}'. Axes and trend appear in the surrounding text; "
            "exact values may be difficult to determine without structured data."
        )
