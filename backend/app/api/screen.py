from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.db.models import SourceType
from app.db.session import get_db
from app.ingest.uploads import save_upload
from app.queue.jobs import get_queue
from app.schemas import ScreenFrameResponse
from app.sessions.service import SessionService
from app.vision.screen import submit_frame

router = APIRouter(tags=["screen"])


@router.post("/api/narrate/screen", response_model=ScreenFrameResponse)
async def narrate_screen(
    image: UploadFile = File(...),
    session_id: str | None = Form(None),
    force: bool = Form(False),
    verbosity: str | None = Form(None),
    inference_mode: str | None = Form(None),
    user_id: str | None = Form(None),
    db: Session = Depends(get_db),
) -> ScreenFrameResponse:
    path = save_upload(image, user_id=user_id)
    sessions = SessionService(db)
    if session_id:
        session = sessions.get(session_id)
        if session is None:
            session = sessions.create(
                source_type=SourceType.screen,
                source_ref=str(path),
                user_id=user_id,
                inference_mode=inference_mode,
            )
    else:
        session = sessions.create(
            source_type=SourceType.screen,
            source_ref=str(path),
            user_id=user_id,
            inference_mode=inference_mode,
        )
    changed = submit_frame(session.id, path) or force
    queue = get_queue()
    job = queue.enqueue(
        session_id=session.id,
        job_type="screen_frame",
        payload={"image_path": str(path), "force": force, "verbosity": verbosity},
        priority="interactive",
    )
    if changed or force:
        from app.narration.pipeline import NarrationPipeline

        NarrationPipeline(db, queue).process_job(job)
        job.status = "completed"
        queue.update(job)
    else:
        job.status = "completed"
        job.result = {"skipped": True, "reason": "unchanged"}
        queue.update(job)
    return ScreenFrameResponse(session_id=session.id, job_id=job.id, changed=changed or force)
