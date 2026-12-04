from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

try:
    from pgvector.sqlalchemy import Vector

    _HAS_PGVECTOR = True
except Exception:  # noqa: BLE001
    _HAS_PGVECTOR = False
    Vector = None  # type: ignore


class SourceType(str, enum.Enum):
    image = "image"
    webpage = "webpage"
    pdf = "pdf"
    screen = "screen"


class SegmentType(str, enum.Enum):
    caption = "caption"
    heading = "heading"
    paragraph = "paragraph"
    link = "link"
    button = "button"
    image_alt = "image_alt"
    answer = "answer"
    warning = "warning"
    table_row = "table_row"
    chart = "chart"
    page_break = "page_break"


class JobStatus(str, enum.Enum):
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"
    timed_out = "timed_out"


class JobPriority(str, enum.Enum):
    interactive = "interactive"
    batch = "batch"


def _uuid() -> str:
    return str(uuid.uuid4())


class NarrationSession(Base):
    __tablename__ = "narration_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    source_type: Mapped[SourceType] = mapped_column(Enum(SourceType), nullable=False)
    source_ref: Mapped[str] = mapped_column(Text, nullable=False, default="")
    privacy_mode: Mapped[str] = mapped_column(String(64), default="local")
    inference_mode: Mapped[str] = mapped_column(String(16), default="local")
    caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    parse_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    preferences: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    conversation_context: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    active_document_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    retention: Mapped[str] = mapped_column(String(16), default="24h")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_event_id: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    segments: Mapped[list[NarrationSegment]] = relationship(
        "NarrationSegment",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="NarrationSegment.ordinal",
    )
    qa_turns: Mapped[list[QATurn]] = relationship(
        "QATurn",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="QATurn.created_at",
    )
    events: Mapped[list[EventLog]] = relationship(
        "EventLog",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="EventLog.id",
    )


class NarrationSegment(Base):
    __tablename__ = "narration_segments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("narration_sessions.id"), nullable=False, index=True)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    segment_type: Mapped[SegmentType] = mapped_column(Enum(SegmentType), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    audio_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_ms: Mapped[int] = mapped_column(Integer, default=0)
    end_ms: Mapped[int] = mapped_column(Integer, default=0)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    section_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    word_timestamps: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)

    session: Mapped[NarrationSession] = relationship("NarrationSession", back_populates="segments")


class QATurn(Base):
    __tablename__ = "qa_turns"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("narration_sessions.id"), nullable=False, index=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    audio_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    citations: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    session: Mapped[NarrationSession] = relationship("NarrationSession", back_populates="qa_turns")


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("narration_sessions.id"), nullable=False, index=True)
    title: Mapped[str | None] = mapped_column(String(512), nullable=True)
    source_path: Mapped[str] = mapped_column(Text, nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    pages: Mapped[list[DocumentPage]] = relationship(
        "DocumentPage", back_populates="document", cascade="all, delete-orphan", order_by="DocumentPage.page_number"
    )


class DocumentPage(Base):
    __tablename__ = "document_pages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), nullable=False, index=True)
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, default="")
    layout: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    ocr_used: Mapped[bool] = mapped_column(Boolean, default=False)

    document: Mapped[Document] = relationship("Document", back_populates="pages")


class Chunk(Base):
    __tablename__ = "chunks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    document_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    parent_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    section_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    # Store embedding as JSON list for sqlite; pgvector column used when available via migration.
    embedding: Mapped[list[float] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class InferenceJob(Base):
    __tablename__ = "inference_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    job_type: Mapped[str] = mapped_column(String(64), nullable=False)
    priority: Mapped[JobPriority] = mapped_column(Enum(JobPriority), default=JobPriority.interactive)
    status: Mapped[JobStatus] = mapped_column(Enum(JobStatus), default=JobStatus.queued)
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    timeout_s: Mapped[float] = mapped_column(Float, default=120.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class EventLog(Base):
    __tablename__ = "event_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("narration_sessions.id"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    session: Mapped[NarrationSession] = relationship("NarrationSession", back_populates="events")


class UserPreference(Base):
    __tablename__ = "user_preferences"

    user_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    speed: Mapped[float] = mapped_column(Float, default=1.0)
    voice: Mapped[str] = mapped_column(String(128), default="en_US-libritts-high")
    verbosity: Mapped[str] = mapped_column(String(32), default="detailed")
    language: Mapped[str] = mapped_column(String(16), default="en")
    table_style: Mapped[str] = mapped_column(String(32), default="row_by_row")
    chart_style: Mapped[str] = mapped_column(String(32), default="axes_and_trend")
    retention: Mapped[str] = mapped_column(String(16), default="24h")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
