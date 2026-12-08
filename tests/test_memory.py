"""Tests for Task 3: SQLite memory and slot rules.

Every test opens its own temporary SQLite file (pytest's tmp_path), so the
tests never touch data/sessions.sqlite and never share a database.
"""

from fastapi.testclient import TestClient

from src import api
from src.memory.store import SqliteMemory


def fake_trace(name="lookup_route"):
    # One pretend tool call. Its content does not matter to memory.
    return [{"name": name, "arguments": {}, "result": {}}]


def plan(total, transport, stay, surplus, days):
    # Shaped like the itinerary dict the shell passes in from the tools.
    return {
        "days": days,
        "total_inr": total,
        "transport_inr": transport,
        "stay_inr": stay,
        "surplus_or_deficit_inr": surplus,
    }


def new_session(tmp_path):
    memory = SqliteMemory(tmp_path / "test.sqlite")
    return memory, memory.create()


def save_plan(memory, session_id, itinerary, trace=None, text="turn"):
    state = memory.load(session_id)
    state["itinerary"] = itinerary
    return memory.save_turn(session_id, state, text, "reply", fake_trace() if trace is None else trace)


# ---------------------------------------------------------------- required by the Task 3 prompt

def test_restart_keeps_the_saved_destination(tmp_path):
    db = tmp_path / "restart.sqlite"
    memory = SqliteMemory(db)
    session_id = memory.create()
    state, error = memory.apply_delta(memory.load(session_id), {"destination": "Jaipur"})
    assert error is None
    memory.save_turn(session_id, state, "Plan a trip to Jaipur.", "reply", [])

    # A new object on the same file is what happens after the API restarts.
    after_restart = SqliteMemory(db)
    assert after_restart.load(session_id)["slots"]["destination"] == "Jaipur"


def test_end_date_before_start_date_is_refused(tmp_path):
    memory, session_id = new_session(tmp_path)
    before = memory.load(session_id)
    state, error = memory.apply_delta(before, {"start_date": "2026-12-12", "end_date": "2026-12-10"})
    assert error is not None and "end date is before the start date" in error
    assert state["slots"]["start_date"] is None and state["slots"]["end_date"] is None

    # The orchestrator still saves the turn (with the error as the reply).
    memory.save_turn(session_id, state, "12 Dec to 10 Dec", error, [])
    saved = memory.load(session_id)["slots"]
    assert saved["start_date"] is None and saved["end_date"] is None


def test_budget_out_of_range_is_refused_and_old_budget_stays(tmp_path):
    memory, session_id = new_session(tmp_path)
    state, _ = memory.apply_delta(memory.load(session_id), {"budget_inr": 20000})
    memory.save_turn(session_id, state, "budget 20000", "ok", [])

    state, error = memory.apply_delta(memory.load(session_id), {"budget_inr": 500})
    assert error is not None and "1000" in error and "200000" in error
    memory.save_turn(session_id, state, "budget 500", error, [])
    assert memory.load(session_id)["slots"]["budget_inr"] == 20000


def test_first_plan_is_v1_and_active(tmp_path):
    memory, session_id = new_session(tmp_path)
    state = save_plan(memory, session_id, plan(8600, 3600, 5000, 11400, ["depart", "stay", "return"]))
    assert state["itinerary"]["id"] == "v1"
    assert memory.load(session_id)["itinerary"]["id"] == "v1"
    assert [(r["id"], r["status"]) for r in memory.itinerary_rows(session_id)] == [("v1", "active")]


def test_second_plan_supersedes_v1(tmp_path):
    memory, session_id = new_session(tmp_path)
    save_plan(memory, session_id, plan(8600, 3600, 5000, 11400, ["depart", "stay", "return"]))
    save_plan(memory, session_id, plan(6100, 3600, 2500, 8900, ["depart", "return"]))

    assert [(r["id"], r["status"]) for r in memory.itinerary_rows(session_id)] == [
        ("v1", "superseded"),
        ("v2", "active"),
    ]
    active = memory.load(session_id)["itinerary"]
    assert active["id"] == "v2" and active["total_inr"] == 6100


def test_turn_without_tool_trace_does_not_create_v3(tmp_path):
    memory, session_id = new_session(tmp_path)
    save_plan(memory, session_id, plan(8600, 3600, 5000, 11400, ["a", "b", "c"]))
    save_plan(memory, session_id, plan(6100, 3600, 2500, 8900, ["a", "b"]))

    # "What is my budget?" - the orchestrator passes the loaded plan and an empty trace.
    state = memory.load(session_id)
    memory.save_turn(session_id, state, "what is my budget", "Your budget is ...", [])

    ids = [r["id"] for r in memory.itinerary_rows(session_id)]
    assert ids == ["v1", "v2"]
    assert memory.load(session_id)["itinerary"]["id"] == "v2"


def test_only_last_six_messages_are_kept(tmp_path):
    memory, session_id = new_session(tmp_path)
    for i in range(5):  # 5 turns = 10 messages
        memory.save_turn(session_id, memory.load(session_id), "user %d" % i, "bot %d" % i, [])
    messages = memory.load(session_id)["messages"]
    assert len(messages) == 6
    assert messages[0]["content"] == "user 2" and messages[-1]["content"] == "bot 4"


