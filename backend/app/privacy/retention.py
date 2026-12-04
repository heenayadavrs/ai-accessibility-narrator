from __future__ import annotations

from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import Chunk, Document, DocumentPage, EventLog, InferenceJob, NarrationSegment, NarrationSession, QATurn
from app.logging_setup import get_logger

log = get_logger("privacy")


def delete_session_data(db: Session, session: NarrationSession) -> dict[str, int]:
    counts = {"segments": 0, "qa": 0, "chunks": 0, "events": 0, "files": 0}
    settings = get_settings()
    # Collect file paths before delete
    paths: list[Path] = []
    if session.source_ref:
        p = Path(session.source_ref)
        if p.exists() and str(settings.upload_dir) in str(p.resolve()):
            paths.append(p)
    for seg in list(session.segments):
        if seg.audio_path:
            paths.append(Path(seg.audio_path))
        counts["segments"] += 1
    for turn in list(session.qa_turns):
        if turn.audio_path:
            paths.append(Path(turn.audio_path))
        counts["qa"] += 1
    counts["chunks"] = db.query(Chunk).filter(Chunk.session_id == session.id).delete()
    counts["events"] = db.query(EventLog).filter(EventLog.session_id == session.id).delete()
    db.query(InferenceJob).filter(InferenceJob.session_id == session.id).delete()
    docs = db.query(Document).filter(Document.session_id == session.id).all()
    for doc in docs:
        db.query(DocumentPage).filter(DocumentPage.document_id == doc.id).delete()
        db.delete(doc)
    db.delete(session)
    db.commit()
    for path in paths:
        try:
            if path.exists():
                path.unlink()
                counts["files"] += 1
        except Exception:  # noqa: BLE001
            pass
    log.info("session_deleted", session_id=session.id, **counts)
    return counts


def delete_user_data(db: Session, user_id: str) -> dict[str, int]:
    sessions = db.query(NarrationSession).filter(NarrationSession.user_id == user_id).all()
    totals = {"sessions": 0, "segments": 0, "qa": 0, "chunks": 0, "events": 0, "files": 0}
    for session in sessions:
        c = delete_session_data(db, session)
        totals["sessions"] += 1
        for k, v in c.items():
            totals[k] = totals.get(k, 0) + v
    # Verify nothing left
    remaining = db.query(NarrationSession).filter(NarrationSession.user_id == user_id).count()
    remaining_chunks = (
        db.query(Chunk)
        .filter(Chunk.session_id.in_([s.id for s in sessions] or ["__none__"]))
        .count()
    )
    totals["remaining_sessions"] = remaining
    totals["remaining_chunks"] = remaining_chunks
    return totals


def cleanup_expired(db: Session) -> int:
    now = datetime.utcnow()
    expired = (
        db.query(NarrationSession)
        .filter(NarrationSession.expires_at.isnot(None), NarrationSession.expires_at < now)
        .all()
    )
    for session in expired:
        delete_session_data(db, session)
    return len(expired)
