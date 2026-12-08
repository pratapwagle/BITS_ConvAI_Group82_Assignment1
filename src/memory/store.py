"""SQLite task memory. Task 3. This file is our L5.

The task row outlives the turn. When a request finishes, the slots, the step,
the last tool trace and the itinerary versions stay in a SQLite file. So a
later sentence such as "My budget is 15000" can still use Jaipur, Bengaluru
and 10-12 Dec, even though that sentence does not itself contain a city or
a date. The row also survives an API restart, which StandInMemory did not.

Three tables:
    sessions     one row per chat: step, the five slots, the last tool trace
    messages     the last six user/assistant messages (short-term wording)
    itineraries  v1, v2, v3 ... per session, each "active" or "superseded"

Only the standard-library sqlite3 module is used.
"""

import json
import sqlite3
import uuid
from contextlib import closing
from pathlib import Path

from src.contracts import REQUIRED_SLOTS, empty_state
from src.slots import merge_slots

DEFAULT_DB = Path(__file__).resolve().parents[2] / "data" / "sessions.sqlite"

# Only this many messages are kept per session. See save_turn.
MESSAGE_WINDOW = 6

ITINERARY_FIELDS = ("days", "total_inr", "transport_inr", "stay_inr", "surplus_or_deficit_inr")

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    session_id   TEXT PRIMARY KEY,
    step         TEXT NOT NULL DEFAULT 'collect',
    origin       TEXT,
    destination  TEXT,
    start_date   TEXT,
    end_date     TEXT,
    budget_inr   INTEGER,
    tool_trace   TEXT NOT NULL DEFAULT '[]',
    created_at   TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at   TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  TEXT NOT NULL,
    role        TEXT NOT NULL,
    content     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS itineraries (
    session_id              TEXT NOT NULL,
    id                      TEXT NOT NULL,
    status                  TEXT NOT NULL,
    days                    TEXT NOT NULL DEFAULT '[]',
    total_inr               INTEGER,
    transport_inr           INTEGER,
    stay_inr                INTEGER,
    surplus_or_deficit_inr  INTEGER,
    tool_trace              TEXT NOT NULL DEFAULT '[]',
    created_at              TEXT DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (session_id, id)
);
"""


class SqliteMemory:
    """Same four methods as StandInMemory, so handle_turn does not change."""

    def __init__(self, path=None):
        # Tests pass their own temporary file so they never share a database.
        self.path = Path(path) if path else DEFAULT_DB
        self._ready = False

    def _connect(self):
        # A fresh connection per call. FastAPI runs requests on worker threads,
        # and one sqlite3 connection should not be shared between threads.
        # The tables are created on first use, so just importing src.api
        # (as the shell tests do) does not create data/sessions.sqlite.
        if not self._ready:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path)) as conn:
                conn.executescript(SCHEMA)
            self._ready = True
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    # POST /sessions needs an empty task row before the first message,
    # otherwise the message route would answer 404 for a brand-new chat.
    def create(self):
        session_id = uuid.uuid4().hex[:12]
        with closing(self._connect()) as conn, conn:
            conn.execute("INSERT INTO sessions (session_id) VALUES (?)", (session_id,))
        return session_id

    def load(self, session_id):
        """Rebuild the state dict from the tables, or None for an unknown id.

        Everything is read fresh from SQLite, so the caller always gets a new
        copy. A later failed update cannot change the saved row by accident.
        """
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE session_id = ?", (session_id,)
            ).fetchone()
            if row is None:
                return None
            messages = conn.execute(
                "SELECT role, content FROM messages WHERE session_id = ? ORDER BY id",
                (session_id,),
            ).fetchall()
            active = conn.execute(
                "SELECT * FROM itineraries WHERE session_id = ? AND status = 'active'",
                (session_id,),
            ).fetchone()

        state = empty_state(session_id)
        state["step"] = row["step"]
        state["slots"] = {name: row[name] for name in REQUIRED_SLOTS}
        state["messages"] = [{"role": m["role"], "content": m["content"]} for m in messages]
        state["tool_trace"] = json.loads(row["tool_trace"])
        # Only the active plan is handed back. Superseded rows stay in the
        # table as history, but the conversation never answers from them.
        state["itinerary"] = _itinerary_dict(active) if active else None
        return state

    def apply_delta(self, state, delta):
        """Check and merge the new slot values. The rules are in src/slots.py.

        Nothing is written to the database here. handle_turn always calls
        save_turn afterwards, and that is the single place that writes.
        On error the old state comes back unchanged with a short message.
        """
        slots, error = merge_slots(state["slots"], delta)
        if error:
            return state, error
        updated = dict(state)
        updated["slots"] = slots
        return updated, None

    def save_turn(self, session_id, state, user_text, reply, tool_trace):
        state = dict(state)
        state["tool_trace"] = list(tool_trace or [])
        slots = state["slots"]

        with closing(self._connect()) as conn, conn:
            # The five slot columns are the L5 memory of the trip.
            conn.execute(
                "UPDATE sessions SET step = ?, origin = ?, destination = ?, "
                "start_date = ?, end_date = ?, budget_inr = ?, tool_trace = ?, "
                "updated_at = CURRENT_TIMESTAMP WHERE session_id = ?",
                (
                    state["step"],
                    slots.get("origin"),
                    slots.get("destination"),
                    slots.get("start_date"),
                    slots.get("end_date"),
                    slots.get("budget_inr"),
                    json.dumps(state["tool_trace"]),
                    session_id,
                ),
            )

            # These six messages are short-term wording only, the recent lines
            # a model prompt can quote back. Six messages are the short prompt
            # window, not the memory of the trip. The trip itself is in the
            # slot columns above, so dropping old messages loses nothing.
            conn.executemany(
                "INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)",
                [(session_id, "user", user_text), (session_id, "assistant", reply)],
            )
            conn.execute(
                "DELETE FROM messages WHERE session_id = ? AND id NOT IN ("
                "SELECT id FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT ?)",
                (session_id, session_id, MESSAGE_WINDOW),
            )

            # The latest user sentence often names only the field that changed.
            # The cities and dates for the next tool call come from these saved
            # columns. That is L5. Repeating the latest message is not enough.
            # Each tool run that builds a plan becomes a new itinerary version,
            # so a budget or date change leaves v1 -> v2 -> v3 in this table.
            state["itinerary"] = self._save_itinerary(conn, session_id, state)

            rows = conn.execute(
                "SELECT role, content FROM messages WHERE session_id = ? ORDER BY id",
                (session_id,),
            ).fetchall()
        state["messages"] = [{"role": r["role"], "content": r["content"]} for r in rows]
        return state

    def _save_itinerary(self, conn, session_id, state):
        """Store a new version when this turn's tool run produced a plan.

        Returns the itinerary that should be on the state after this turn.
        """
        itinerary = state.get("itinerary")
        trace = state["tool_trace"]

        # No tool ran this turn (a question like "what is my budget", a
        # missing slot, a refused value). The plan must not change.
        if not trace:
            return itinerary

        active = conn.execute(
            "SELECT id FROM itineraries WHERE session_id = ? AND status = 'active'",
            (session_id,),
        ).fetchone()

        # Fix agreed for the over-budget case (not in the original Task 3
        # prompt): the tools ran but returned no plan, for example NT-03 style
        # "over budget" or a not_found route. handle_turn then still holds the
        # old plan it got from load(), which we marked status "active". Saving
        # that again would invent a fake new version with the old totals.
        # Instead the old plan no longer fits the new constraints (FR5), so we
        # supersede it and leave the session with no active plan.
        if itinerary is None or _is_carried_over(itinerary, active):
            if active:
                conn.execute(
                    "UPDATE itineraries SET status = 'superseded' WHERE session_id = ? AND id = ?",
                    (session_id, active["id"]),
                )
            return None

        count = conn.execute(
            "SELECT COUNT(*) FROM itineraries WHERE session_id = ?", (session_id,)
        ).fetchone()[0]
        new_id = "v%d" % (count + 1)

        if active:
            conn.execute(
                "UPDATE itineraries SET status = 'superseded' WHERE session_id = ? AND id = ?",
                (session_id, active["id"]),
            )
        # Copy the figures the shell passed in. We never recompute a fare here.
        conn.execute(
            "INSERT INTO itineraries (session_id, id, status, days, total_inr, "
            "transport_inr, stay_inr, surplus_or_deficit_inr, tool_trace) "
            "VALUES (?, ?, 'active', ?, ?, ?, ?, ?, ?)",
            (
                session_id,
                new_id,
                json.dumps(itinerary.get("days") or []),
                itinerary.get("total_inr"),
                itinerary.get("transport_inr"),
                itinerary.get("stay_inr"),
                itinerary.get("surplus_or_deficit_inr"),
                json.dumps(trace),
            ),
        )
        saved = dict(itinerary)
        saved["id"] = new_id
        saved["status"] = "active"
        return saved

    def itinerary_rows(self, session_id):
        """Every version for a session, oldest first. Used by the tests and
        handy for the demo, to show v1 superseded and v2 active."""
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT * FROM itineraries WHERE session_id = ? ORDER BY rowid",
                (session_id,),
            ).fetchall()
        return [_itinerary_dict(r) for r in rows]


def _itinerary_dict(row):
    plan = {
        "id": row["id"],
        "status": row["status"],
        "days": json.loads(row["days"]),
        "total_inr": row["total_inr"],
        "transport_inr": row["transport_inr"],
        "stay_inr": row["stay_inr"],
        "surplus_or_deficit_inr": row["surplus_or_deficit_inr"],
    }
    return plan


def _is_carried_over(itinerary, active):
    """True when this itinerary is the stored plan coming back unchanged.

    A plan read by load() carries status "active" and the active row's id.
    A fresh plan from the tools has no status, even if the tool happens to
    put its own "id" on it, so it is never mistaken for the old one.
    """
    return (
        active is not None
        and itinerary.get("status") == "active"
        and itinerary.get("id") == active["id"]
    )
