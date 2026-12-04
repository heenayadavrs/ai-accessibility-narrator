from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.errors import AppError
from app.schemas import QATurnOut, SegmentOut, SessionOut
from app.sessions.service import SessionService

router = APIRouter(tags=["sessions"])


def _audio_url(path: str | None) -> str | None:
    if not path:
        return None
    return f"/media/{Path(path).name}"


@router.get("/api/sessions/{session_id}", response_model=SessionOut)
def get_session(session_id: str, db: Session = Depends(get_db)) -> SessionOut:
    session = SessionService(db).get(session_id)
    if session is None:
        raise AppError("not_found", "Session not found", status_code=404)
    return SessionOut(
        id=session.id,
        source_type=session.source_type.value,
        caption=session.caption,
        parse_status=session.parse_status,
        privacy_mode=session.privacy_mode,
        inference_mode=session.inference_mode,
        preferences=session.preferences,
        last_event_id=session.last_event_id or 0,
        segments=[
            SegmentOut(
                index=s.ordinal,
                type=s.segment_type.value,
                text=s.text,
                audio_url=_audio_url(s.audio_path),
                start_ms=s.start_ms,
                end_ms=s.end_ms,
                order=s.ordinal + 1,
                page_number=s.page_number,
                section_id=s.section_id,
                word_timestamps=s.word_timestamps,
            )
            for s in session.segments
        ],
        qa_turns=[
            QATurnOut(
                question=t.question,
                answer=t.answer,
                audio_url=_audio_url(t.audio_path),
                citations=t.citations,
            )
            for t in session.qa_turns
        ],
    )
