"""Tool 2: price the hotel nights at the destination."""

from datetime import date


def count_nights(start_date, end_date):
    """Dates arrive as YYYY-MM-DD strings. A bad string counts as 0 nights,
    which estimate_stay then rejects, so we never price a broken date."""
    try:
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
    except (TypeError, ValueError):
        return 0
    # Nights are the date difference, so 10 Dec to 12 Dec is 2 nights
    # and 10 Dec to 11 Dec is 1 night.
    nights = (end - start).days
    return nights


def estimate_stay(catalogue, destination, nights):
    # L4 allowlist: the app checks the arguments before it trusts them.
    # Unknown city, or fewer than 1 night, gets "invalid" and no fare.
    nightly = catalogue["nightly_standard_inr"]
    if destination not in nightly or nights < 1:
        return {"status": "invalid"}

    return {
        "status": "ok",
        "destination": destination,
        "nights": nights,
        "nightly_inr": nightly[destination],
        "stay_inr": nights * nightly[destination],
    }
