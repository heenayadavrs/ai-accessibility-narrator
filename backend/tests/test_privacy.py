from __future__ import annotations

from pathlib import Path

from app.config import get_settings
from app.db.models import Chunk, NarrationSegment, NarrationSession, SegmentType, SourceType
from app.db.session import init_db, session_factory
from app.privacy.keys import KeyManager
from app.privacy.retention import delete_user_data


def setup_module():
    init_db()


def test_encrypt_decrypt_roundtrip():
    km = KeyManager("test-master-key-32-bytes-long!!")
    token = km.encrypt_bytes("user-a", b"secret-transcript")
    assert token != b"secret-transcript"
    assert km.decrypt_bytes("user-a", token) == b"secret-transcript"


def test_delete_my_data_removes_all(tmp_path, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    monkeypatch.setattr(settings, "audio_dir", tmp_path)
    init_db()
    SessionLocal = session_factory()
    db = SessionLocal()
    user_id = "user-delete-me"
    session = NarrationSession(
        user_id=user_id,
        source_type=SourceType.image,
        source_ref=str(tmp_path / "img.png"),
        privacy_mode="local",
        inference_mode="local",
    )
    (tmp_path / "img.png").write_bytes(b"png")
    audio = tmp_path / "a.wav"
    audio.write_bytes(b"RIFF")
    db.add(session)
    db.flush()
    db.add(
        NarrationSegment(
            session_id=session.id,
            ordinal=0,
            segment_type=SegmentType.caption,
            text="hello",
            audio_path=str(audio),
        )
    )
    db.add(Chunk(session_id=session.id, text="hello world", embedding=[0.1, 0.2]))
    db.commit()
    sid = session.id
    result = delete_user_data(db, user_id)
    assert result["sessions"] == 1
    assert result["remaining_sessions"] == 0
    assert db.get(NarrationSession, sid) is None
    assert db.query(Chunk).filter(Chunk.session_id == sid).count() == 0
    assert not audio.exists()
    db.close()
