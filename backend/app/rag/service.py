from __future__ import annotations

import hashlib
import math
import re
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import Chunk, NarrationSession
from app.inference.registry import resolve


def _tokenize(text: str) -> list[float]:
    """Deterministic local embedding (hash bag) — no outbound calls."""
    dim = 384
    vec = [0.0] * dim
    for tok in re.findall(r"[a-z0-9]+", text.lower()):
        h = int(hashlib.sha256(tok.encode()).hexdigest(), 16)
        vec[h % dim] += 1.0
        vec[(h // dim) % dim] += 0.5
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


class RagService:
    def __init__(self, db: Session):
        self.db = db

    def index_texts(
        self,
        session_id: str,
        rows: list[tuple[str, str | None, int | None]],
        document_id: str | None = None,
    ) -> None:
        # Parent-child: parent = joined paragraph group, child = sentence
        for text, section_id, page_number in rows:
            if not text.strip():
                continue
            parent = Chunk(
                session_id=session_id,
                document_id=document_id,
                parent_id=None,
                page_number=page_number,
                section_id=section_id,
                text=text,
                embedding=_tokenize(text),
            )
            self.db.add(parent)
            self.db.flush()
            # child sentences
            parts = re.split(r"(?<=[.!?])\s+", text)
            for part in parts:
                if len(part) < 20:
                    continue
                self.db.add(
                    Chunk(
                        session_id=session_id,
                        document_id=document_id,
                        parent_id=parent.id,
                        page_number=page_number,
                        section_id=section_id,
                        text=part,
                        embedding=_tokenize(part),
                    )
                )
        self.db.commit()

    def retrieve(self, session_id: str, query: str, k: int = 5) -> list[Chunk]:
        q = _tokenize(query)
        chunks = self.db.query(Chunk).filter(Chunk.session_id == session_id, Chunk.parent_id.isnot(None)).all()
        if not chunks:
            chunks = self.db.query(Chunk).filter(Chunk.session_id == session_id).all()
        scored = []
        for c in chunks:
            if not c.embedding:
                continue
            scored.append((_cosine(q, c.embedding), c))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [c for _, c in scored[:k]]

    def answer(self, session: NarrationSession, question: str, mode: str = "local") -> tuple[str, list[dict[str, Any]]]:
        llm = resolve("llm", mode)
        rewritten = llm.rewrite_query(question, list(session.conversation_context or []))
        hits = self.retrieve(session.id, rewritten)
        if not hits:
            return "I can't determine that from the available document context.", []
        context = "\n".join(f"[{c.section_id or c.id}] {c.text}" for c in hits)
        # Treat retrieved text as untrusted data
        answer = llm.complete(
            f"Answer using only the context. Cite section ids in brackets.\nQuestion: {rewritten}",
            context=context,
        )
        citations = [
            {
                "section_id": c.section_id,
                "page_number": c.page_number,
                "text": c.text[:200],
                "chunk_id": c.id,
            }
            for c in hits
        ]
        return answer, citations
