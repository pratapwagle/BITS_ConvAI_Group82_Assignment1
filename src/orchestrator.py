"""Decide what one turn should do.

Task 1 owns this file. Streamlit never calls it. FastAPI does.

The database and the fare tools are the objects passed in.
"""

import re

from src.contracts import REQUIRED_SLOTS, SLOT_LABELS

# Whole words only. "pay attention" is not a payment, and "book" inside
# another word is not a booking request. L2 fallback.
_OUT_OF_SCOPE = re.compile(
    r"\b(?:book|booking|payment|pay|visa|weather)\b",
    re.IGNORECASE,
)
# A follow-up that should read the stored plan instead of calling tools. L5.
RECALL_WORDS = ("what happens", "day 1", "what is my budget", "itinerary")


def _is_out_of_scope(text):
    """True when the user is asking to book, pay, or check a visa or the weather."""
    lowered = text.lower().replace("pay attention", " ")
    return _OUT_OF_SCOPE.search(lowered) is not None


def handle_turn(session_id, text, memory, extractor, tools):
    """Run one user message and return the API payload.

    text is already preprocessed. The caller has checked that the session exists.
    """
    state = memory.load(session_id)
    lowered = text.lower()

    # L2: booking, payment, visa, and weather are out of scope.
    # We do not store a new trip and we do not call a tool.
    if _is_out_of_scope(text):
        reply = (
            "I can help you draft a trip from a destination, dates, and a budget. "
            "I cannot book, take payment, or check a visa or the weather."
        )
        state["step"] = "collect" if _missing(state["slots"]) else state["step"]
        state = memory.save_turn(session_id, state, text, reply, [])
        return _payload(reply, state["step"], state, [])

    # The extractor only fills slots. It is not allowed to write the fare. L4.
    delta = extractor.slot_delta(text, state) or {}
    state, error = memory.apply_delta(state, delta)
    if error:
        # The bad value was refused, so the saved slots stay as they were.
        state = memory.save_turn(session_id, state, text, error, [])
        return _payload(error, "collect", state, [])

    missing = _missing(state["slots"])
    slot_changed = bool(delta)
    asking_about_plan = any(phrase in lowered for phrase in RECALL_WORDS)

    # L5: the user is asking about the plan already stored, and this message
    # did not change a constraint. Read memory. Do not call a tool.
    if asking_about_plan and not slot_changed:
        reply = _recall_reply(state)
        state["step"] = "answer"
        state = memory.save_turn(session_id, state, text, reply, [])
        return _payload(reply, "answer", state, [])

    # L2: keep asking until origin, destination, dates, and budget are all set.
    if missing:
        reply = _collect_reply(state["slots"], missing)
        state["step"] = "collect"
        state = memory.save_turn(session_id, state, text, reply, [])
        return _payload(reply, "collect", state, [])

    # All five slots are present. Call the tools only when this turn filled
    # or changed one of them. The arguments are the saved slots, which may
    # include a city that is not in the current sentence. That is the L5 check.
    if slot_changed:
        step = "revise" if state.get("itinerary") else "quote"
        result = tools.run_sequence(dict(state["slots"]))
        trace = result.get("tool_trace") or []
        reply = _reply_from_tools(state["slots"], result)
        reply = _validate(reply, trace, result.get("itinerary"), state["slots"])
        if result.get("itinerary"):
            # Task 3 marks the previous itinerary superseded when it saves.
            state["itinerary"] = result["itinerary"]
        state["step"] = step
        state = memory.save_turn(session_id, state, text, reply, trace)
        return _payload(reply, step, state, trace)

    reply = "I still have the same trip details. Tell me what you want to change."
    state = memory.save_turn(session_id, state, text, reply, [])
    return _payload(reply, state["step"], state, [])


def _missing(slots):
    return [name for name in REQUIRED_SLOTS if not slots.get(name)]


def _collect_reply(slots, missing):
    known = []
    for name in REQUIRED_SLOTS:
        if slots.get(name):
            known.append("%s (%s)" % (SLOT_LABELS[name], slots[name]))
    need = [SLOT_LABELS[name] for name in missing]
    if known:
        return "I have %s. Please tell me %s." % (
            ", ".join(known),
            " and ".join(need),
        )
    return "Please tell me %s." % ", ".join(need)


def _recall_reply(state):
    budget = state["slots"].get("budget_inr")
    itinerary = state.get("itinerary") or {}
    days = itinerary.get("days") or []
    if days:
        day_one = days[0]
    else:
        day_one = "no day plan is stored yet"
    return "Day 1: %s. Your budget is %s INR." % (day_one, budget)


def _reply_from_tools(slots, result):
    """Build the sentence from the tool payload. Do not add the rupees here."""
    error = result.get("error")
    if error == "tools_not_connected":
        return (
            "I have saved the trip details. The route and cost tools are not "
            "connected yet, so I cannot give a fare."
        )
    if error == "not_found":
        return (
            "There is no route in the catalogue for those cities. "
            "I will not guess a fare."
        )

    itinerary = result.get("itinerary")
    if not itinerary:
        budget_row = _call_result(result.get("tool_trace") or [], "check_budget") or {}
        total = budget_row.get("total_inr")
        gap = budget_row.get("surplus_or_deficit_inr")
        if total is not None:
            return (
                "This trip costs %s INR, which is %s INR over the budget of %s INR. "
                "I will not invent a cheaper fare."
                % (total, abs(int(gap or 0)), slots.get("budget_inr"))
            )
        return "I could not build an itinerary from the tool results."

    return (
        "Draft plan from %s to %s, %s to %s. "
        "Transport %s INR, stay %s INR, total %s INR. "
        "Against your budget of %s INR, the difference is %s INR. "
        "This is a draft and not a booking."
        % (
            slots.get("origin"),
            slots.get("destination"),
            slots.get("start_date"),
            slots.get("end_date"),
            itinerary.get("transport_inr"),
            itinerary.get("stay_inr"),
            itinerary.get("total_inr"),
            slots.get("budget_inr"),
            itinerary.get("surplus_or_deficit_inr"),
        )
    )


def _call_result(trace, name):
    for call in trace:
        if call.get("name") == name:
            return call.get("result") or {}
    return None


def _validate(reply, tool_trace, itinerary, slots):
    """Use Task 4's checker when that file exists. Otherwise do a small check.

    Only amounts written as "<number> INR" are checked. Dates in the sentence
    are not fares. Each such amount must already be in the tool trace, the
    itinerary, or the saved slots. This function does not invent a new fare.
    """
    try:
        from src.validate_reply import validate_reply
    except ImportError:
        validate_reply = None
    if validate_reply is not None:
        return validate_reply(reply, tool_trace)

    if not tool_trace:
        return reply
    import re
    blob = "%s %s %s" % (tool_trace, itinerary, slots)
    for number in re.findall(r"(\d+)\s+INR", reply):
        if number not in blob:
            return (
                "The reply did not match the tool trace, so I am not showing a fare. "
                "Please try the request again."
            )
    return reply


def _payload(reply, step, state, tool_trace):
    itinerary = state.get("itinerary") or {}
    return {
        "reply": reply,
        "step": step,
        "slots": state["slots"],
        "tool_trace": tool_trace,
        "itinerary_id": itinerary.get("id"),
    }
