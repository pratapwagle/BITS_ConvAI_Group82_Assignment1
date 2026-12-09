import pytest

from src.validate_reply import validate_reply


@pytest.mark.parametrize("tool_trace", [[], None])
def test_empty_trace_returns_reply_unchanged(tool_trace):
    reply = "The fare is 8600 INR."
    assert validate_reply(reply, tool_trace) == reply


def test_matching_amount_returns_original_reply():
    reply = "The total is 8600 INR."
    trace = [{"result": {"total_inr": 8600}}]
    assert validate_reply(reply, trace) == reply


def test_multiple_matching_amounts_return_original_reply():
    reply = "Transport is 3600 INR, stay is 5000 INR, total is 8600 INR."
    trace = [
        {
            "result": {
                "transport_inr": 3600,
                "stay_inr": 5000,
                "total_inr": 8600,
            }
        }
    ]
    assert validate_reply(reply, trace) == reply


def test_missing_amount_returns_exact_fallback():
    reply = "The total is 9000 INR."
    trace = [{"result": {"total_inr": 8600}}]
    assert validate_reply(reply, trace) == (
        "The reply did not match the tool trace, so I am not showing a fare."
    )


def test_comma_formatted_amount_matches_json_number():
    reply = "The total is 12,000 INR."
    trace = [{"result": {"total_inr": 12000}}]
    assert validate_reply(reply, trace) == reply


def test_reply_without_inr_amount_returns_unchanged():
    reply = "I have saved the trip details."
    trace = [{"result": {"total_inr": 8600}}]
    assert validate_reply(reply, trace) == reply


def test_short_number_does_not_match_part_of_a_larger_trace_amount():
    reply = "The total is 12 INR."
    trace = [{"result": {"total_inr": 12000}}]
    assert validate_reply(reply, trace) == (
        "The reply did not match the tool trace, so I am not showing a fare."
    )
