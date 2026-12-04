from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.models import UserPreference
from app.db.session import get_db
from app.schemas import PreferencesUpdate

router = APIRouter(tags=["preferences"])


@router.put("/api/preferences")
def upsert_preferences(body: PreferencesUpdate, db: Session = Depends(get_db)) -> dict:
    row = db.get(UserPreference, body.user_id)
    if row is None:
        row = UserPreference(user_id=body.user_id)
        db.add(row)
    for field in ("speed", "voice", "verbosity", "language", "table_style", "chart_style", "retention"):
        val = getattr(body, field)
        if val is not None:
            setattr(row, field, val)
    row.updated_at = datetime.utcnow()
    db.commit()
    return {
        "user_id": row.user_id,
        "speed": row.speed,
        "voice": row.voice,
        "verbosity": row.verbosity,
        "language": row.language,
        "table_style": row.table_style,
        "chart_style": row.chart_style,
        "retention": row.retention,
    }


@router.get("/api/preferences/{user_id}")
def get_preferences(user_id: str, db: Session = Depends(get_db)) -> dict:
    row = db.get(UserPreference, user_id)
    if row is None:
        return {"user_id": user_id, "defaults": True}
    return {
        "user_id": row.user_id,
        "speed": row.speed,
        "voice": row.voice,
        "verbosity": row.verbosity,
        "language": row.language,
        "table_style": row.table_style,
        "chart_style": row.chart_style,
        "retention": row.retention,
    }
