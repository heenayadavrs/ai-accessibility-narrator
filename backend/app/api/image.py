from __future__ import annotations

import time
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.db.models import SourceType
from app.db.session import get_db
from app.errors import AppError
from app.ingest.uploads import save_upload
from app.narration.pipeline import NarrationPipeline
from app.queue.jobs import get_queue
from app.schemas import AskRequest, AskResponse, ImageNarrateResponse, JobOut, SegmentOut
from app.sessions.service import SessionService

router = APIRouter(tags=["image"])


@router.post("/api/narrate/image", response_model=ImageNarrateResponse)
async def narrate_image(
    image: UploadFile = File(...),
    inference_mode: str | None = Form(None),
    user_id: str | None = Form(None),
    sync: bool = Form(True),
    db: Session = Depends(get_db),
) -> ImageNarrateResponse:
    if not image.content_type or not image.content_type.startswith("image/"):
        raise AppError("invalid_image", "File must be an image", status_code=400)
    started = time.perf_counter()
    path = save_upload(image, user_id=user_id)
    sessions = SessionService(db)
    session = sessions.create(
        source_type=SourceType.image,
        source_ref=str(path),
        user_id=user_id,
        inference_mode=inference_mode,
    )
    queue = get_queue()
    job = queue.enqueue(
        session_id=session.id,
        job_type="narrate_image",
        payload={"image_path": str(path)},
        priority="interactive",
    )
    if sync:
        # Process inline for MVP UX; worker also consumes the same queue in compose.
        pipeline = NarrationPipeline(db, queue)
        result = pipeline.process_job(job)
        job.status = "completed"
        job.result = result
        job.progress = 1.0
        queue.update(job)
        latency_ms = int((time.perf_counter() - started) * 1000)
        return ImageNarrateResponse(
            session_id=session.id,
            caption=result.get("caption", ""),
            segments=[SegmentOut(**s) for s in result.get("segments", [])],
            runtime=result.get("runtime", session.inference_mode),
            latency_ms=latency_ms,
            job_id=job.id,
        )
    return ImageNarrateResponse(
        session_id=session.id,
        caption="",
        segments=[],
        runtime=session.inference_mode,
        job_id=job.id,
    )


@router.post("/api/narrate/image/ask", response_model=AskResponse)
async def ask_about_image(body: AskRequest, db: Session = Depends(get_db)) -> AskResponse:
    sessions = SessionService(db)
    session = sessions.get(body.session_id)
    if session is None:
        raise AppError("not_found", "Image session not found", status_code=404)
    queue = get_queue()
    job = queue.enqueue(
        session_id=session.id,
        job_type="ask",
        payload={"question": body.question.strip()},
        priority="interactive",
    )
    result = NarrationPipeline(db, queue).process_job(job)
    job.status = "completed"
    job.result = result
    queue.update(job)
    if result.get("command") and result["command"].get("action") != "ask":
        return AskResponse(
            answer="",
            audio_url=None,
            session_id=session.id,
            command=result["command"],
        )
    return AskResponse(
        answer=result.get("answer", ""),
        audio_url=result.get("audio_url"),
        session_id=session.id,
        citations=result.get("citations"),
    )


@router.get("/api/jobs/{job_id}", response_model=JobOut)
async def get_job(job_id: str) -> JobOut:
    job = get_queue().get(job_id)
    if job is None:
        raise AppError("not_found", "Job not found", status_code=404)
    return JobOut(id=job.id, status=job.status, progress=job.progress, result=job.result, error=job.error)


@router.post("/api/jobs/{job_id}/cancel")
async def cancel_job(job_id: str) -> dict:
    ok = get_queue().cancel(job_id)
    if not ok:
        raise AppError("not_found", "Job not found", status_code=404)
    return {"cancelled": True, "job_id": job_id}
