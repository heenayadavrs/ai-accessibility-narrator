from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState

from app.db.session import session_factory
from app.observability.tracing import span
from app.sessions.service import SessionService

router = APIRouter(tags=["ws"])


@router.websocket("/ws/sessions/{session_id}")
async def session_ws(websocket: WebSocket, session_id: str):
    await websocket.accept()
    last_event_id = 0
    # Resume support via query or first message
    if websocket.query_params.get("last_event_id"):
        try:
            last_event_id = int(websocket.query_params["last_event_id"])
        except ValueError:
            last_event_id = 0
    SessionLocal = session_factory()
    try:
        with span("ws.session", session_id=session_id):
            while websocket.client_state == WebSocketState.CONNECTED:
                db = SessionLocal()
                try:
                    events = SessionService(db).events_since(session_id, last_event_id)
                    for ev in events:
                        await websocket.send_json(
                            {
                                "id": ev.id,
                                "type": ev.event_type,
                                "payload": ev.payload,
                                "created_at": ev.created_at.isoformat() if ev.created_at else None,
                            }
                        )
                        last_event_id = ev.id
                finally:
                    db.close()
                # Non-blocking receive for resume / ping
                try:
                    msg = await asyncio.wait_for(websocket.receive_text(), timeout=0.5)
                    data = json.loads(msg) if msg.startswith("{") else {}
                    if "last_event_id" in data:
                        last_event_id = int(data["last_event_id"])
                except asyncio.TimeoutError:
                    pass
                except WebSocketDisconnect:
                    break
    except WebSocketDisconnect:
        return
