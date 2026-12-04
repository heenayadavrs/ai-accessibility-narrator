from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import NarrationSegment, NarrationSession, QATurn, SegmentType, SourceType
from app.inference.registry import resolve
from app.logging_setup import get_logger
from app.queue.jobs import Job, JobQueue
from app.services.segmentation import split_sentences
from app.sessions.service import SessionService

log = get_logger("narration")


class NarrationPipeline:
    def __init__(self, db: Session, queue: JobQueue | None = None):
        self.db = db
        self.sessions = SessionService(db)
        self.queue = queue

    def process_job(self, job: Job) -> dict[str, Any]:
        if job.cancel_requested:
            job.status = "cancelled"
            return {"cancelled": True}
        handlers = {
            "narrate_image": self._narrate_image,
            "ask": self._ask,
            "narrate_page": self._narrate_page,
            "narrate_pdf_page": self._narrate_pdf_page,
            "tts": self._tts_only,
            "screen_frame": self._screen_frame,
        }
        handler = handlers.get(job.job_type)
        if handler is None:
            raise ValueError(f"Unknown job type {job.job_type}")
        return handler(job)

    def _mode(self, session: NarrationSession) -> str:
        return session.inference_mode or "local"

    def _prefs(self, session: NarrationSession) -> dict[str, Any]:
        return session.preferences or {}

    def _audio_url(self, path: Path | None) -> str | None:
        if path is None:
            return None
        return f"/media/{path.name}"

    def _narrate_image(self, job: Job) -> dict[str, Any]:
        session = self.sessions.get(job.session_id)
        if session is None:
            raise ValueError("session missing")
        image_path = Path(job.payload["image_path"])
        mode = self._mode(session)
        verbosity = self._prefs(session).get("verbosity", "detailed")
        captioner = resolve("captioner", mode)
        ocr = resolve("ocr", mode)
        tts = resolve("tts", mode)

        job.progress = 0.1
        caption = captioner.caption(image_path, verbosity=verbosity)
        job.progress = 0.4
        ocr_text = ocr.extract(image_path)
        if ocr_text and len(ocr_text) > 8:
            caption = f"{caption.rstrip('.')} Visible text includes: {ocr_text[:200]}."
        sentences = split_sentences(caption) or [caption]
        segments_out = []
        cursor_ms = 0
        voice = self._prefs(session).get("voice")
        for idx, sentence in enumerate(sentences):
            if job.cancel_requested:
                job.status = "cancelled"
                return {"cancelled": True}
            from app.services.tts import wav_duration_ms

            audio_path = tts.synthesize(sentence, voice=voice, session_id=session.id)
            duration_ms = wav_duration_ms(audio_path)
            tokens = sentence.split()
            words = []
            if tokens:
                step = max(1, duration_ms // len(tokens))
                cursor = 0
                for w in tokens:
                    words.append({"word": w, "start_ms": cursor, "end_ms": cursor + step})
                    cursor += step
            seg = NarrationSegment(
                session_id=session.id,
                ordinal=idx,
                segment_type=SegmentType.caption,
                text=sentence,
                audio_path=str(audio_path),
                start_ms=cursor_ms,
                end_ms=cursor_ms + duration_ms,
                word_timestamps=words or None,
            )
            cursor_ms += duration_ms
            self.db.add(seg)
            segments_out.append(
                {
                    "index": idx,
                    "type": "caption",
                    "text": sentence,
                    "audio_url": self._audio_url(audio_path),
                    "start_ms": seg.start_ms,
                    "end_ms": seg.end_ms,
                    "order": idx + 1,
                    "word_timestamps": words,
                }
            )
            job.progress = 0.4 + 0.5 * ((idx + 1) / len(sentences))
        session.caption = caption
        self.db.add(session)
        self.db.commit()
        self.sessions.emit(session, "narration_ready", {"segments": segments_out, "caption": caption})
        job.progress = 1.0
        return {"session_id": session.id, "caption": caption, "segments": segments_out, "runtime": mode}

    def _ask(self, job: Job) -> dict[str, Any]:
        session = self.sessions.get(job.session_id)
        if session is None:
            raise ValueError("session missing")
        question = job.payload["question"]
        mode = self._mode(session)

        # Command grammar before LLM
        from app.speech.commands import match_command

        cmd = match_command(question)
        if cmd and cmd["action"] != "ask":
            result = {"command": cmd, "session_id": session.id}
            self.sessions.emit(session, "command", result)
            return result

        # RAG if document context exists
        answer = None
        citations: list[dict[str, Any]] = []
        if session.active_document_id or session.source_type in {SourceType.webpage, SourceType.pdf}:
            from app.rag.service import RagService

            rag = RagService(self.db)
            answer, citations = rag.answer(session, question, mode=mode)

        if answer is None and session.source_type == SourceType.image:
            # VQA via captioner+llm local path: reuse BLIP VQA through legacy service when local
            image_path = Path(session.source_ref)
            if mode == "local":
                try:
                    from app.services.vqa import VQAService
                    from app.config import get_settings

                    vqa = VQAService(get_settings().vqa_model_id)
                    answer = vqa.ask(image_path, question)
                except Exception:  # noqa: BLE001
                    llm = resolve("llm", mode)
                    answer = llm.complete(question, context=session.caption or "")
            else:
                captioner = resolve("captioner", mode)
                # Cloud: ask as captioner prompt about image
                answer = captioner.caption(image_path, verbosity="detailed")

        if answer is None:
            llm = resolve("llm", mode)
            answer = llm.complete(question, context=session.caption or "")

        tts = resolve("tts", mode)
        voice = self._prefs(session).get("voice")
        audio_path = tts.synthesize(answer, voice=voice, session_id=session.id)
        turn = QATurn(
            session_id=session.id,
            question=question,
            answer=answer,
            audio_path=str(audio_path),
            citations=citations or None,
        )
        self.db.add(turn)
        next_ordinal = len(session.segments)
        self.db.add(
            NarrationSegment(
                session_id=session.id,
                ordinal=next_ordinal,
                segment_type=SegmentType.answer,
                text=answer,
                audio_path=str(audio_path),
            )
        )
        self.db.commit()
        self.sessions.append_context(session, question, answer)
        out = {
            "answer": answer,
            "audio_url": self._audio_url(audio_path),
            "session_id": session.id,
            "citations": citations,
        }
        self.sessions.emit(session, "answer_ready", out)
        return out

    def _narrate_page(self, job: Job) -> dict[str, Any]:
        session = self.sessions.get(job.session_id)
        if session is None:
            raise ValueError("session missing")
        url = job.payload["url"]
        mode = self._mode(session)
        from app.documents.web import fetch_page_safe

        result = fetch_page_safe(url)
        if result.parse_status == "error" and not result.segments:
            raise ValueError(result.warning or "Could not parse page")

        tts = resolve("tts", mode)
        voice = self._prefs(session).get("voice")
        narratable: list[tuple[str, str]] = []
        if result.warning:
            narratable.append(("warning", result.warning))
        for seg in result.segments:
            if seg.type == "paragraph":
                for part in split_sentences(seg.text) or [seg.text]:
                    narratable.append((seg.type, part))
            else:
                narratable.append((seg.type, seg.text))

        type_map = {
            "heading": SegmentType.heading,
            "paragraph": SegmentType.paragraph,
            "link": SegmentType.link,
            "button": SegmentType.button,
            "image_alt": SegmentType.image_alt,
            "warning": SegmentType.warning,
        }
        segments_out = []
        cursor_ms = 0
        from app.services.tts import wav_duration_ms
        from app.rag.service import RagService

        texts_for_rag: list[tuple[str, str | None, int | None]] = []
        for idx, (seg_type, text) in enumerate(narratable):
            if job.cancel_requested:
                job.status = "cancelled"
                return {"cancelled": True}
            audio_path = tts.synthesize(text, voice=voice, session_id=session.id)
            duration_ms = wav_duration_ms(audio_path)
            section_id = f"s{idx}"
            self.db.add(
                NarrationSegment(
                    session_id=session.id,
                    ordinal=idx,
                    segment_type=type_map.get(seg_type, SegmentType.paragraph),
                    text=text,
                    audio_path=str(audio_path),
                    start_ms=cursor_ms,
                    end_ms=cursor_ms + duration_ms,
                    section_id=section_id,
                )
            )
            segments_out.append(
                {
                    "index": idx,
                    "type": seg_type,
                    "text": text,
                    "audio_url": self._audio_url(audio_path),
                    "start_ms": cursor_ms,
                    "end_ms": cursor_ms + duration_ms,
                    "order": idx + 1,
                    "section_id": section_id,
                }
            )
            texts_for_rag.append((text, section_id, None))
            cursor_ms += duration_ms
            job.progress = (idx + 1) / max(1, len(narratable))
            if idx == 0:
                self.sessions.emit(session, "segment_ready", {"segment": segments_out[0]})

        session.parse_status = result.parse_status
        self.db.add(session)
        self.db.commit()
        RagService(self.db).index_texts(session.id, texts_for_rag)
        self.sessions.emit(
            session,
            "narration_ready",
            {"segments": segments_out, "parse_status": result.parse_status},
        )
        return {
            "session_id": session.id,
            "segments": segments_out,
            "parse_status": result.parse_status,
            "runtime": mode,
            "warning": result.warning,
        }

    def _narrate_pdf_page(self, job: Job) -> dict[str, Any]:
        from app.documents.pdf import process_pdf_page

        return process_pdf_page(self.db, job)

    def _tts_only(self, job: Job) -> dict[str, Any]:
        session = self.sessions.get(job.session_id)
        mode = self._mode(session) if session else "local"
        tts = resolve("tts", mode)
        path = tts.synthesize(job.payload["text"], session_id=job.session_id)
        return {"audio_url": self._audio_url(path)}

    def _screen_frame(self, job: Job) -> dict[str, Any]:
        from app.vision.screen import narrate_frame

        return narrate_frame(self.db, job)
