from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image
from sqlalchemy.orm import Session

from app.db.models import NarrationSegment, SegmentType
from app.inference.registry import resolve
from app.queue.jobs import Job
from app.sessions.service import SessionService

# Latest-frame queue: session_id -> (hash, path)
_LATEST: dict[str, tuple[str, str]] = {}
_LAST_NARRATED_HASH: dict[str, str] = {}


def _phash(image_path: Path) -> str:
    img = Image.open(image_path).convert("RGB")
    try:
        import imagehash

        return str(imagehash.phash(img))
    except Exception:  # noqa: BLE001
        return str(hash(img.tobytes()))


def submit_frame(session_id: str, image_path: Path) -> bool:
    """Keep only the latest frame. Returns True if hash changed vs last narrated."""
    ph = _phash(image_path)
    _LATEST[session_id] = (ph, str(image_path))
    return _LAST_NARRATED_HASH.get(session_id) != ph


def narrate_frame(db: Session, job: Job) -> dict[str, Any]:
    sessions = SessionService(db)
    session = sessions.get(job.session_id)
    if session is None:
        raise ValueError("session missing")
    latest = _LATEST.get(session.id)
    path = Path(job.payload.get("image_path") or (latest[1] if latest else ""))
    if not path.exists():
        raise ValueError("frame missing")
    ph = _phash(path)
    force = bool(job.payload.get("force"))
    if not force and _LAST_NARRATED_HASH.get(session.id) == ph:
        return {"skipped": True, "reason": "unchanged"}
    # Drop stale: if a newer frame exists with different hash, skip this job
    if latest and latest[0] != ph and Path(latest[1]).exists() and not force:
        return {"skipped": True, "reason": "stale"}

    mode = session.inference_mode or "local"
    verbosity = (session.preferences or {}).get("verbosity", "detailed")
    if job.payload.get("verbosity"):
        verbosity = job.payload["verbosity"]
    captioner = resolve("captioner", mode)
    tts = resolve("tts", mode)
    caption = captioner.caption(path, verbosity=verbosity)
    audio = tts.synthesize(caption, voice=(session.preferences or {}).get("voice"), session_id=session.id)
    from app.services.tts import wav_duration_ms

    duration = wav_duration_ms(audio)
    ordinal = len(session.segments)
    db.add(
        NarrationSegment(
            session_id=session.id,
            ordinal=ordinal,
            segment_type=SegmentType.caption,
            text=caption,
            audio_path=str(audio),
            end_ms=duration,
        )
    )
    db.commit()
    _LAST_NARRATED_HASH[session.id] = ph
    out = {
        "session_id": session.id,
        "caption": caption,
        "audio_url": f"/media/{audio.name}",
        "hash": ph,
    }
    sessions.emit(session, "screen_narration", out)
    return out
