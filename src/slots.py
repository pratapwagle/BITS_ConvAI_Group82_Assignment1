"""Slot rules for the trip. Task 3.

SqliteMemory.apply_delta calls merge_slots here. The rules live in Python,
not inside the SQL, so a reader can see in one place what the assistant
will and will not store.
"""

from src.contracts import REQUIRED_SLOTS

BUDGET_MIN = 1000
BUDGET_MAX = 200000

BAD_DATES = "The end date is before the start date. Please give a valid date range."
BAD_BUDGET = "Please give a budget between %s and %s INR, as a whole number of rupees." % (
    BUDGET_MIN,
    BUDGET_MAX,
)


def merge_slots(old_slots, delta):
    """Merge the extractor's delta into the saved slots.

    Returns (new_slots, None) when the update is fine, or (old_slots, error)
    when it must be refused. On a refusal nothing from the delta is kept,
    not even the parts that were fine, so the saved trip never ends up half
    changed.
    """
    slots = dict(old_slots)
    for key in REQUIRED_SLOTS:
        value = (delta or {}).get(key)
        # A None in the delta means "the user did not mention this field",
        # so the value from the earlier turn stays.
        if value is None:
            continue
        slots[key] = value

    # This is why NT-01 does not call a tool: the bad dates are refused here,
    # before the orchestrator asks the tools to run. Dates are YYYY-MM-DD
    # strings, so comparing the strings gives the same order as the calendar.
    start = slots.get("start_date")
    end = slots.get("end_date")
    if start and end and str(end) < str(start):
        return dict(old_slots), BAD_DATES

    if slots.get("budget_inr") is not None:
        budget = whole_rupees(slots["budget_inr"])
        if budget is None or budget < BUDGET_MIN or budget > BUDGET_MAX:
            return dict(old_slots), BAD_BUDGET
        # Always store the budget as an int, even if it came in as "15000".
        slots["budget_inr"] = budget

    return slots, None


def whole_rupees(value):
    """Return value as an int if it is a whole number, otherwise None.

    15000, "15000" and 15000.0 are fine. 15000.5, "15k" and True are not.
    (True is refused on purpose: in Python True == 1, which is not a budget.)
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if value.is_integer() else None
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None
