"""L4, tools and function calling.

The catalogue file data/catalogue.json is the only source of distance,
duration, and rupees. Nothing here asks a language model for a number:
a model is unreliable at arithmetic and has no access to this file, so it
could only guess. Instead the app calls four small tools in a fixed order
and records each call in tool_trace, so the reply can be checked against it.
"""

import json
from pathlib import Path

from src.tools.budget import check_budget
from src.tools.itinerary import build_itinerary
from src.tools.route import lookup_route
from src.tools.stay import count_nights, estimate_stay

# Read from the repository folder, never from a URL. No network call.
CATALOGUE_PATH = Path(__file__).resolve().parents[2] / "data" / "catalogue.json"


def load_catalogue(path=CATALOGUE_PATH):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


class CatalogueTools:
    """Replaces StandInTools. The orchestrator calls run_sequence(slots)."""

    def __init__(self, catalogue=None):
        self.catalogue = catalogue or load_catalogue()

    def run_sequence(self, slots):
        trace = []

        def call(name, arguments, result):
            # Record the call first, then the caller reads the result.
            trace.append({"name": name, "arguments": arguments, "result": result})
            return result

        def stop(error):
            return {"tool_trace": trace, "itinerary": None, "error": error}

        origin, destination = slots["origin"], slots["destination"]

        # 1. Route. not_found or invalid ends the run with no fare.
        route = call("lookup_route", {"origin": origin, "destination": destination},
                     lookup_route(self.catalogue, origin, destination))
        if route["status"] != "ok":
            return stop(route["status"])

        # 2. Stay.
        nights = count_nights(slots["start_date"], slots["end_date"])
        stay = call("estimate_stay", {"destination": destination, "nights": nights},
                    estimate_stay(self.catalogue, destination, nights))
        if stay["status"] != "ok":
            return stop(stay["status"])

        # 3. Budget. Round trip, so transport is twice the one-way fare.
        transport_inr = 2 * route["one_way_inr"]
        budget_args = {"transport_inr": transport_inr, "stay_inr": stay["stay_inr"],
                       "budget_inr": slots["budget_inr"]}
        budget = call("check_budget", budget_args, check_budget(**budget_args))
        if not budget["feasible"]:
            # Over budget: no itinerary. The shell explains the deficit.
            return stop(None)

        # 4. Itinerary, only for a trip that fits. Amounts are copied across.
        plan_args = {
            "origin": origin, "destination": destination,
            "start_date": slots["start_date"], "end_date": slots["end_date"],
            "nights": nights, "mode": route["mode"],
            "transport_inr": transport_inr, "stay_inr": stay["stay_inr"],
            "total_inr": budget["total_inr"],
            "surplus_or_deficit_inr": budget["surplus_or_deficit_inr"],
        }
        itinerary = call("build_itinerary", plan_args, build_itinerary(**plan_args))
        return {"tool_trace": trace, "itinerary": itinerary, "error": None}
