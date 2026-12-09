"""Check that reply fares are present in the tool results."""

import json
import re


_INR_AMOUNT = re.compile(
    r"(?<![\d,])((?:\d{1,3}(?:,\d{3})+)|\d+)\s+INR\b",
    re.IGNORECASE,
)
_MISMATCH_REPLY = (
    "The reply did not match the tool trace, so I am not showing a fare."
)


def validate_reply(reply, tool_trace) -> str:
    if not tool_trace:
        return reply

    # The model can get arithmetic wrong, so fares must come from the tool trace.
    trace_json = json.dumps(tool_trace, ensure_ascii=False)
    for match in _INR_AMOUNT.finditer(reply):
        amount = match.group(1).replace(",", "")
        exact_amount = re.compile(
            r"(?<!\d)" + re.escape(amount) + r"(?!\d)"
        )
        if exact_amount.search(trace_json) is None:
            return _MISMATCH_REPLY
    return reply
