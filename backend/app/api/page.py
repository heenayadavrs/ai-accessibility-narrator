from __future__ import annotations

import shutil
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import SourceType
from app.db.session import get_db
from app.documents.pdf import enqueue_pdf_pages
from app.errors import AppError
from app.narration.pipeline import NarrationPipeline
from app.queue.jobs import get_queue
from app.schemas import PageNarrateRequest, PageNarrateResponse, PdfNarrateResponse, SegmentOut
from app.sessions.service import SessionService

router = APIRouter(tags=["page"])


@router.post("/api/narrate/page", response_model=PageNarrateResponse)
async def narrate_page(body: PageNarrateRequest, db: Session = Depends(get_db)) -> PageNarrateResponse:
    sessions = SessionService(db)
    session = sessions.create(
        source_type=SourceType.webpage,
        source_ref=body.url.strip(),
        user_id=body.user_id,
        inference_mode=body.inference_mode,
    )
    queue = get_queue()
    job = queue.enqueue(
        session_id=session.id,
        job_type="narrate_page",
        payload={"url": body.url.strip()},
        priority="interactive",
    )
    result = NarrationPipeline(db, queue).process_job(job)
    job.status = "completed"
    job.result = result
    queue.update(job)
    return PageNarrateResponse(
        session_id=session.id,
        segments=[SegmentOut(**s) for s in result.get("segments", [])],
        parse_status=result.get("parse_status", "error"),
        runtime=result.get("runtime", session.inference_mode),
        warning=result.get("warning"),
        job_id=job.id,
    )


@router.post("/api/narrate/pdf", response_model=PdfNarrateResponse)
async def narrate_pdf(
    file: UploadFile = File(...),
    inference_mode: str | None = Form(None),
    user_id: str | None = Form(None),
    db: Session = Depends(get_db),
) -> PdfNarrateResponse:
    if not (file.filename or "").lower().endswith(".pdf"):
        raise AppError("invalid_pdf", "File must be a PDF", status_code=400)
    settings = get_settings()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    path = settings.upload_dir / f"{uuid4()}.pdf"
    with path.open("wb") as out:
        shutil.copyfileobj(file.file, out)
    sessions = SessionService(db)
    session = sessions.create(
        source_type=SourceType.pdf,
        source_ref=str(path),
        user_id=user_id,
        inference_mode=inference_mode,
    )
    queue = get_queue()
    job_ids = enqueue_pdf_pages(queue, db, session.id, path)
    # Process first page inline so UI can start listening immediately
    first = queue.get(job_ids[0])
    if first:
        NarrationPipeline(db, queue).process_job(first)
        first.status = "completed"
        first.progress = 1.0
        queue.update(first)
    doc_id = session.active_document_id or ""
    from app.db.models import Document

    doc = db.query(Document).filter(Document.session_id == session.id).first()
    return PdfNarrateResponse(
        session_id=session.id,
        document_id=doc.id if doc else doc_id,
        job_ids=job_ids,
        page_count=doc.page_count if doc else len(job_ids),
    )
