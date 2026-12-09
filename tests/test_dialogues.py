import re

import pytest

try:
    from src.tools.catalogue import CatalogueTools
    from src.memory.store import SqliteMemory
except ImportError:
    pytest.skip(
        "Task 2 or Task 3 is not merged yet",
        allow_module_level=True,
    )

from fastapi.testclient import TestClient

from src import api
from src.extractor import SlotExtractor


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("OFFLINE_LLM", "1")
    monkeypatch.setattr(api, "tools", CatalogueTools())
    monkeypatch.setattr(api, "memory", SqliteMemory(tmp_path / "sessions.sqlite"))
    monkeypatch.setattr(api, "extractor", SlotExtractor())
    return TestClient(api.app)


def _new_session(client):
    response = client.post("/sessions")
    assert response.status_code == 200
    return response.json()["session_id"]


def _send(client, session_id, text):
    response = client.post(
        "/sessions/%s/messages" % session_id,
        json={"text": text},
    )
    assert response.status_code == 200
    return response.json()


def _call(tool_trace, name):
    return next(call for call in tool_trace if call["name"] == name)


def test_uc01_through_uc05_share_one_ordered_session(client):
    session_id = _new_session(client)

    uc01 = _send(client, session_id, "Plan a trip to Jaipur.")
    assert uc01["step"] == "collect"
    assert uc01["slots"]["destination"] == "Jaipur"
    assert uc01["tool_trace"] == []
    assert "Jaipur" in uc01["reply"]

    uc02 = _send(
        client,
        session_id,
        "From Bengaluru, 10-12 Dec 2026, budget 20000.",
    )
    assert uc02["step"] == "quote"
    assert uc02["itinerary_id"] == "v1"
    assert [call["name"] for call in uc02["tool_trace"]] == [
        "lookup_route",
        "estimate_stay",
        "check_budget",
        "build_itinerary",
    ]
    route_args = _call(uc02["tool_trace"], "lookup_route")["arguments"]
    assert route_args["origin"] == "Bengaluru"
    assert route_args["destination"] == "Jaipur"
    uc02_budget = _call(uc02["tool_trace"], "check_budget")["result"]
    assert uc02_budget["total_inr"] == 8600
    assert uc02_budget["surplus_or_deficit_inr"] == 11400
    uc02_plan = api.memory.load(session_id)["itinerary"]
    assert uc02_plan["transport_inr"] == 3600
    assert uc02_plan["stay_inr"] == 5000
    assert uc02_plan["total_inr"] == 8600
    assert uc02_plan["surplus_or_deficit_inr"] == 11400
    assert "not a booking" in uc02["reply"].lower()

    uc03 = _send(client, session_id, "My budget is 15000.")
    assert uc03["step"] == "revise"
    assert uc03["slots"]["origin"] == "Bengaluru"
    assert uc03["slots"]["destination"] == "Jaipur"
    assert uc03["slots"]["start_date"] == "2026-12-10"
    assert uc03["slots"]["end_date"] == "2026-12-12"
    route_args = _call(uc03["tool_trace"], "lookup_route")["arguments"]
    assert route_args["origin"] == "Bengaluru"
    assert route_args["destination"] == "Jaipur"
    build_args = _call(uc03["tool_trace"], "build_itinerary")["arguments"]
    assert build_args["start_date"] == "2026-12-10"
    assert build_args["end_date"] == "2026-12-12"
    budget_result = _call(uc03["tool_trace"], "check_budget")["result"]
    assert budget_result["total_inr"] == 8600
    assert budget_result["surplus_or_deficit_inr"] == 6400
    assert "15000 INR" in uc03["reply"]
    assert "6400 INR" in uc03["reply"]
    rows = api.memory.itinerary_rows(session_id)
    assert [(row["id"], row["status"]) for row in rows] == [
        ("v1", "superseded"),
        ("v2", "active"),
    ]

    uc04 = _send(client, session_id, "Make it only 10-11 Dec 2026.")
    assert uc04["step"] == "revise"
    assert uc04["slots"]["origin"] == "Bengaluru"
    assert uc04["slots"]["destination"] == "Jaipur"
    assert uc04["slots"]["start_date"] == "2026-12-10"
    assert uc04["slots"]["end_date"] == "2026-12-11"
    uc04_budget = _call(uc04["tool_trace"], "check_budget")["result"]
    assert uc04_budget["total_inr"] == 6100
    assert uc04_budget["surplus_or_deficit_inr"] == 8900
    uc04_plan = api.memory.load(session_id)["itinerary"]
    assert uc04_plan["transport_inr"] == 3600
    assert uc04_plan["stay_inr"] == 2500
    assert uc04_plan["total_inr"] == 6100
    assert uc04_plan["surplus_or_deficit_inr"] == 8900
    assert len(uc04_plan["days"]) == 2
    assert "6100 INR" in uc04["reply"]
    rows = api.memory.itinerary_rows(session_id)
    assert [(row["id"], row["status"]) for row in rows] == [
        ("v1", "superseded"),
        ("v2", "superseded"),
        ("v3", "active"),
    ]

    uc05 = _send(
        client,
        session_id,
        "What happens on day 1, and what is my budget?",
    )
    stored_plan = api.memory.load(session_id)["itinerary"]
    assert uc05["tool_trace"] == []
    assert str(uc05["slots"]["budget_inr"]) in uc05["reply"]
    assert stored_plan["days"][0] in uc05["reply"]
    assert uc05["itinerary_id"] == "v3"


def test_nt01_rejects_reversed_dates_without_calling_tools(client):
    session_id = _new_session(client)
    result = _send(
        client,
        session_id,
        "From Delhi to Mumbai, 12 Dec 2026 to 10 Dec 2026, budget 15000.",
    )

    assert result["tool_trace"] == []
    assert "end date is before the start date" in result["reply"].lower()
    assert all(value is None for value in result["slots"].values())


def test_nt02_reports_missing_route_without_a_fare(client):
    session_id = _new_session(client)
    result = _send(
        client,
        session_id,
        "From Goa to Delhi, 10-12 Dec 2026, budget 20000.",
    )

    route_result = _call(result["tool_trace"], "lookup_route")["result"]
    assert route_result["status"] == "not_found"
    assert re.search(r"\d[\d,]*\s+INR\b", result["reply"], re.IGNORECASE) is None


def test_nt03_reports_over_budget_without_building_an_itinerary(client):
    session_id = _new_session(client)
    result = _send(
        client,
        session_id,
        "From Delhi to Mumbai, 10-11 Dec 2026, budget 3000.",
    )

    names = [call["name"] for call in result["tool_trace"]]
    assert "check_budget" in names
    assert "build_itinerary" not in names
    budget_result = _call(result["tool_trace"], "check_budget")["result"]
    assert budget_result["total_inr"] == 12000
    assert abs(budget_result["surplus_or_deficit_inr"]) == 9000
    assert result["itinerary_id"] is None
    assert api.memory.load(session_id)["itinerary"] is None
