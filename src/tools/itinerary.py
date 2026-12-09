"""Tool 4: lay out the day plan for a trip that fits the budget."""

from datetime import date, timedelta


# This function copies figures and does not recompute them. Every rupee
# amount comes in from lookup_route, estimate_stay, and check_budget, and goes
# out unchanged. The only arithmetic here is on dates, to name each day.
def build_itinerary(origin, destination, start_date, end_date, nights, mode,
                    transport_inr, stay_inr, total_inr, surplus_or_deficit_inr):
    start = date.fromisoformat(start_date)
    days = ["%s %s from %s to %s" % (start, mode, origin, destination)]
    # One full stay day for every night after the first. For 2 nights that
    # is depart, one stay day, return. For 1 night it is depart, then return.
    for offset in range(1, nights):
        days.append("%s full day in %s" % (start + timedelta(days=offset), destination))
    # The return day is the user's end date, taken as given.
    days.append("%s %s from %s to %s" % (end_date, mode, destination, origin))

    return {
        "id": "v1",
        "origin": origin,
        "destination": destination,
        "start_date": start_date,
        "end_date": end_date,
        "nights": nights,
        "mode": mode,
        "days": days,
        "transport_inr": transport_inr,
        "stay_inr": stay_inr,
        "total_inr": total_inr,
        "surplus_or_deficit_inr": surplus_or_deficit_inr,
    }
