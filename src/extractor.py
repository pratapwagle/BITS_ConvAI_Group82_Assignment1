"""Offline slot extraction for the travel-planning conversation."""

import re
from datetime import date


_CITIES = (
    "Bengaluru",
    "Mumbai",
    "Delhi",
    "Jaipur",
    "Goa",
    "Chennai",
)
_CITY_PATTERN = "|".join(_CITIES)
_MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}


class SlotExtractor:
    """Return only the trip details the user stated in this message."""

    def slot_delta(self, text, state) -> dict:
        found = {}
        message = str(text or "")

        # A city is a slot only when the user gives it after "from" or "to".
        origin = re.search(
            r"\bfrom\s+(" + _CITY_PATTERN + r")\b", message, re.IGNORECASE
        )
        if origin:
            found["origin"] = _canonical_city(origin.group(1))

        destination = re.search(
            r"\bto\s+(" + _CITY_PATTERN + r")\b", message, re.IGNORECASE
        )
        if destination:
            found["destination"] = _canonical_city(destination.group(1))

        # Budget numbers count only when the user labels them as a budget.
        # 20,000 is one amount. A broken group such as 20,00 is not taken,
        # so the cities and dates in the same sentence are still kept.
        budget = re.search(
            r"\bbudget(?:\s+(?:is|of)(?:\s+only)?|\s+only)?"
            r"(?:\s*:\s*|\s+)(\d{1,3}(?:,\d{3})+|\d+)(?![\d,])",
            message,
            re.IGNORECASE,
        )
        if budget:
            found["budget_inr"] = int(budget.group(1).replace(",", ""))

        _extract_dates(message, found)
        return found


def _canonical_city(value):
    for city in _CITIES:
        if value.lower() == city.lower():
            return city
    return None


def _month_number(name):
    return _MONTHS.get(name.lower())


def _format_date(day, month_name, year):
    month = _month_number(month_name)
    if month is None:
        return None
    try:
        return date(int(year), month, int(day)).isoformat()
    except ValueError:
        return None


def _extract_dates(message, found):
    # Full dates joined by "to" keep their written order, even if reversed.
    full_range = re.search(
        r"\b(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})\s+to\s+"
        r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})\b",
        message,
        re.IGNORECASE,
    )
    if full_range:
        day_a, month_a, year_a, day_b, month_b, year_b = full_range.groups()
        start = _format_date(day_a, month_a, year_a)
        end = _format_date(day_b, month_b, year_b)
        if start is not None and end is not None:
            found["start_date"] = start
            found["end_date"] = end
        return

    # In a short range, both days share the month and year that follow.
    short_range = re.search(
        r"\b(\d{1,2})\s*[-–]\s*(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})\b",
        message,
        re.IGNORECASE,
    )
    if short_range:
        day_a, day_b, month_name, year = short_range.groups()
        start = _format_date(day_a, month_name, year)
        end = _format_date(day_b, month_name, year)
        if start is not None and end is not None:
            found["start_date"] = start
            found["end_date"] = end
