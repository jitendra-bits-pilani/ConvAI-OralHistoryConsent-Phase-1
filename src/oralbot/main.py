"""
FastAPI entry point.

Run:   uvicorn oralbot.main:app --app-dir src --reload
Docs:  http://127.0.0.1:8000/docs     Chat UI: http://127.0.0.1:8000/

Owner: Jitendra Rajput
"""
import logging
import threading
import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, config, db
from .dialogue import DialogueManager, ROLES

logging.basicConfig(level=config.LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("oralbot.api")

STATIC_DIR = Path(__file__).parent / "static"


class ChatIn(BaseModel):
    message: str = Field(..., description="What the user typed")
    session_id: Optional[str] = Field(None, description="Leave empty to start a new conversation")
    role: Optional[str] = Field(None, description="researcher | teacher | curator | archivist")


class ChatOut(BaseModel):
    session_id: str
    reply: str
    intent: Optional[str] = None
    nlu_score: Optional[float] = None
    action: Optional[dict] = None
    state: dict


def create_app(db_path=None):
    app = FastAPI(title="Oral History Consent & Quotation Clearance Assistant",
                  version=__version__,
                  description="Group 40 - Conversational AI Assignment 1 (Phase I)")

    conn = db.get_conn(db_path)
    db.init_db(conn, seed=True)
    manager = DialogueManager(conn)
    # sqlite connection is shared, so one chat turn at a time (fine for phase 1 load)
    lock = threading.Lock()

    app.state.conn = conn
    app.state.manager = manager

    @app.get("/", include_in_schema=False)
    def chat_page():
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/health")
    def health():
        try:
            conn.execute("SELECT 1").fetchone()
            return {"status": "ok", "version": __version__, "db": "ok"}
        except Exception as exc:
            return {"status": "degraded", "db": str(exc)}

    @app.post("/chat", response_model=ChatOut)
    def chat(body: ChatIn):
        if body.role and body.role not in ROLES:
            raise HTTPException(status_code=422, detail=f"role must be one of {ROLES}")
        sid = body.session_id or uuid.uuid4().hex[:12]
        with lock:
            out = manager.handle(sid, body.message, role=body.role)
        log.info("session=%s intent=%s action=%s", sid, out["intent"],
                 (out["action"] or {}).get("status"))
        return out

    @app.get("/sessions/{session_id}")
    def session_detail(session_id: str):
        state = db.load_session(conn, session_id)
        if state is None:
            raise HTTPException(404, "session not found")
        return {"state": state, "turns": db.get_turns(conn, session_id)}

    @app.get("/interviews")
    def interviews():
        return db.list_interviews(conn)

    @app.get("/interviews/{interview_id}/consent")
    def consent(interview_id: str):
        if db.get_interview(conn, interview_id) is None:
            raise HTTPException(404, "interview not found")
        return {"current": db.get_current_consent(conn, interview_id),
                "history": db.get_consent_history(conn, interview_id)}

    @app.get("/requests")
    def requests_list(interview_id: Optional[str] = None, status: Optional[str] = None):
        return db.list_use_requests(conn, interview_id=interview_id, status=status)

    @app.get("/audit")
    def audit(limit: int = 50):
        return db.get_audit(conn, limit=min(limit, 500))

    return app


app = create_app()
