"""Tool 1: find the one-way route between two cities."""


# A missing pair returns not_found and no fare. Goa–Delhi is the required
# example: both cities are real, but there is no row for them, so we say so
# instead of guessing. Routes are symmetric, so Jaipur to Bengaluru uses the
# same row as Bengaluru to Jaipur.
def lookup_route(catalogue, origin, destination):
    # L4 allowlist: the app checks the arguments before it trusts them.
    # Only the six catalogue cities are accepted.
    cities = catalogue["nightly_standard_inr"]
    if origin not in cities or destination not in cities:
        return {"status": "invalid"}

    for row in catalogue["routes"]:
        if set(row["cities"]) == {origin, destination}:
            return {
                "status": "ok",
                "origin": origin,
                "destination": destination,
                "mode": row["mode"],
                "distance_km": row["distance_km"],
                "duration_hours": row["duration_hours"],
                "one_way_inr": row["one_way_inr"],
            }
    return {"status": "not_found"}
