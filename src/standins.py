"""Temporary stand-ins so Task 1 can run before the other tasks arrive.

Each class says which teammate replaces it. None of these invent a fare.
"""

import re
import uuid

from src.contracts import REQUIRED_SLOTS, empty_state

MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
CITIES = (
    "Bengaluru", "Mumbai", "Delhi", "Jaipur", "Goa", "Chennai",
)


def _city(word):
    for name in CITIES:
        if word.lower() == name.lower():
            return name
    return None


class StandInMemory:
    """In-memory sessions. Task 3 replaces this with SQLite.

    A restart forgets these rows. That is expected until store.py exists.
    """

    def __init__(self):
        self.sessions = {}

    def create(self):
        session_id = uuid.uuid4().hex[:12]
        self.sessions[session_id] = empty_state(session_id)
        return session_id

    def load(self, session_id):
        state = self.sessions.get(session_id)
        if state is None:
            return None
        # Hand back a copy so a failed update cannot leak into the saved row.
        return {
            "session_id": state["session_id"],
            "step": state["step"],
            "slots": dict(state["slots"]),
            "messages": list(state["messages"]),
            "itinerary": state["itinerary"],
            "tool_trace": list(state["tool_trace"]),
        }

    def apply_delta(self, state, delta):
        """Merge the keys the extractor found. Reject a bad date or budget.

        Task 3 owns the lasting rules. This copy is enough for the shell demo.
        On error the previous slots are returned unchanged.
        """
        slots = dict(state["slots"])
        for key in REQUIRED_SLOTS:
            if key not in delta or delta[key] is None:
                continue
            slots[key] = delta[key]

        start = slots.get("start_date")
        end = slots.get("end_date")
        if start and end and str(end) < str(start):
            return state, (
                "The end date is before the start date. "
                "Please give a valid date range."
            )

        if slots.get("budget_inr") is not None:
            try:
                budget = int(slots["budget_inr"])
            except (TypeError, ValueError):
                return state, "Please give the budget as a whole number of rupees."
            if budget < 1000 or budget > 200000:
                return state, "Please give a budget between 1000 and 200000 INR."
            slots["budget_inr"] = budget

        updated = dict(state)
        updated["slots"] = slots
        return updated, None

    def save_turn(self, session_id, state, user_text, reply, tool_trace):
        messages = list(state.get("messages") or [])
        messages.append({"role": "user", "content": user_text})
        messages.append({"role": "assistant", "content": reply})
        # The prompt later keeps only the last six messages. L5 proper is SQLite.
        state = dict(state)
        state["messages"] = messages[-6:]
        state["tool_trace"] = list(tool_trace)
        self.sessions[session_id] = state
        return state


class StandInExtractor:
    """Read a few plain phrases. Task 4 replaces this with the model.

    It returns only slot keys. It never returns a price of its own.
    The phrases match the assignment examples, such as "to Jaipur"
    and "budget is 15000".
    """

    def slot_delta(self, text, state):
        found = {}
        origin = re.search(r"\bfrom\s+([A-Za-z]+)", text, re.I)
        if origin:
            city = _city(origin.group(1))
            if city:
                found["origin"] = city
        destination = re.search(r"\bto\s+([A-Za-z]+)", text, re.I)
        if destination:
            city = _city(destination.group(1))
            if city:
                found["destination"] = city
        budget = re.search(r"\bbudget(?:\s+is)?(?:\s+only)?\s+(\d+)", text, re.I)
        if budget:
            found["budget_inr"] = int(budget.group(1))
        dates = re.search(
            r"(\d{1,2})\s*[-–]\s*(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})",
            text,
        )
        if dates:
            day_a, day_b, month_name, year = dates.groups()
            month = MONTHS.get(month_name[:3].lower())
            if month:
                found["start_date"] = "%04d-%02d-%02d" % (int(year), month, int(day_a))
                found["end_date"] = "%04d-%02d-%02d" % (int(year), month, int(day_b))
        return found


class StandInTools:
    """Task 2 replaces this. It does not invent a fare."""

    def run_sequence(self, slots):
        return {
            "tool_trace": [],
            "itinerary": None,
            "error": "tools_not_connected",
        }
