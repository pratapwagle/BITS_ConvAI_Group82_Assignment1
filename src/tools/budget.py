"""Tool 3: add up the trip and compare it with the budget."""


def check_budget(transport_inr, stay_inr, budget_inr):
    # This is the only place the two costs are added together.
    total_inr = transport_inr + stay_inr
    surplus_or_deficit_inr = budget_inr - total_inr
    return {
        "status": "ok",
        "transport_inr": transport_inr,
        "stay_inr": stay_inr,
        "budget_inr": budget_inr,
        "total_inr": total_inr,
        "surplus_or_deficit_inr": surplus_or_deficit_inr,
        # A trip that exactly uses the budget still fits.
        "feasible": surplus_or_deficit_inr >= 0,
    }
