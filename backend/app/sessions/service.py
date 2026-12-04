from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import EventLog, NarrationSession, SourceType, UserPreference


DEFAULT_PREFS = {
    "speed": 1.0,
    "voice": "en_US-libritts-high",
    "verbosity": "detailed",
    "language": "en",
    "table_style": "row_by_row",
    "chart_style": "axes_and_trend",
}


class SessionService:
    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()

    def create(
        self,
        *,
        source_type: SourceType,
        source_ref: str = "",
        user_id: str | None = None,
        inference_mode: str | None = None,
        preferences: dict[str, Any] | None = None,
        retention: str | None = None,
    ) -> NarrationSession:
        prefs = {**DEFAULT_PREFS, **(preferences or {})}
        if user_id:
            up = self.db.get(UserPreference, user_id)
            if up:
                prefs.update(
                    {
                        "speed": up.speed,
                        "voice": up.voice,
                        "verbosity": up.verbosity,
                        "language": up.language,
                        "table_style": up.table_style,
                        "chart_style": up.chart_style,
                    }
                )
                retention = retention or up.retention
        retention = retention or self.settings.retention_default
        hours = {"session": 0, "24h": 24, "7d": 168}.get(retention, 24)
        expires = datetime.utcnow() + timedelta(hours=hours) if hours else datetime.utcnow() + timedelta(hours=1)
        mode = (inference_mode or self.settings.runtime_mode or "local").lower()
        if mode not in {"local", "cloud"}:
            mode = "local"
        session = NarrationSession(
            source_type=source_type,
            source_ref=source_ref,
            user_id=user_id,
            privacy_mode=mode,
            inference_mode=mode,
            preferences=prefs,
            conversation_context=[],
            retention=retention,
            expires_at=expires,
        )
        self.db.add(session)
        self.db.commit()
        self.db.refresh(session)
        return session

    def get(self, session_id: str) -> NarrationSession | None:
        return self.db.get(NarrationSession, session_id)

    def append_context(self, session: NarrationSession, question: str, answer: str) -> None:
        ctx = list(session.conversation_context or [])
        ctx.append({"question": question, "answer": answer})
        session.conversation_context = ctx[-20:]
        self.db.add(session)
        self.db.commit()

    def emit(self, session: NarrationSession, event_type: str, payload: dict[str, Any] | None = None) -> EventLog:
        event = EventLog(session_id=session.id, event_type=event_type, payload=payload or {})
        self.db.add(event)
        session.last_event_id = (session.last_event_id or 0) + 1
        self.db.add(session)
        self.db.commit()
        self.db.refresh(event)
        return event

    def events_since(self, session_id: str, last_event_id: int = 0) -> list[EventLog]:
        return (
            self.db.query(EventLog)
            .filter(EventLog.session_id == session_id, EventLog.id > last_event_id)
            .order_by(EventLog.id.asc())
            .all()
        )
