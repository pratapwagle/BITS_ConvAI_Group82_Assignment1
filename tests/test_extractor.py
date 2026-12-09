import pytest

from src.extractor import SlotExtractor


@pytest.fixture(autouse=True)
def use_offline_mode(monkeypatch):
    monkeypatch.setenv("OFFLINE_LLM", "1")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Plan a trip to Jaipur.",
            {"destination": "Jaipur"},
        ),
        (
            "From Bengaluru, 10-12 Dec 2026, budget 20000.",
            {
                "origin": "Bengaluru",
                "start_date": "2026-12-10",
                "end_date": "2026-12-12",
                "budget_inr": 20000,
            },
        ),
        (
            "My budget is 15000.",
            {"budget_inr": 15000},
        ),
        (
            "Make it only 10-11 Dec 2026.",
            {"start_date": "2026-12-10", "end_date": "2026-12-11"},
        ),
        (
            "What happens on day 1, and what is my budget?",
            {},
        ),
        (
            "From Delhi to Mumbai, 12 Dec 2026 to 10 Dec 2026, budget 15000.",
            {
                "origin": "Delhi",
                "destination": "Mumbai",
                "start_date": "2026-12-12",
                "end_date": "2026-12-10",
                "budget_inr": 15000,
            },
        ),
        (
            "From Goa to Delhi, 10-12 Dec 2026, budget 20000.",
            {
                "origin": "Goa",
                "destination": "Delhi",
                "start_date": "2026-12-10",
                "end_date": "2026-12-12",
                "budget_inr": 20000,
            },
        ),
        (
            "From Delhi to Mumbai, 10-11 Dec 2026, budget 3000.",
            {
                "origin": "Delhi",
                "destination": "Mumbai",
                "start_date": "2026-12-10",
                "end_date": "2026-12-11",
                "budget_inr": 3000,
            },
        ),
    ],
)
def test_offline_slot_delta_contains_only_fields_from_current_message(text, expected):
    state = {
        "slots": {
            "origin": "Chennai",
            "destination": "Goa",
            "start_date": "2027-01-01",
            "end_date": "2027-01-05",
            "budget_inr": 50000,
        }
    }

    assert SlotExtractor().slot_delta(text, state) == expected


def test_short_date_range_accepts_en_dash():
    assert SlotExtractor().slot_delta("10–12 Dec 2026", {}) == {
        "start_date": "2026-12-10",
        "end_date": "2026-12-12",
    }


@pytest.mark.parametrize(
    "text",
    [
        "31-32 Feb 2026",
        "31 Dec 2026 to 32 Dec 2026",
        "29-30 Feb 2024",
        "10-12 Dectober 2026",
    ],
)
def test_invalid_calendar_dates_do_not_produce_date_slots(text):
    result = SlotExtractor().slot_delta(text, {})
    assert "start_date" not in result
    assert "end_date" not in result


@pytest.mark.parametrize(
    "text",
    [
        "budget 15000",
        "budget is 15000",
        "budget: 15000",
        "budget of 15000",
    ],
)
def test_budget_separators(text):
    assert SlotExtractor().slot_delta(text, {}) == {"budget_inr": 15000}


def test_grouped_budget_is_one_integer_and_keeps_the_other_slots():
    assert SlotExtractor().slot_delta(
        "From Delhi to Mumbai, 10-11 Dec 2026, budget 20,000.", {}
    ) == {
        "origin": "Delhi",
        "destination": "Mumbai",
        "start_date": "2026-12-10",
        "end_date": "2026-12-11",
        "budget_inr": 20000,
    }


def test_broken_budget_group_does_not_drop_the_other_slots():
    assert SlotExtractor().slot_delta(
        "From Delhi to Mumbai, 10-11 Dec 2026, budget 20,00.", {}
    ) == {
        "origin": "Delhi",
        "destination": "Mumbai",
        "start_date": "2026-12-10",
        "end_date": "2026-12-11",
    }


def test_city_mentions_without_origin_or_destination_context_are_ignored():
    assert SlotExtractor().slot_delta(
        "I like Jaipur, and Chennai is busy.", {}
    ) == {}
