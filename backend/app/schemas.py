from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class SegmentOut(BaseModel):
    index: int
    type: str
    text: str
    audio_url: str | None = None
    start_ms: int = 0
    end_ms: int = 0
    order: int | None = None
    page_number: int | None = None
    section_id: str | None = None
    word_timestamps: list[dict[str, Any]] | None = None


class ImageNarrateResponse(BaseModel):
    session_id: str
    caption: str
    segments: list[SegmentOut]
    runtime: str
    latency_ms: int | None = None
    job_id: str | None = None


class AskRequest(BaseModel):
    session_id: str
    question: str = Field(min_length=1)


class AskResponse(BaseModel):
    answer: str
    audio_url: str | None = None
    session_id: str
    citations: list[dict[str, Any]] | None = None
    command: dict[str, Any] | None = None


class PageNarrateRequest(BaseModel):
    url: str
    inference_mode: str | None = None
    user_id: str | None = None


class PageNarrateResponse(BaseModel):
    session_id: str
    segments: list[SegmentOut]
    parse_status: str
    runtime: str
    warning: str | None = None
    job_id: str | None = None


class PdfNarrateResponse(BaseModel):
    session_id: str
    document_id: str
    job_ids: list[str]
    page_count: int


class QATurnOut(BaseModel):
    question: str
    answer: str
    audio_url: str | None = None
    citations: list[dict[str, Any]] | None = None


class SessionOut(BaseModel):
    id: str
    source_type: str
    caption: str | None = None
    parse_status: str | None = None
    privacy_mode: str
    inference_mode: str
    preferences: dict[str, Any] | None = None
    segments: list[SegmentOut] = []
    qa_turns: list[QATurnOut] = []
    last_event_id: int = 0


class ModelStatus(BaseModel):
    name: str
    ready: bool
    detail: str | None = None


class HealthResponse(BaseModel):
    status: str
    runtime: str
    privacy_mode: str
    models: list[ModelStatus]
    queue: str | None = None


class PreferencesUpdate(BaseModel):
    user_id: str
    speed: float | None = None
    voice: str | None = None
    verbosity: str | None = None
    language: str | None = None
    table_style: str | None = None
    chart_style: str | None = None
    retention: str | None = None


class JobOut(BaseModel):
    id: str
    status: str
    progress: float
    result: dict[str, Any] | None = None
    error: str | None = None


class ScreenFrameResponse(BaseModel):
    session_id: str
    job_id: str
    changed: bool
