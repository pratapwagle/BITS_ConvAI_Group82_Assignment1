"""HTTP API for the travel planner.

Every conversation decision happens in handle_turn.
This file only checks the session, rejects a bad message, and returns JSON.

Run it with:
    uvicorn src.api:app --port 8000
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from src.orchestrator import handle_turn
from src.preprocess import PreprocessError, preprocess
from src.memory.store import SqliteMemory
from src.standins import StandInExtractor
from src.tools import CatalogueTools

app = FastAPI(title="Constraint-Aware Travel Planner")

# Task 3 memory and Task 2 tools are connected. Task 4 replaces the extractor.
memory = SqliteMemory()  # Task 3: SQLite file data/sessions.sqlite
extractor = StandInExtractor()
tools = CatalogueTools()


class MessageIn(BaseModel):
    text: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/sessions")
def create_session():
    # L3: a session is an explicit task row, created before the first message.
    session_id = memory.create()
    return {"session_id": session_id}


@app.post("/sessions/{session_id}/messages")
def post_message(session_id: str, body: MessageIn):
    # Unknown id: the client did not call POST /sessions, or the id is stale.
    if memory.load(session_id) is None:
        raise HTTPException(
            status_code=404,
            detail="No session with that id. Start again from the home page.",
        )

    # L2: reject an empty or oversized turn before any state is written.
    try:
        cleaned = preprocess(body.text)
    except PreprocessError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    return handle_turn(session_id, cleaned, memory, extractor, tools)
