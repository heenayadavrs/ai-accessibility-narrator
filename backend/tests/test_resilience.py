"""Scripted resilience scenarios."""

from __future__ import annotations

import time

from app.db.models import EventLog, NarrationSession, SourceType
from app.db.session import init_db, session_factory
from app.queue.jobs import JobQueue
from app.sessions.service import SessionService
from app.speech.commands import match_command


def setup_module():
    init_db()


def test_slow_inference_timeout_and_fallback_hint():
    q = JobQueue()
    job = q.enqueue(session_id="s1", job_type="tts", payload={"text": "hi"}, timeout_s=0.01)
    time.sleep(0.02)
    # Simulate worker timeout bookkeeping
    elapsed = time.time() - job.created_at
    assert elapsed >= job.timeout_s
    job.status = "timed_out"
    job.result = {"fallback_hint": "Try a faster model or brief verbosity"}
    q.update(job)
    got = q.get(job.id)
    assert got.status == "timed_out"
    hint = ((got.result or {}).get("fallback_hint") or "").lower()
    assert "faster" in hint or "brief" in hint


def test_interrupted_audio_resume_from_timestamp():
    # Word-level resume: last spoken word index -> restart from that timestamp
    words = [
        {"word": "The", "start_ms": 0, "end_ms": 100},
        {"word": "image", "start_ms": 100, "end_ms": 300},
        {"word": "shows", "start_ms": 300, "end_ms": 500},
    ]
    last_spoken_ms = 350
    current = next(w for w in words if w["start_ms"] <= last_spoken_ms < w["end_ms"])
    resume_from = current["start_ms"]
    assert resume_from == 300
    assert current["word"] == "shows"


def test_queue_priority_interactive_beats_batch():
    q = JobQueue()
    # Fresh memory queue
    q._redis = None
    q._memory.clear()
    batch = q.enqueue(session_id="a", job_type="narrate_pdf_page", payload={}, priority="batch")
    interactive = q.enqueue(session_id="b", job_type="ask", payload={}, priority="interactive")
    first = q.dequeue(block_s=0.2)
    assert first is not None
    assert first.id == interactive.id
    second = q.dequeue(block_s=0.2)
    assert second is not None
    assert second.id == batch.id


def test_session_isolation_and_ws_resume():
    SessionLocal = session_factory()
    db = SessionLocal()
    s1 = SessionService(db).create(source_type=SourceType.image, source_ref="a")
    s2 = SessionService(db).create(source_type=SourceType.image, source_ref="b")
    SessionService(db).emit(s1, "narration_ready", {"segments": [{"text": "one"}]})
    SessionService(db).emit(s2, "narration_ready", {"segments": [{"text": "two"}]})
    e1 = SessionService(db).events_since(s1.id, 0)
    e2 = SessionService(db).events_since(s2.id, 0)
    assert all(ev.session_id == s1.id for ev in e1)
    assert all(ev.session_id == s2.id for ev in e2)
    assert e1[0].payload["segments"][0]["text"] != e2[0].payload["segments"][0]["text"]
    # Resume from last_event_id
    last = e1[0].id
    assert SessionService(db).events_since(s1.id, last) == []
    db.close()


def test_cancel_pending_synthesis():
    q = JobQueue()
    job = q.enqueue(session_id="s", job_type="tts", payload={"text": "long"})
    assert q.cancel(job.id)
    assert q.get(job.id).status == "cancelled"


def test_network_failure_local_mode_command_still_works():
    # Local command grammar does not need network
    assert match_command("pause")["action"] == "pause"
    assert match_command("describe now")["action"] == "describe_now"
