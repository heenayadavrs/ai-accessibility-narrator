from app.db.session import init_db, session_factory
from app.db.models import SourceType
from app.rag.service import RagService
from app.sessions.service import SessionService


def setup_module():
    init_db()


def test_rag_index_and_retrieve():
    db = session_factory()()
    session = SessionService(db).create(source_type=SourceType.webpage, source_ref="fixture:x")
    rag = RagService(db)
    rag.index_texts(
        session.id,
        [
            ("Screen fatigue happens when breaks are skipped.", "s0", 1),
            ("Blue shirts appear in the product photo.", "s1", 1),
        ],
    )
    hits = rag.retrieve(session.id, "screen fatigue breaks")
    assert hits
    answer, citations = rag.answer(session, "What causes screen fatigue?", mode="local")
    assert answer
    assert citations
    db.close()
