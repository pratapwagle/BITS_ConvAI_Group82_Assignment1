"""The calls that join Task 1 to the other three tasks.

Task 1 (this shell) calls these names. It does not implement the real modules.

- Task 3 provides memory.create, memory.load, memory.apply_delta, memory.save_turn.
- Task 4 provides extractor.slot_delta and validate_reply.
- Task 2 provides tools.run_sequence.

Until those files exist, src/standins.py supplies temporary versions so the
API can start. The shell tests use their own fakes.
"""

# L2: these five fields must be present before any tool is called.
REQUIRED_SLOTS = (
    "origin",
    "destination",
    "start_date",
    "end_date",
    "budget_inr",
)

SLOT_LABELS = {
    "origin": "the city you are travelling from",
    "destination": "the destination",
    "start_date": "the start date",
    "end_date": "the end date",
    "budget_inr": "your budget in INR",
}


def empty_slots():
    """A new session starts with every constraint empty."""
    return {name: None for name in REQUIRED_SLOTS}


def empty_state(session_id):
    """The task row Task 3 will later store in SQLite.

    step stays "collect" until the five slots are filled.
    itinerary stays None until a tool run builds one.
    """
    return {
        "session_id": session_id,
        "step": "collect",
        "slots": empty_slots(),
        "messages": [],
        "itinerary": None,
        "tool_trace": [],
    }
