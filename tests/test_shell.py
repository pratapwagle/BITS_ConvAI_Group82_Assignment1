"""Tests for the conversation shell only.

The memory, the extractor, and the tools here are fakes, so these tests
do not check catalogue fares. tests/test_dialogues.py does that.
"""

from pathlib import Path

from fastapi.testclient import TestClient

from src import api
from src.contracts import empty_state

ROOT = Path(__file__).resolve().parents[1]


class FakeMemory:
    """Remembers sessions in a dict. Records how many turns were saved."""

    def __init__(self):
        self.sessions = {}
        self.saves = 0

    def create(self):
        session_id = "s%s" % (len(self.sessions) + 1)
        self.sessions[session_id] = empty_state(session_id)
        return session_id

    def load(self, session_id):
        state = self.sessions.get(session_id)
        if state is None:
            return None
        return {
            "session_id": state["session_id"],
            "step": state["step"],
            "slots": dict(state["slots"]),
            "messages": list(state["messages"]),
            "itinerary": state["itinerary"],
            "tool_trace": list(state["tool_trace"]),
        }

    def apply_delta(self, state, delta):
        slots = dict(state["slots"])
        for key, value in (delta or {}).items():
            if key in slots and value is not None:
                slots[key] = value
        updated = dict(state)
        updated["slots"] = slots
        return updated, None

    def save_turn(self, session_id, state, user_text, reply, tool_trace):
        self.saves += 1
        stored = dict(state)
        stored["tool_trace"] = list(tool_trace)
        messages = list(stored.get("messages") or [])
        messages.append({"role": "user", "content": user_text})
        messages.append({"role": "assistant", "content": reply})
        stored["messages"] = messages
        self.sessions[session_id] = stored
        return stored


class ScriptedExtractor:
    """Returns the slot deltas the test queued, one per turn."""

    def __init__(self, deltas):
        self._deltas = list(deltas)

    def slot_delta(self, text, state):
        if not self._deltas:
            return {}
        return self._deltas.pop(0)


class RecordingTools:
    """Records the slots it was called with. Does not compute a fare."""

    def __init__(self):
        self.calls = []

    def run_sequence(self, slots):
        self.calls.append(dict(slots))
        return {
            "tool_trace": [
                {
                    "name": "lookup_route",
                    "arguments": {
                        "origin": slots.get("origin"),
                        "destination": slots.get("destination"),
                    },
                    "result": {"one_way_inr": 1},
                }
            ],
            "itinerary": {
                "id": "v1",
                "transport_inr": 1,
                "stay_inr": 1,
                "total_inr": 1,
                "surplus_or_deficit_inr": 1,
                "days": ["train"],
            },
            "error": None,
        }


def _use(memory, extractor, tools):
    api.memory = memory
    api.extractor = extractor
    api.tools = tools
    return TestClient(api.app)


def test_partial_request_saves_destination_and_skips_tools():
    # UC-01 shape: one city is not enough for a tool call.
    memory = FakeMemory()
    tools = RecordingTools()
    client = _use(memory, ScriptedExtractor([{"destination": "Jaipur"}]), tools)

    created = client.post("/sessions")
    assert created.status_code == 200
    session_id = created.json()["session_id"]

    response = client.post(
        "/sessions/%s/messages" % session_id,
        json={"text": "Plan a trip to Jaipur."},
    )
    body = response.json()
    assert response.status_code == 200
    assert body["step"] == "collect"
    assert body["slots"]["destination"] == "Jaipur"
    assert body["tool_trace"] == []
    assert tools.calls == []
    assert "Jaipur" in body["reply"]
    assert memory.saves == 1


def test_second_turn_calls_tools_with_the_saved_city():
    # The second sentence does not say Jaipur. The saved slot must still be used.
    memory = FakeMemory()
    tools = RecordingTools()
    extractor = ScriptedExtractor([
        {"destination": "Jaipur"},
        {
            "origin": "Bengaluru",
            "start_date": "2026-12-10",
            "end_date": "2026-12-12",
            "budget_inr": 20000,
        },
    ])
    client = _use(memory, extractor, tools)
    session_id = client.post("/sessions").json()["session_id"]
    client.post(
        "/sessions/%s/messages" % session_id,
        json={"text": "Plan a trip to Jaipur."},
    )
    response = client.post(
        "/sessions/%s/messages" % session_id,
        json={"text": "From Bengaluru, 10-12 Dec 2026, budget 20000."},
    )
    assert response.status_code == 200
    assert response.json()["step"] == "quote"
    assert tools.calls[-1]["destination"] == "Jaipur"
    assert tools.calls[-1]["origin"] == "Bengaluru"
    assert "Jaipur" not in "From Bengaluru, 10-12 Dec 2026, budget 20000."


def test_booking_request_does_not_call_tools():
    memory = FakeMemory()
    tools = RecordingTools()
    client = _use(memory, ScriptedExtractor([{"destination": "Jaipur"}]), tools)
    session_id = client.post("/sessions").json()["session_id"]
    response = client.post(
        "/sessions/%s/messages" % session_id,
        json={"text": "Book the flight"},
    )
    assert response.status_code == 200
    assert tools.calls == []
    assert "cannot book" in response.json()["reply"]


def test_pay_attention_does_not_block_a_trip_sentence():
    memory = FakeMemory()
    tools = RecordingTools()
    slots = {
        "origin": "Delhi",
        "destination": "Mumbai",
        "start_date": "2026-12-10",
        "end_date": "2026-12-11",
        "budget_inr": 20000,
    }
    client = _use(memory, ScriptedExtractor([slots]), tools)
    session_id = client.post("/sessions").json()["session_id"]
    response = client.post(
        "/sessions/%s/messages" % session_id,
        json={
            "text": (
                "I need to pay attention: from Delhi to Mumbai, "
                "10-11 Dec 2026, budget 20000."
            )
        },
    )
    assert response.status_code == 200
    assert "cannot book" not in response.json()["reply"]
    assert tools.calls == [slots]


def test_long_message_is_rejected_and_not_saved():
    memory = FakeMemory()
    client = _use(memory, ScriptedExtractor([{}]), RecordingTools())
    session_id = client.post("/sessions").json()["session_id"]
    response = client.post(
        "/sessions/%s/messages" % session_id,
        json={"text": "a" * 1001},
    )
    assert response.status_code == 422
    assert memory.saves == 0


def test_unknown_session_is_404():
    client = _use(FakeMemory(), ScriptedExtractor([{}]), RecordingTools())
    response = client.post("/sessions/missing/messages", json={"text": "Hello"})
    assert response.status_code == 404


def test_streamlit_file_does_not_import_the_engine():
    # The page is a client. It must not pull in the orchestrator, tools, or SQLite.
    source = (ROOT / "src" / "app.py").read_text(encoding="utf-8")
    import_lines = [
        line.strip()
        for line in source.splitlines()
        if line.strip().startswith("import ") or line.strip().startswith("from ")
    ]
    joined = "\n".join(import_lines)
    assert "orchestrator" not in joined
    assert "sqlite" not in joined
    assert "src.tools" not in joined
    assert "standins" not in joined
