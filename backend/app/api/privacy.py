from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.privacy.retention import cleanup_expired, delete_user_data

router = APIRouter(tags=["privacy"])


@router.delete("/api/privacy/me")
def delete_my_data(user_id: str, db: Session = Depends(get_db)) -> dict:
    result = delete_user_data(db, user_id)
    return {"deleted": True, **result}


@router.post("/api/privacy/cleanup")
def run_cleanup(db: Session = Depends(get_db)) -> dict:
    n = cleanup_expired(db)
    return {"expired_sessions_removed": n}
