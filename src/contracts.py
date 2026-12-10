"""The names the shell shares with the other three tasks.

- Task 3, src/memory/store.py: memory.create, memory.load, memory.apply_delta, memory.save_turn.
- Task 4, src/extractor.py and src/validate_reply.py: extractor.slot_delta and validate_reply.
- Task 2, src/tools/: tools.run_sequence.

The shell tests use their own fakes and do not open the catalogue or SQLite.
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
    """The task row SqliteMemory stores in SQLite.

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