def test_unknown_session_loads_none(tmp_path):
    memory, _ = new_session(tmp_path)
    assert memory.load("missing") is None


# ---------------------------------------------------------------- extra checks for our own fix and the contract

def test_over_budget_revision_does_not_invent_a_version(tmp_path):
    """The fix: tools ran but gave no plan (over budget). The old plan that
    handle_turn still holds must not be saved again as a fake v2."""
    memory, session_id = new_session(tmp_path)
    save_plan(memory, session_id, plan(8600, 3600, 5000, 11400, ["a", "b", "c"]))

    # handle_turn leaves state["itinerary"] as the loaded v1 when tools return none.
    state = memory.load(session_id)
    state = memory.save_turn(session_id, state, "budget 3000", "over budget", fake_trace("check_budget"))

    assert [(r["id"], r["status"]) for r in memory.itinerary_rows(session_id)] == [("v1", "superseded")]
    assert state["itinerary"] is None
    assert memory.load(session_id)["itinerary"] is None


def test_tool_plan_that_brings_its_own_id_still_gets_a_new_version(tmp_path):
    # If Task 2 happens to put "id" on its itinerary, memory still numbers it.
    memory, session_id = new_session(tmp_path)
    save_plan(memory, session_id, dict(plan(8600, 3600, 5000, 11400, ["a"]), id="v1"))
    state = save_plan(memory, session_id, dict(plan(8600, 3600, 5000, 6400, ["a"]), id="v1"))
    assert state["itinerary"]["id"] == "v2"


def test_load_returns_a_copy(tmp_path):
    memory, session_id = new_session(tmp_path)
    state = memory.load(session_id)
    state["slots"]["destination"] = "Goa"  # changed in Python only, never saved
    assert memory.load(session_id)["slots"]["destination"] is None


def test_budget_is_stored_as_int(tmp_path):
    memory, session_id = new_session(tmp_path)
    state, error = memory.apply_delta(memory.load(session_id), {"budget_inr": "15000"})
    assert error is None
    memory.save_turn(session_id, state, "budget 15000", "ok", [])
    assert memory.load(session_id)["slots"]["budget_inr"] == 15000
    _, error = memory.apply_delta(memory.load(session_id), {"budget_inr": 15000.5})
    assert error is not None


# ---------------------------------------------------------------- end to end through the real API (UC-01 -> UC-03)

class _Extractor:
    def __init__(self, deltas):
        self.deltas = list(deltas)

    def slot_delta(self, text, state):
        return self.deltas.pop(0) if self.deltas else {}


class _Tools:
    """Pretend Task 2 tools with the pinned totals from architecture.md."""

    def __init__(self):
        self.calls = []

    def run_sequence(self, slots):
        self.calls.append(dict(slots))
        surplus = slots["budget_inr"] - 8600
        return {
            "tool_trace": [{"name": "check_budget", "arguments": dict(slots),
                            "result": {"total_inr": 8600, "surplus_or_deficit_inr": surplus}}],
            "itinerary": {"days": ["10 Dec train", "11 Dec Jaipur", "12 Dec return"], "total_inr": 8600,
                          "transport_inr": 3600, "stay_inr": 5000, "surplus_or_deficit_inr": surplus},
            "error": None,
        }


def test_budget_change_after_restart_uses_saved_cities(tmp_path, monkeypatch):
    db = tmp_path / "api.sqlite"
    tools = _Tools()
    extractor = _Extractor([
        {"destination": "Jaipur"},
        {"origin": "Bengaluru", "start_date": "2026-12-10", "end_date": "2026-12-12", "budget_inr": 20000},
        {"budget_inr": 15000},
    ])
    monkeypatch.setattr(api, "memory", SqliteMemory(db))
    monkeypatch.setattr(api, "extractor", extractor)
    monkeypatch.setattr(api, "tools", tools)
    client = TestClient(api.app)

    session_id = client.post("/sessions").json()["session_id"]
    client.post("/sessions/%s/messages" % session_id, json={"text": "Plan a trip to Jaipur."})
    quote = client.post("/sessions/%s/messages" % session_id,
                        json={"text": "From Bengaluru, 10-12 Dec 2026, budget 20000."}).json()
    assert quote["itinerary_id"] == "v1"

    # Restart: a brand-new memory object on the same file.
    monkeypatch.setattr(api, "memory", SqliteMemory(db))
    revise = client.post("/sessions/%s/messages" % session_id, json={"text": "My budget is 15000."}).json()

    # UC-03: this sentence has no city and no date, yet the tools got them from SQLite.
    assert tools.calls[-1]["destination"] == "Jaipur"
    assert tools.calls[-1]["origin"] == "Bengaluru"
    assert tools.calls[-1]["start_date"] == "2026-12-10"
    assert revise["step"] == "revise" and revise["itinerary_id"] == "v2"
    assert [(r["id"], r["status"]) for r in api.memory.itinerary_rows(session_id)] == [
        ("v1", "superseded"),
        ("v2", "active"),
    ]
