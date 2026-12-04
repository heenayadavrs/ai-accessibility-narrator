from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import Document, DocumentPage, NarrationSegment, SegmentType
from app.inference.registry import resolve
from app.queue.jobs import Job
from app.rag.service import RagService
from app.services.segmentation import split_sentences
from app.services.tts import wav_duration_ms
from app.sessions.service import SessionService


def process_pdf_page(db: Session, job: Job) -> dict[str, Any]:
    sessions = SessionService(db)
    session = sessions.get(job.session_id)
    if session is None:
        raise ValueError("session missing")
    pdf_path = Path(job.payload["pdf_path"])
    page_number = int(job.payload.get("page_number", 1))
    mode = session.inference_mode or "local"
    parser = resolve("document_parser", mode)
    ocr = resolve("ocr", mode)
    tts = resolve("tts", mode)
    prefs = session.preferences or {}
    voice = prefs.get("voice")
    table_style = prefs.get("table_style", "row_by_row")
    chart_style = prefs.get("chart_style", "axes_and_trend")

    parsed = parser.parse_page(pdf_path, page_number)
    doc_id = job.payload.get("document_id")
    doc = db.get(Document, doc_id) if doc_id else None
    if doc is None:
        doc = Document(
            session_id=session.id,
            title=pdf_path.name,
            source_path=str(pdf_path),
            page_count=parsed.page_count,
            status="processing",
        )
        db.add(doc)
        db.flush()
        session.active_document_id = doc.id
        db.add(session)

    page_text_parts: list[str] = []
    narratable: list[tuple[str, str]] = []
    ocr_used = False
    for block in parsed.blocks:
        if block.meta.get("needs_ocr") or (block.type == "paragraph" and not block.text.strip()):
            # Render page for OCR
            image_path = _render_page(pdf_path, page_number)
            if image_path:
                text = ocr.extract(image_path)
                ocr_used = True
                if text:
                    narratable.append(("paragraph", text))
                    page_text_parts.append(text)
            continue
        if block.type == "table":
            rows = [r.strip() for r in block.text.replace("|", "\t").split("\t") if r.strip()]
            if table_style == "row_by_row":
                for i, row in enumerate(rows):
                    narratable.append(("table_row", f"Row {i + 1}: {row}"))
            else:
                narratable.append(("table_row", "Table: " + "; ".join(rows)))
            page_text_parts.append(block.text)
        elif block.type == "chart":
            if chart_style == "axes_and_trend":
                narratable.append(("chart", block.text))
            else:
                narratable.append(("chart", block.text.split(".")[0] + "."))
            page_text_parts.append(block.text)
        else:
            narratable.append((block.type if block.type != "figure" else "image_alt", block.text or "Figure."))
            if block.text:
                page_text_parts.append(block.text)

    page = DocumentPage(
        document_id=doc.id,
        page_number=page_number,
        text="\n".join(page_text_parts),
        layout={"blocks": [b.type for b in parsed.blocks]},
        ocr_used=ocr_used,
    )
    db.add(page)

    type_map = {
        "heading": SegmentType.heading,
        "paragraph": SegmentType.paragraph,
        "table_row": SegmentType.table_row,
        "chart": SegmentType.chart,
        "image_alt": SegmentType.image_alt,
        "figure": SegmentType.image_alt,
    }
    # Expand paragraphs into sentences
    expanded: list[tuple[str, str]] = []
    for t, text in narratable:
        if t == "paragraph":
            for part in split_sentences(text) or [text]:
                expanded.append((t, part))
        else:
            expanded.append((t, text))

    start_ordinal = len(session.segments)
    segments_out = []
    cursor_ms = 0
    rag_rows: list[tuple[str, str | None, int | None]] = []
    for i, (seg_type, text) in enumerate(expanded):
        if job.cancel_requested:
            job.status = "cancelled"
            return {"cancelled": True}
        audio_path = tts.synthesize(text, voice=voice, session_id=session.id)
        duration = wav_duration_ms(audio_path)
        section_id = f"p{page_number}-s{i}"
        ordinal = start_ordinal + i
        db.add(
            NarrationSegment(
                session_id=session.id,
                ordinal=ordinal,
                segment_type=type_map.get(seg_type, SegmentType.paragraph),
                text=text,
                audio_path=str(audio_path),
                start_ms=cursor_ms,
                end_ms=cursor_ms + duration,
                page_number=page_number,
                section_id=section_id,
            )
        )
        segments_out.append(
            {
                "index": ordinal,
                "type": seg_type,
                "text": text,
                "audio_url": f"/media/{Path(audio_path).name}",
                "start_ms": cursor_ms,
                "end_ms": cursor_ms + duration,
                "order": ordinal + 1,
                "page_number": page_number,
                "section_id": section_id,
            }
        )
        rag_rows.append((text, section_id, page_number))
        cursor_ms += duration

    db.commit()
    RagService(db).index_texts(session.id, rag_rows, document_id=doc.id)
    sessions.emit(
        session,
        "page_ready",
        {"page_number": page_number, "segments": segments_out, "page_count": parsed.page_count},
    )
    job.progress = page_number / max(1, parsed.page_count)
    return {
        "session_id": session.id,
        "document_id": doc.id,
        "page_number": page_number,
        "page_count": parsed.page_count,
        "segments": segments_out,
    }


def _render_page(pdf_path: Path, page_number: int) -> Path | None:
    try:
        import fitz
    except Exception:  # noqa: BLE001
        return None
    doc = fitz.open(str(pdf_path))
    if page_number < 1 or page_number > doc.page_count:
        doc.close()
        return None
    page = doc.load_page(page_number - 1)
    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
    out = pdf_path.with_suffix(f".p{page_number}.png")
    pix.save(str(out))
    doc.close()
    return out


def enqueue_pdf_pages(queue, db: Session, session_id: str, pdf_path: Path) -> list[str]:
    """Enqueue page 1 as interactive, remaining as batch."""
    parser = resolve("document_parser", "local")
    parsed = parser.parse_page(pdf_path, 1)
    page_count = max(1, parsed.page_count)
    doc = Document(
        session_id=session_id,
        title=pdf_path.name,
        source_path=str(pdf_path),
        page_count=page_count,
        status="processing",
    )
    db.add(doc)
    session = SessionService(db).get(session_id)
    if session:
        session.active_document_id = doc.id
        db.add(session)
    db.commit()
    job_ids = []
    for n in range(1, page_count + 1):
        job = queue.enqueue(
            session_id=session_id,
            job_type="narrate_pdf_page",
            payload={"pdf_path": str(pdf_path), "page_number": n, "document_id": doc.id},
            priority="interactive" if n == 1 else "batch",
        )
        job_ids.append(job.id)
    return job_ids
