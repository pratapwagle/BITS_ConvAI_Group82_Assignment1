"""Task 2 tests. They call CatalogueTools directly, without the server.

Expected fares are read from data/catalogue.json and put through the rules
from docs/architecture.md section 4. We do not keep a second copy of the
fares here. The checked totals (8600, 6100, 12000) are the numbers the
architecture document promises, so a wrong catalogue edit fails loudly.
"""

import json
from datetime import date
from pathlib import Path

from src.tools import CatalogueTools

CATALOGUE = json.loads(
    (Path(__file__).resolve().parents[1] / "data" / "catalogue.json").read_text("utf-8")
)


def one_way(a, b):
    for row in CATALOGUE["routes"]:
        if set(row["cities"]) == {a, b}:
            return row
    raise AssertionError("no catalogue row for %s and %s" % (a, b))


def expected(origin, destination, start, end, budget):
    """The rules, written once, fed only from the catalogue file."""
    nights = (date.fromisoformat(end) - date.fromisoformat(start)).days
    transport = 2 * one_way(origin, destination)["one_way_inr"]
    stay = nights * CATALOGUE["nightly_standard_inr"][destination]
    total = transport + stay
    return {"nights": nights, "transport_inr": transport, "stay_inr": stay,
            "total_inr": total, "surplus_or_deficit_inr": budget - total}


def run(origin, destination, start, end, budget):
    return CatalogueTools().run_sequence({
        "origin": origin, "destination": destination,
        "start_date": start, "end_date": end, "budget_inr": budget,
    })


def names(result):
    return [call["name"] for call in result["tool_trace"]]


def result_of(result, name):
    for call in result["tool_trace"]:
        if call["name"] == name:
            return call["result"]
    return None


def test_bengaluru_jaipur_two_nights_fits_budget():
    result = run("Bengaluru", "Jaipur", "2026-12-10", "2026-12-12", 20000)
    want = expected("Bengaluru", "Jaipur", "2026-12-10", "2026-12-12", 20000)
    budget = result_of(result, "check_budget")

    assert names(result) == ["lookup_route", "estimate_stay", "check_budget", "build_itinerary"]
    assert result["error"] is None
    assert budget["feasible"] is True
    assert budget["total_inr"] == want["total_inr"] == 8600
    assert budget["surplus_or_deficit_inr"] == want["surplus_or_deficit_inr"] == 11400

    plan = result["itinerary"]
    assert plan["transport_inr"] == want["transport_inr"] == 3600
    assert plan["stay_inr"] == want["stay_inr"] == 5000
    assert plan["total_inr"] == 8600
    assert len(plan["days"]) == 3
    assert "train" in plan["days"][0]
    assert "Bengaluru" in plan["days"][0] and "Jaipur" in plan["days"][0]
    assert plan["days"][0] == "2026-12-10 train from Bengaluru to Jaipur"


def test_bengaluru_jaipur_one_night_has_two_days():
    result = run("Bengaluru", "Jaipur", "2026-12-10", "2026-12-11", 15000)
    want = expected("Bengaluru", "Jaipur", "2026-12-10", "2026-12-11", 15000)
    plan = result["itinerary"]

    assert want["nights"] == 1
    assert plan["stay_inr"] == want["stay_inr"] == 2500
    assert plan["total_inr"] == want["total_inr"] == 6100
    assert len(plan["days"]) == 2


def test_delhi_mumbai_over_budget_builds_nothing():
    result = run("Delhi", "Mumbai", "2026-12-10", "2026-12-11", 3000)
    want = expected("Delhi", "Mumbai", "2026-12-10", "2026-12-11", 3000)
    budget = result_of(result, "check_budget")

    assert budget["transport_inr"] == want["transport_inr"] == 8000
    assert budget["stay_inr"] == want["stay_inr"] == 4000
    assert budget["total_inr"] == want["total_inr"] == 12000
    assert budget["surplus_or_deficit_inr"] == want["surplus_or_deficit_inr"] == -9000
    assert budget["feasible"] is False
    assert "build_itinerary" not in names(result)
    assert result["itinerary"] is None


def test_goa_delhi_is_not_found_and_has_no_fare():
    result = run("Goa", "Delhi", "2026-12-10", "2026-12-12", 20000)

    assert result["error"] == "not_found"
    assert result["itinerary"] is None
    assert names(result) == ["lookup_route"]
    assert result_of(result, "lookup_route") == {"status": "not_found"}
    assert "one_way_inr" not in json.dumps(result["tool_trace"])


def test_route_is_symmetric():
    forward = run("Bengaluru", "Jaipur", "2026-12-10", "2026-12-12", 20000)
    back = run("Jaipur", "Bengaluru", "2026-12-10", "2026-12-12", 20000)

    fare = result_of(forward, "lookup_route")["one_way_inr"]
    assert result_of(back, "lookup_route")["one_way_inr"] == fare
    assert fare == one_way("Jaipur", "Bengaluru")["one_way_inr"]


def test_allowlist_rejects_unknown_city_and_zero_nights():
    unknown = run("Paris", "Jaipur", "2026-12-10", "2026-12-12", 20000)
    assert unknown["error"] == "invalid"
    assert result_of(unknown, "lookup_route") == {"status": "invalid"}
    assert names(unknown) == ["lookup_route"]

    same_day = run("Bengaluru", "Jaipur", "2026-12-10", "2026-12-10", 20000)
    assert same_day["error"] == "invalid"
    assert result_of(same_day, "estimate_stay") == {"status": "invalid"}
    assert "check_budget" not in names(same_day)

